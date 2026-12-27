"use client";

import { AlertTriangle, CheckCircle2, Clock, ShieldCheck } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/api";
import type { OrderPreview } from "@/lib/types";
import { formatINR } from "@/lib/utils";
import { useAppStore } from "@/store/useAppStore";

export function OrderPreviewCard({ preview }: { preview: OrderPreview }) {
  const router = useRouter();
  const refreshCart = useAppStore((s) => s.refreshCart);
  const pushToast = useAppStore((s) => s.pushToast);
  const [hvStep, setHvStep] = useState(0);
  const [placing, setPlacing] = useState(false);

  const handleConfirm = async () => {
    if (preview.requires_high_value_confirm && hvStep === 0) {
      setHvStep(1);
      return;
    }
    setPlacing(true);
    try {
      const order = await api.placeOrder({
        confirmation_id: preview.confirmation_id,
        high_value_confirmed: preview.requires_high_value_confirm,
        idempotency_key: `ui-${preview.confirmation_id}`,
      });
      await refreshCart();
      pushToast(`Order ${order.order_id} placed!`, "success");
      router.push(`/orders/${order.order_id}`);
    } catch (err) {
      pushToast(err instanceof Error ? err.message : "Could not place order", "error");
    } finally {
      setPlacing(false);
    }
  };

  return (
    <div className="mt-3 rounded-2xl border border-brand-border bg-brand-soft/40 p-4 dark:bg-brand/10">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-brand" />
          <h4 className="text-sm font-bold text-ink">Order Preview</h4>
        </div>
        <span className="font-mono text-[10px] text-ink-muted">{preview.confirmation_id}</span>
      </div>

      <div className="mt-2.5 space-y-1 text-xs text-ink-secondary">
        <p className="font-semibold text-ink">{preview.restaurant?.name}</p>
        {preview.items.map((item) => (
          <div key={item.dish_id} className="flex justify-between">
            <span>
              {item.quantity}× {item.name}
            </span>
            <span>{formatINR(item.line_total)}</span>
          </div>
        ))}
        <div className="flex justify-between border-t border-surface-border pt-1.5 text-sm font-bold text-ink">
          <span>Final Total</span>
          <span>{formatINR(preview.total)}</span>
        </div>
        <p className="flex items-center gap-1 pt-1 text-[11px] text-ink-muted">
          <Clock className="h-3 w-3" /> Est. delivery {preview.eta_minutes} min · {preview.delivery_address?.line1}
        </p>
      </div>

      {preview.requires_high_value_confirm && (
        <div className="mt-3 flex items-start gap-2 rounded-xl border border-amber-300 bg-amber-50 p-2.5 text-xs text-amber-800 dark:bg-amber-950/40 dark:text-amber-200">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>
            {hvStep === 0
              ? `This order exceeds ₹${preview.high_value_threshold}. Two confirmations are required.`
              : "Second confirmation ready: click again to confirm and place this high-value order."}
          </span>
        </div>
      )}

      <div className="mt-3 flex gap-2">
        <button onClick={handleConfirm} disabled={placing} className="btn-primary flex-1 text-xs">
          <CheckCircle2 className="h-4 w-4" />
          {placing
            ? "Placing..."
            : preview.requires_high_value_confirm && hvStep === 0
              ? "Confirm Step 1 of 2"
              : "Confirm & Place Order"}
        </button>
      </div>
    </div>
  );
}
