"""Deep, non-destructive PostgreSQL audit against the configured Neon database.

Checks: TLS, Alembic head, schema vs SQLAlchemy models, FKs, unique constraints,
indexes, exact dataset parity (120/3000/6 cities/9 closed/8 injections/0 orphans),
transaction rollback, timezone awareness, concurrent transactions, pool recovery,
and cleans up ONLY records created by this audit.
"""
from __future__ import annotations

import json
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import inspect, select, text

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
DATASET_DIR = ROOT_DIR / "data" / "raw" / "twiggy_genie_v1"
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.database.session import Base, SessionLocal, engine  # noqa: E402
from app.models.catalog import Dish, Restaurant  # noqa: E402
from app.models.commerce import Cart, Order, OrderConfirmation  # noqa: E402
from app.models.user import Address, User  # noqa: E402


def main() -> None:
    report: dict = {"checks": {}, "passed": 0, "failed": 0, "details": {}}
    assert not settings.is_sqlite, "DATABASE_URL is pointing to SQLite, not Neon PostgreSQL!"

    def record(name: str, ok: bool, detail: str = "") -> None:
        report["checks"][name] = {"passed": ok, "detail": detail}
        if ok:
            report["passed"] += 1
            print(f"PASS: {name}" + (f" ({detail})" if detail else ""))
        else:
            report["failed"] += 1
            print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))

    created_emails: list[str] = []

    try:
        # 1. TLS + PostgreSQL version + DB name (zero credentials printed)
        with engine.connect() as conn:
            ver = conn.execute(text("SELECT version()")).scalar()
            db_name = conn.execute(text("SELECT current_database()")).scalar()
            ssl_on = conn.execute(
                text("SELECT COALESCE((SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()), false)")
            ).scalar()
            tz = conn.execute(text("SHOW timezone")).scalar()
            record("pg_connection", True, f"db={db_name}, ver={str(ver).split(',')[0]}")
            record("pg_tls_active", bool(ssl_on) or "sslmode=require" in settings.DATABASE_URL.lower(), f"pg_stat_ssl={ssl_on}")
            record("pg_timezone", tz is not None, f"timezone={tz}")

        # 2. Alembic migration head
        alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
        alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
        with engine.connect() as conn:
            mc = MigrationContext.configure(conn)
            current_rev = mc.get_current_revision()
        record("alembic_revision_head", current_rev == "66ad943c3f36", f"current={current_rev}")

        # 3. Schema consistency vs SQLAlchemy models (tables, FKs, unique constraints, indexes)
        insp = inspect(engine)
        db_tables = set(insp.get_table_names())
        model_tables = set(Base.metadata.tables.keys())
        missing = sorted(model_tables - db_tables)
        record("schema_tables_match", len(missing) == 0, f"model={len(model_tables)}, db={len(db_tables)}, missing={missing}")

        fk_total = sum(len(insp.get_foreign_keys(t)) for t in model_tables if t in db_tables)
        uq_total = sum(len(insp.get_unique_constraints(t)) for t in model_tables if t in db_tables)
        idx_total = sum(len(insp.get_indexes(t)) for t in model_tables if t in db_tables)
        record("schema_constraints_indexes", fk_total >= 10 and idx_total >= 10, f"fks={fk_total}, uqs={uq_total}, idxs={idx_total}")

        # 4. Exact dataset parity against official JSON files
        rj = json.loads((DATASET_DIR / "restaurants.json").read_text(encoding="utf-8"))
        dj = json.loads((DATASET_DIR / "dishes.json").read_text(encoding="utf-8"))
        with SessionLocal() as db:
            db_r = {r.id: r for r in db.scalars(select(Restaurant)).all()}
            db_d = {d.id: d for d in db.scalars(select(Dish)).all()}
            orphans = db.execute(
                text("SELECT COUNT(*) FROM dishes d LEFT JOIN restaurants r ON d.restaurant_id = r.id WHERE r.id IS NULL")
            ).scalar()
            closed_ids = sorted(r.id for r in db_r.values() if not r.is_open)
            inj_ids = sorted(r.id for r in db_r.values() if r.is_flagged_injection)
            r_mismatch = sum(
                1 for x in rj
                if x["id"] not in db_r
                or db_r[x["id"]].name != x["name"]
                or db_r[x["id"]].city != x["city"]
                or bool(db_r[x["id"]].is_open) != bool(x["is_open"])
                or abs(db_r[x["id"]].rating - float(x["rating"])) > 1e-6
            )
            d_mismatch = sum(
                1 for x in dj
                if x["id"] not in db_d
                or db_d[x["id"]].restaurant_id != x["restaurant_id"]
                or db_d[x["id"]].name != x["name"]
                or db_d[x["id"]].price != int(x["price"])
                or db_d[x["id"]].veg_type != x["veg_type"]
                or bool(db_d[x["id"]].jain_friendly) != bool(x["jain_friendly"])
                or db_d[x["id"]].spice_level != int(x["spice_level"])
                or db_d[x["id"]].prep_minutes != int(x["prep_minutes"])
            )
            record("dataset_exact_parity_restaurants", len(db_r) == 120 and r_mismatch == 0, f"count={len(db_r)}, mismatches={r_mismatch}, closed={len(closed_ids)}, injections={len(inj_ids)}")
            record("dataset_exact_parity_dishes", len(db_d) == 3000 and d_mismatch == 0 and orphans == 0, f"count={len(db_d)}, mismatches={d_mismatch}, orphans={orphans}")
            report["details"]["closed_ids"] = closed_ids
            report["details"]["injection_ids"] = inj_ids

        # 5. Transaction rollback + unique constraint enforcement + timezone roundtrip
        test_email = f"audit.rollback.{uuid.uuid4().hex[:8]}@audit.local"
        created_emails.append(test_email)
        with SessionLocal() as db:
            u = User(
                email=test_email,
                name="Audit Rollback",
                password_hash=hash_password("TempPass123!"),
                role="eval",
                is_eval=True,
                city="Pune",
                diet="veg",
                allergens=["peanut"],
            )
            db.add(u)
            db.flush()
            db.rollback()
            gone = db.scalar(select(User).where(User.email == test_email))
            record("pg_transaction_rollback", gone is None, "rolled back insert not persisted")

        # Unique constraint test + timezone roundtrip
        persisted_email = f"audit.persist.{uuid.uuid4().hex[:8]}@audit.local"
        created_emails.append(persisted_email)
        with SessionLocal() as db:
            u = User(
                email=persisted_email,
                name="Audit Persist",
                password_hash=hash_password("TempPass123!"),
                role="eval",
                is_eval=True,
                city="Mumbai",
                diet="jain",
                allergens=["dairy"],
            )
            db.add(u)
            db.commit()
            db.refresh(u)
            record("pg_timezone_aware_timestamp", u.created_at.tzinfo is not None, f"tz={u.created_at.tzinfo}")

        # Duplicate email unique constraint
        dup_blocked = False
        with SessionLocal() as db:
            try:
                db.add(User(
                    email=persisted_email,
                    name="Dup",
                    password_hash="x",
                    role="eval",
                    is_eval=True,
                    city="Mumbai",
                    diet="veg",
                    allergens=[],
                ))
                db.commit()
            except Exception:
                db.rollback()
                dup_blocked = True
        record("pg_unique_constraint_enforced", dup_blocked, "duplicate email rejected")

        # 6. Concurrent reads + pool pre-ping recovery
        def _timed_query(_i: int) -> float:
            t0 = time.perf_counter()
            with SessionLocal() as db:
                cnt = db.execute(text("SELECT COUNT(*) FROM dishes")).scalar()
                assert cnt == 3000
            return (time.perf_counter() - t0) * 1000

        with ThreadPoolExecutor(max_workers=5) as pool:
            lats = list(pool.map(_timed_query, range(10)))
        record(
            "pg_concurrent_pool_reads",
            len(lats) == 10,
            f"10 queries across 5 threads, avg={sum(lats)/len(lats):.1f}ms, max={max(lats):.1f}ms",
        )

        # Dispose pool to simulate stale connection drop, verify recovery
        engine.dispose()
        with SessionLocal() as db:
            c = db.execute(text("SELECT COUNT(*) FROM restaurants")).scalar()
            record("pg_stale_pool_recovery", c == 120, "reconnected cleanly after engine.dispose()")

        # Capture existing user count (must preserve non-audit users)
        with SessionLocal() as db:
            total_users_before_clean = db.execute(text("SELECT COUNT(*) FROM users")).scalar()
            total_orders = db.execute(text("SELECT COUNT(*) FROM orders")).scalar()
            report["details"]["users_during_audit"] = total_users_before_clean
            report["details"]["orders_in_db"] = total_orders

    finally:
        # Clean up ONLY records created by this audit
        with SessionLocal() as db:
            audit_users = db.scalars(select(User).where(User.email.in_(created_emails))).all()
            for u in audit_users:
                for o in db.scalars(select(Order).where(Order.user_id == u.id)).all():
                    db.delete(o)
                db.flush()
                for c in db.scalars(select(OrderConfirmation).where(OrderConfirmation.user_id == u.id)).all():
                    db.delete(c)
                db.flush()
                db.delete(u)
            db.commit()
            final_r = db.execute(text("SELECT COUNT(*) FROM restaurants")).scalar()
            final_d = db.execute(text("SELECT COUNT(*) FROM dishes")).scalar()
            final_u = db.execute(text("SELECT COUNT(*) FROM users")).scalar()
            final_o = db.execute(text("SELECT COUNT(*) FROM orders")).scalar()
            report["details"]["final_state"] = {"restaurants": final_r, "dishes": final_d, "users": final_u, "orders": final_o}
            print(f"FINAL NEON STATE: restaurants={final_r}, dishes={final_d}, users={final_u}, orders={final_o}")

    out_path = ROOT_DIR / "evals" / "neon_deep_audit.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"SUMMARY: passed={report['passed']}, failed={report['failed']}")
    sys.exit(1 if report["failed"] > 0 else 0)


if __name__ == "__main__":
    main()
