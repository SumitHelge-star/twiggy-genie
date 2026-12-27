"use client";

import { ArrowLeft, CheckCircle2, Clock, MapPin, XCircle } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { API_BASE, api } from "@/lib/api";
import type { Order } from "@/lib/types";
import { cn, formatINR } from "@/lib/utils";
import { useAppStore } from "@/store/useAppStore";

const STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"] as const;

export default function OrderTrackingPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const user = useAppStore((s) => s.user);
  const token = useAppStore((s) => s.token);
  const pushToast = useAppStore((s) => s.pushToast);

  const [order, setOrder] = useState<Order | null>(null);
  const [error, setError] = useState("");
  const [cancelling, setCancelling] = useState(false);

  useEffect(() => {
    if (!user || !id) return;
    api.trackOrder(id).then(setOrder).catch((err) => setError(err.message));

    if (!token) return;
    let closed = false;
    let retries = 0;
    let es: EventSource | null = null;
    let timer: ReturnType<typeof setTimeout> | null = null;

    const connect = () => {
      if (closed) return;
      const url = `${API_BASE}/api/orders/${id}/stream?token=${encodeURIComponent(token)}`;
      es = new EventSource(url);
      es.onopen = () => {
        retries = 0;
      };
      es.addEventListener("status", (evt) => {
        try {
          const data = JSON.parse((evt as MessageEvent).data) as Order;
          setOrder(data);
        } catch {
          // ignore parse glitch
        }
      });
      es.addEventListener("done", () => {
        closed = true;
        es?.close();
      });
      es.onerror = () => {
        es?.close();
        if (!closed && retries < 3) {
          retries += 1;
          timer = setTimeout(connect, 1500 * retries);
        }
      };
    };
    connect();
    return () => {
      closed = true;
      if (timer) clearTimeout(timer);
      es?.close();
    };
  }, [user, id, token]);

  const handleCancel = async () => {
    if (!order) return;
    setCancelling(true);
    try {
      const updated = await api.cancelOrder(order.order_id, "Cancelled from tracking page");
      setOrder(updated);
      pushToast("Order cancelled", "info");
    } catch (err) {
      pushToast(err instanceof Error ? err.message : "Could not cancel order", "error");
    } finally {
      setCancelling(false);
    }
  };

  const currentIdx = order ? STAGES.indexOf(order.status as (typeof STAGES)[number]) : -1;

  return (
    <AppShell showCartPanel={false}>
      <div className="mx-auto max-w-3xl px-4 py-6 sm:px-6">
        <Link href="/orders" className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-secondary hover:text-brand">
          <ArrowLeft className="h-3.5 w-3.5" /> All orders
        </Link>

        {error ? (
          <div className="card mt-4 p-8 text-center text-sm text-red-600">{error}</div>
        ) : !order ? (
          <div className="card mt-4 h-64 animate-pulse bg-surface-muted" />
        ) : (
          <div className="mt-4 space-y-5">
            <div className="card p-6">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs text-ink-muted">{order.order_id}</span>
                    <span
                      className={cn(
                        "rounded-full px-2.5 py-0.5 text-[11px] font-bold",
                        order.status === "CANCELLED"
                          ? "bg-red-100 text-red-700"
                          : order.status === "DELIVERED"
                            ? "bg-emerald-100 text-emerald-700"
                            : "bg-brand-soft text-brand"
                      )}
                    >
                      {order.status.replace(/_/g, " ")}
                    </span>
                  </div>
                  <h1 className="mt-1 text-xl font-bold text-ink">{order.restaurant_name}</h1>
                  <p className="mt-1 flex items-center gap-3 text-xs text-ink-muted">
                    <span className="inline-flex items-center gap-1"><Clock className="h-3.5 w-3.5" /> ETA ~{order.eta_minutes} min</span>
                    <span className="inline-flex items-center gap-1"><MapPin className="h-3.5 w-3.5" /> {order.delivery_address?.line1}</span>
                  </p>
                </div>
                {order.can_cancel && (
                  <button onClick={handleCancel} disabled={cancelling} className="btn-secondary text-xs text-red-600 hover:bg-red-50">
                    <XCircle className="h-4 w-4" />
                    {cancelling ? "Cancelling..." : "Cancel Order"}
                  </button>
                )}
              </div>

              {/* Live Status Stepper */}
              {order.status !== "CANCELLED" ? (
                <div className="mt-6 grid grid-cols-5 gap-2">
                  {STAGES.map((st, idx) => {
                    const done = idx <= currentIdx;
                    return (
                      <div key={st} className="flex flex-col items-center text-center">
                        <div
                          className={cn(
                            "flex h-8 w-8 items-center justify-center rounded-full border-2 transition-all",
                            done
                              ? "border-emerald-500 bg-emerald-500 text-white"
                              : "border-surface-border bg-surface-bg text-ink-muted"
                          )}
                        >
                          <CheckCircle2 className="h-4 w-4" />
                        </div>
                        <span className={cn("mt-1.5 text-[10px] font-semibold", done ? "text-ink" : "text-ink-muted")}>
                          {st.replace(/_/g, " ")}
                        </span>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <div className="mt-5 rounded-xl bg-red-50 p-3 text-xs font-medium text-red-700">
                  This order was cancelled.
                </div>
              )}
            </div>

            {/* Items & Bill */}
            <div className="card p-5 space-y-2">
              <h2 className="text-sm font-bold text-ink">Order summary</h2>
              {order.items.map((item) => (
                <div key={item.dish_id} className="flex justify-between text-xs text-ink-secondary">
                  <span>{item.quantity}× {item.name}</span>
                  <span>{formatINR(item.line_total)}</span>
                </div>
              ))}
              <div className="flex justify-between border-t border-surface-border pt-2 text-sm font-bold text-ink">
                <span>Total paid (demo)</span>
                <span>{formatINR(order.total)}</span>
              </div>
            </div>

            {/* Timeline Log */}
            <div className="card p-5">
              <h2 className="text-sm font-bold text-ink">Live timeline (SSE)</h2>
              <div className="mt-3 space-y-2.5">
                {order.status_history.map((h, i) => (
                  <div key={i} className="flex items-start gap-2.5 text-xs">
                    <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-brand" />
                    <div>
                      <p className="font-semibold text-ink">{h.status.replace(/_/g, " ")}</p>
                      <p className="text-ink-muted">{h.note}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
