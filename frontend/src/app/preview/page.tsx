"use client";

import { AlertTriangle, ArrowLeft, CheckCircle2, Clock, MapPin, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { VegIndicator } from "@/components/VegBadge";
import { api } from "@/lib/api";
import type { OrderPreview } from "@/lib/types";
import { formatINR } from "@/lib/utils";
import { useAppStore } from "@/store/useAppStore";

export default function OrderPreviewPage() {
  const router = useRouter();
  const user = useAppStore((s) => s.user);
  const cart = useAppStore((s) => s.cart);
  const refreshCart = useAppStore((s) => s.refreshCart);
  const pushToast = useAppStore((s) => s.pushToast);

  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [notes, setNotes] = useState("");
  const [hvStep, setHvStep] = useState(0);
  const [placing, setPlacing] = useState(false);
  const placedRef = useRef(false);

  const generatePreview = async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api.previewOrder({ special_notes: notes });
      setPreview(data);
      setHvStep(0);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not generate preview");
      setPreview(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!user || placedRef.current) return;
    if (cart && cart.items.length === 0) {
      setLoading(false);
      setPreview(null);
      setError("Your cart is empty. Add at least one dish before previewing an order.");
      return;
    }
    generatePreview();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, cart?.version]);

  const handlePlaceOrder = async () => {
    if (!preview) return;
    if (preview.requires_high_value_confirm && hvStep === 0) {
      setHvStep(1);
      pushToast("High-value order (>₹2,000): please confirm once more.", "info");
      return;
    }
    setPlacing(true);
    try {
      const idempKey = `web-${preview.confirmation_id}`;
      const order = await api.placeOrder({
        confirmation_id: preview.confirmation_id,
        high_value_confirmed: preview.requires_high_value_confirm,
        idempotency_key: idempKey,
      });
      placedRef.current = true;
      await refreshCart();
      router.push(`/orders/success?id=${order.order_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Order placement failed");
      pushToast(err instanceof Error ? err.message : "Order placement failed", "error");
    } finally {
      setPlacing(false);
    }
  };

  return (
    <AppShell showCartPanel={false}>
      <div className="mx-auto max-w-2xl px-4 py-6 sm:px-6">
        <Link href="/discover" className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-secondary hover:text-brand">
          <ArrowLeft className="h-3.5 w-3.5" /> Continue browsing
        </Link>
        <h1 className="mt-3 text-2xl font-bold text-ink">Order Preview &amp; Confirmation</h1>
        <p className="text-sm text-ink-muted">
          Review your verified bill and explicitly confirm to place your order.
        </p>

        {loading ? (
          <div className="card mt-6 h-64 animate-pulse bg-surface-muted" />
        ) : error ? (
          <div className="card mt-6 p-6 text-center">
            <AlertTriangle className="mx-auto h-8 w-8 text-red-500" />
            <p className="mt-2 text-sm font-semibold text-ink">{error}</p>
            <Link href="/discover" className="btn-primary mt-4 inline-flex">
              Browse restaurants
            </Link>
          </div>
        ) : preview ? (
          <div className="mt-6 space-y-4">
            <div className="card p-5 space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h2 className="text-base font-bold text-ink">{preview.restaurant.name}</h2>
                  <p className="text-xs text-ink-muted">{preview.restaurant.cuisine} · {preview.restaurant.city}</p>
                </div>
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700">
                  <ShieldCheck className="h-3.5 w-3.5" /> Safety verified
                </span>
              </div>

              <div className="flex flex-wrap items-center gap-4 border-t border-surface-border pt-3 text-xs text-ink-secondary">
                <span className="inline-flex items-center gap-1">
                  <Clock className="h-3.5 w-3.5 text-brand" /> ETA ~{preview.eta_minutes} min ({preview.distance_km} km)
                </span>
                <span className="inline-flex items-center gap-1">
                  <MapPin className="h-3.5 w-3.5 text-brand" /> {preview.delivery_address.line1}
                </span>
              </div>

              <div className="rounded-xl bg-surface-bg px-3 py-2 text-[11px] font-mono text-ink-muted">
                Confirmation ID: <span className="text-ink font-semibold">{preview.confirmation_id}</span> · cart v{preview.cart_version} · valid {Math.round(preview.expires_in_seconds / 60)}m
              </div>
            </div>

            <div className="card p-5 space-y-3">
              <h3 className="text-sm font-bold text-ink">Items</h3>
              {preview.items.map((item) => (
                <div key={item.dish_id} className="flex items-center justify-between text-sm">
                  <div className="flex items-center gap-2">
                    <VegIndicator vegType={item.veg_type} className="h-3.5 w-3.5" />
                    <span className="text-ink">
                      {item.quantity}× {item.name}
                    </span>
                  </div>
                  <span className="font-medium text-ink">{formatINR(item.line_total)}</span>
                </div>
              ))}

              <div className="border-t border-surface-border pt-3 space-y-1.5 text-xs text-ink-secondary">
                <div className="flex justify-between"><span>Subtotal</span><span>{formatINR(preview.subtotal)}</span></div>
                <div className="flex justify-between"><span>Delivery fee</span><span>{preview.delivery_fee === 0 ? "FREE" : formatINR(preview.delivery_fee)}</span></div>
                <div className="flex justify-between"><span>Platform fee</span><span>{formatINR(preview.platform_fee)}</span></div>
                <div className="flex justify-between"><span>Taxes (5% GST)</span><span>{formatINR(preview.tax)}</span></div>
                <div className="flex justify-between border-t border-surface-border pt-2 text-base font-bold text-ink">
                  <span>Final Total</span>
                  <span>{formatINR(preview.total)}</span>
                </div>
              </div>
            </div>

            <div className="card p-4">
              <label className="mb-1.5 block text-xs font-semibold text-ink-secondary">Delivery notes (optional)</label>
              <input
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Ring bell twice, leave at gate..."
                className="input"
              />
            </div>

            {preview.requires_high_value_confirm && (
              <div className="flex items-start gap-2.5 rounded-2xl border border-amber-300 bg-amber-50 p-4 text-xs text-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
                <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" />
                <div>
                  <p className="font-bold">Additional confirmation required (&gt;₹{preview.high_value_threshold})</p>
                  <p className="mt-0.5">
                    {hvStep === 0
                      ? "Your order total exceeds ₹2,000. Click the button once to verify, then a second time to place it."
                      : "Verified! Click again to atomically place your high-value order."}
                  </p>
                </div>
              </div>
            )}

            <button onClick={handlePlaceOrder} disabled={placing} className="btn-primary w-full py-3.5 text-sm">
              <CheckCircle2 className="h-4 w-4" />
              {placing
                ? "Placing order..."
                : preview.requires_high_value_confirm && hvStep === 0
                  ? `Verify High-Value Order (Step 1 of 2) · ${formatINR(preview.total)}`
                  : `Confirm & Place Order · ${formatINR(preview.total)}`}
            </button>
          </div>
        ) : null}
      </div>
    </AppShell>
  );
}
