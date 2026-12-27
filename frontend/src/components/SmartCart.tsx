"use client";

import {
  AlertTriangle,
  ArrowRight,
  Clock,
  MapPin,
  Minus,
  Plus,
  ShieldCheck,
  ShoppingBag,
  Trash2,
} from "lucide-react";
import Link from "next/link";
import { getDishImage } from "@/lib/food-images";
import { cn, formatINR } from "@/lib/utils";
import { useAppStore } from "@/store/useAppStore";
import { VegIndicator } from "./VegBadge";

export function SmartCart({ onNavigate }: { onNavigate?: () => void }) {
  const cart = useAppStore((s) => s.cart);
  const updateCartItem = useAppStore((s) => s.updateCartItem);
  const removeCartItem = useAppStore((s) => s.removeCartItem);
  const clearCart = useAppStore((s) => s.clearCart);
  const user = useAppStore((s) => s.user);

  const isEmpty = !cart || cart.items.length === 0;
  const budgetPct =
    cart?.budget?.budget && cart.budget.budget > 0
      ? Math.min(100, Math.round((cart.total / cart.budget.budget) * 100))
      : 0;

  return (
    <div className="flex h-full flex-col bg-surface-card">
      <div className="flex items-center justify-between border-b border-surface-border px-4 py-3.5">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-brand-soft text-brand">
            <ShoppingBag className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-ink">Smart Cart</h2>
            <p className="text-[11px] text-ink-muted">
              {isEmpty ? "Synced with Genie AI" : `${cart.item_count} item(s) · v${cart.version}`}
            </p>
          </div>
        </div>
        {!isEmpty && (
          <button
            onClick={clearCart}
            className="text-xs font-medium text-ink-muted transition-colors hover:text-red-600"
          >
            Clear
          </button>
        )}
      </div>

      {isEmpty ? (
        <div className="flex flex-1 flex-col items-center justify-center p-6 text-center">
          <div className="mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-surface-muted text-ink-muted">
            <ShoppingBag className="h-6 w-6" />
          </div>
          <p className="text-sm font-semibold text-ink">Your cart is empty</p>
          <p className="mt-1 max-w-[200px] text-xs text-ink-muted">
            Ask Twiggy Genie to find a safe meal or browse restaurants to add dishes.
          </p>
          <Link href="/discover" onClick={onNavigate} className="btn-secondary mt-4 text-xs">
            Explore restaurants
          </Link>
        </div>
      ) : (
        <>
          <div className="flex-1 overflow-y-auto px-4 py-3 space-y-3">
            {/* Restaurant summary */}
            {cart.restaurant && (
              <div className="rounded-xl border border-surface-border bg-surface-bg p-3">
                <div className="flex items-center justify-between gap-2">
                  <Link
                    href={`/restaurants/${cart.restaurant.id}`}
                    onClick={onNavigate}
                    className="truncate text-sm font-semibold text-ink hover:text-brand"
                  >
                    {cart.restaurant.name}
                  </Link>
                  <span
                    className={cn(
                      "rounded-full px-2 py-0.5 text-[10px] font-semibold",
                      cart.restaurant_is_open
                        ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300"
                        : "bg-red-100 text-red-700"
                    )}
                  >
                    {cart.restaurant_is_open ? "Open" : "Closed"}
                  </span>
                </div>
                <div className="mt-1.5 flex items-center gap-3 text-[11px] text-ink-muted">
                  <span className="inline-flex items-center gap-1">
                    <Clock className="h-3 w-3" /> {cart.eta_minutes} min
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <MapPin className="h-3 w-3" /> {cart.distance_km} km
                  </span>
                </div>
              </div>
            )}

            {/* Safety badge */}
            {cart.diet_compatible && cart.allergen_warnings.length === 0 ? (
              <div className="flex items-center gap-2 rounded-xl bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300">
                <ShieldCheck className="h-4 w-4 shrink-0" />
                <span>
                  Safe for your <strong>{user?.diet}</strong> profile
                  {user?.allergens?.length ? ` (no ${user.allergens.join(", ")})` : ""}
                </span>
              </div>
            ) : (
              <div className="flex items-start gap-2 rounded-xl bg-red-50 px-3 py-2 text-xs font-medium text-red-700 dark:bg-red-950/40 dark:text-red-300">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{cart.allergen_warnings[0]?.message || "Safety conflict detected in cart."}</span>
              </div>
            )}

            {/* Items */}
            <div className="space-y-2.5">
              {cart.items.map((item) => (
                <div
                  key={item.dish_id}
                  className="flex items-center gap-2.5 rounded-xl border border-surface-border bg-surface-card p-2.5"
                >
                  <img
                    src={getDishImage(item.image_key, item.name)}
                    alt={item.name}
                    className="h-12 w-12 shrink-0 rounded-lg object-cover bg-surface-muted"
                  />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-1.5">
                      <VegIndicator vegType={item.veg_type} className="h-3.5 w-3.5" />
                      <p className="truncate text-xs font-semibold text-ink">{item.name}</p>
                    </div>
                    <p className="mt-0.5 text-xs font-medium text-ink-secondary">{formatINR(item.line_total)}</p>
                    <div className="mt-1.5 flex items-center justify-between">
                      <div className="inline-flex items-center rounded-lg border border-surface-border bg-surface-bg">
                        <button
                          onClick={() => updateCartItem(item.dish_id, item.quantity - 1)}
                          className="p-1 text-ink-secondary hover:text-brand"
                          aria-label={`Remove one ${item.name}`}
                        >
                          <Minus className="h-3 w-3" />
                        </button>
                        <span className="min-w-[20px] text-center text-xs font-bold">{item.quantity}</span>
                        <button
                          onClick={() => updateCartItem(item.dish_id, item.quantity + 1)}
                          className="p-1 text-ink-secondary hover:text-brand"
                          aria-label={`Add one ${item.name}`}
                        >
                          <Plus className="h-3 w-3" />
                        </button>
                      </div>
                      <button
                        onClick={() => removeCartItem(item.dish_id)}
                        className="p-1 text-ink-muted hover:text-red-600"
                        aria-label={`Delete ${item.name}`}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            {/* Budget bar */}
            {cart.budget?.budget && (
              <div className="rounded-xl border border-surface-border bg-surface-bg p-3">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-ink-secondary">Budget ({formatINR(cart.budget.budget)})</span>
                  <span
                    className={cn(
                      "font-semibold",
                      cart.budget.within_budget ? "text-emerald-600" : "text-red-600"
                    )}
                  >
                    {cart.budget.within_budget
                      ? `${formatINR(cart.budget.remaining_budget)} left`
                      : `Over by ${formatINR(cart.budget.exceeded_by)}`}
                  </span>
                </div>
                <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-surface-muted">
                  <div
                    className={cn(
                      "h-full rounded-full transition-all",
                      cart.budget.within_budget ? "bg-emerald-500" : "bg-red-500"
                    )}
                    style={{ width: `${budgetPct}%` }}
                  />
                </div>
              </div>
            )}

            {cart.requires_high_value_confirm && (
              <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-2.5 text-[11px] text-amber-800 dark:border-amber-900/50 dark:bg-amber-950/30 dark:text-amber-200">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                <span>Orders above ₹2,000 require an extra confirmation step at checkout.</span>
              </div>
            )}
          </div>

          {/* Bill summary + CTA */}
          <div className="border-t border-surface-border bg-surface-card p-4 space-y-2">
            <div className="space-y-1 text-xs text-ink-secondary">
              <div className="flex justify-between">
                <span>Subtotal</span>
                <span>{formatINR(cart.subtotal)}</span>
              </div>
              <div className="flex justify-between">
                <span>Delivery fee</span>
                <span>{cart.delivery_fee === 0 ? "FREE" : formatINR(cart.delivery_fee)}</span>
              </div>
              <div className="flex justify-between">
                <span>Platform fee & GST (5%)</span>
                <span>{formatINR(cart.platform_fee + cart.tax)}</span>
              </div>
              <div className="flex justify-between border-t border-surface-border pt-2 text-sm font-bold text-ink">
                <span>Total</span>
                <span>{formatINR(cart.total)}</span>
              </div>
            </div>
            <p className="flex items-center gap-1 truncate text-[11px] text-ink-muted">
              <MapPin className="h-3 w-3 shrink-0" />
              {cart.delivery_address?.line1 || `${user?.city || ""} Central`}
            </p>
            <Link href="/preview" onClick={onNavigate} className="btn-primary w-full">
              Preview Order
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </>
      )}
    </div>
  );
}
