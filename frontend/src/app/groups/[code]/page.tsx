"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Copy, ShieldCheck, Users } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { AppShell } from "@/components/AppShell";
import { api } from "@/lib/api";
import { formatINR } from "@/lib/utils";
import { useAppStore } from "@/store/useAppStore";

export default function GroupDetailPage() {
  const params = useParams<{ code: string }>();
  const code = params.code;
  const router = useRouter();
  const user = useAppStore((s) => s.user);
  const refreshCart = useAppStore((s) => s.refreshCart);
  const pushToast = useAppStore((s) => s.pushToast);

  const [dishId, setDishId] = useState("");
  const [qty, setQty] = useState(1);

  const { data: group, refetch } = useQuery({
    queryKey: ["group", code],
    queryFn: () => api.getGroup(code),
    enabled: Boolean(user && code),
    refetchInterval: 5000,
  });

  const copyCode = () => {
    navigator.clipboard.writeText(code);
    pushToast("Invite code copied!", "success");
  };

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.addGroupItem(code, { dish_id: dishId.trim().toUpperCase(), quantity: qty });
      setDishId("");
      setQty(1);
      await refetch();
      pushToast("Item added to group cart", "success");
    } catch (err) {
      pushToast(err instanceof Error ? err.message : "Could not add item", "error");
    }
  };

  const handleCheckout = async () => {
    try {
      await api.checkoutGroup(code);
      await refreshCart();
      router.push("/preview");
    } catch (err) {
      pushToast(err instanceof Error ? err.message : "Checkout failed", "error");
    }
  };

  const isHost = group && user && group.host_user_id === user.id;

  return (
    <AppShell showCartPanel={false}>
      <div className="mx-auto max-w-4xl px-4 py-6 sm:px-6 space-y-5">
        <Link href="/groups" className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-secondary hover:text-brand">
          <ArrowLeft className="h-3.5 w-3.5" /> All groups
        </Link>

        {!group ? (
          <div className="card h-48 animate-pulse bg-surface-muted" />
        ) : (
          <>
            <div className="card p-5 flex flex-wrap items-center justify-between gap-4">
              <div>
                <h1 className="text-xl font-bold text-ink">{group.title}</h1>
                <p className="text-xs text-ink-muted">
                  {group.city} · {group.restaurant?.name || "Restaurant not chosen yet"}
                </p>
              </div>
              <button onClick={copyCode} className="btn-secondary font-mono text-xs">
                <Copy className="h-3.5 w-3.5" /> {group.code}
              </button>
            </div>

            <div className="flex items-center gap-2 rounded-xl bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800">
              <ShieldCheck className="h-4 w-4 shrink-0" />
              <span>
                Combined group safety: strictest diet <strong>{group.combined_constraints.strictest_diet}</strong> · blocked allergens:{" "}
                <strong>{group.combined_constraints.combined_allergens.join(", ") || "none"}</strong>
              </span>
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              <div className="card p-5 space-y-3">
                <h2 className="flex items-center gap-1.5 text-sm font-bold text-ink">
                  <Users className="h-4 w-4 text-brand" /> Participants ({group.members.length})
                </h2>
                {group.members.map((m) => (
                  <div key={m.user_id} className="flex items-center justify-between rounded-xl bg-surface-bg p-2.5 text-xs">
                    <div>
                      <p className="font-semibold text-ink">
                        {m.display_name} {m.is_host && <span className="text-[10px] text-brand">(Host)</span>}
                      </p>
                      <p className="text-ink-muted">
                        {m.diet} {m.allergens.length > 0 ? `· no ${m.allergens.join(", ")}` : ""}
                      </p>
                    </div>
                    <span className="font-bold text-ink">{formatINR(m.member_subtotal)}</span>
                  </div>
                ))}
              </div>

              <div className="card p-5 space-y-3">
                <h2 className="text-sm font-bold text-ink">Add Dish by ID</h2>
                <form onSubmit={handleAdd} className="flex gap-2">
                  <input required value={dishId} onChange={(e) => setDishId(e.target.value)} placeholder="e.g. D0001" className="input font-mono" />
                  <input type="number" min={1} max={20} value={qty} onChange={(e) => setQty(Number(e.target.value))} className="input w-20" />
                  <button type="submit" className="btn-primary text-xs">Add</button>
                </form>
                <div className="border-t border-surface-border pt-3 space-y-1.5 text-xs">
                  {group.items.length === 0 ? (
                    <p className="text-ink-muted">No dishes added yet. Check restaurant menus to grab a Dish ID!</p>
                  ) : (
                    group.items.map((it) => (
                      <div key={it.id} className="flex justify-between">
                        <span>{it.quantity}× {it.name} <span className="text-ink-muted">({it.added_by_name})</span></span>
                        <span className="font-medium">{formatINR(it.line_total)}</span>
                      </div>
                    ))
                  )}
                  <div className="flex justify-between border-t border-surface-border pt-2 text-sm font-bold text-ink">
                    <span>Combined Total</span>
                    <span>{formatINR(group.total)}</span>
                  </div>
                </div>
                {isHost && group.items.length > 0 && (
                  <button onClick={handleCheckout} className="btn-primary w-full text-xs">
                    Host Checkout → Order Preview
                  </button>
                )}
              </div>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
