"use client";

import { useQuery } from "@tanstack/react-query";
import { ChevronRight, Receipt } from "lucide-react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { api } from "@/lib/api";
import { cn, formatINR } from "@/lib/utils";
import { useAppStore } from "@/store/useAppStore";

export default function OrdersHistoryPage() {
  const user = useAppStore((s) => s.user);
  const { data, isLoading } = useQuery({
    queryKey: ["orders"],
    queryFn: () => api.listOrders(),
    enabled: Boolean(user),
  });

  return (
    <AppShell>
      <div className="mx-auto max-w-4xl px-4 py-6 sm:px-6">
        <h1 className="text-2xl font-bold text-ink">My Orders</h1>
        <p className="text-sm text-ink-muted">Track live orders or inspect past deliveries.</p>

        {isLoading ? (
          <div className="mt-6 space-y-3">
            {Array.from({ length: 3 }).map((_, i) => (
              <div key={i} className="card h-24 animate-pulse bg-surface-muted" />
            ))}
          </div>
        ) : !data || data.orders.length === 0 ? (
          <div className="card mt-8 p-12 text-center">
            <Receipt className="mx-auto h-9 w-9 text-ink-muted" />
            <p className="mt-2 text-sm font-semibold text-ink">No orders yet</p>
            <p className="mt-1 text-xs text-ink-muted">Ask Twiggy Genie for a recommendation to place your first order.</p>
            <Link href="/" className="btn-primary mt-4 inline-flex">Chat with Genie</Link>
          </div>
        ) : (
          <div className="mt-6 space-y-3">
            {data.orders.map((ord) => (
              <Link key={ord.order_id} href={`/orders/${ord.order_id}`} className="card flex items-center justify-between gap-4 p-4 transition-all hover:shadow-card">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs text-ink-muted">{ord.order_id}</span>
                    <span
                      className={cn(
                        "rounded-full px-2 py-0.5 text-[10px] font-bold",
                        ord.status === "CANCELLED"
                          ? "bg-red-100 text-red-700"
                          : ord.status === "DELIVERED"
                            ? "bg-emerald-100 text-emerald-700"
                            : "bg-brand-soft text-brand"
                      )}
                    >
                      {ord.status.replace(/_/g, " ")}
                    </span>
                  </div>
                  <h3 className="mt-1 truncate text-sm font-bold text-ink">{ord.restaurant_name}</h3>
                  <p className="truncate text-xs text-ink-muted">
                    {ord.items.map((i) => `${i.quantity}× ${i.name}`).join(", ")}
                  </p>
                </div>
                <div className="flex shrink-0 items-center gap-3">
                  <span className="text-sm font-bold text-ink">{formatINR(ord.total)}</span>
                  <ChevronRight className="h-4 w-4 text-ink-muted" />
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
