"use client";

import { Clock, Minus, Plus, ShieldAlert, Star } from "lucide-react";
import { useState } from "react";
import { getDishImage } from "@/lib/food-images";
import type { Dish } from "@/lib/types";
import { allergenDisplay, cn, formatINR } from "@/lib/utils";
import { useAppStore } from "@/store/useAppStore";
import { SpiceBadge, VegIndicator } from "./VegBadge";

export function DishCard({ dish, compact = false }: { dish: Dish; compact?: boolean }) {
  const [imgError, setImgError] = useState(false);
  const cart = useAppStore((s) => s.cart);
  const addToCart = useAppStore((s) => s.addToCart);
  const updateCartItem = useAppStore((s) => s.updateCartItem);
  const [busy, setBusy] = useState(false);

  const dishId = dish.dish_id || dish.id;
  const inCart = cart?.items.find((i) => i.dish_id === dishId);
  const qty = inCart?.quantity || 0;
  const unsafe = dish.safe_for_user === false;
  const isClosed = dish.restaurant_is_open === false;

  const handleAdd = async () => {
    setBusy(true);
    await addToCart(dishId, 1);
    setBusy(false);
  };

  const handleQty = async (next: number) => {
    setBusy(true);
    await updateCartItem(dishId, next);
    setBusy(false);
  };

  return (
    <div
      className={cn(
        "card group overflow-hidden transition-all duration-200 hover:-translate-y-0.5 hover:shadow-card",
        unsafe && "opacity-90 border-red-200 dark:border-red-900/50"
      )}
    >
      <div className={cn("relative overflow-hidden bg-surface-muted", compact ? "h-28" : "h-36")}>
        {!imgError ? (
          <img
            src={getDishImage(dish.image_key, dish.name)}
            alt={dish.name}
            onError={() => setImgError(true)}
            loading="lazy"
            className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
          />
        ) : (
          <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-orange-100 to-amber-50 dark:from-orange-950/40 dark:to-stone-900 text-3xl">
            🍛
          </div>
        )}
        <div className="absolute left-2.5 top-2.5 flex items-center gap-1.5">
          <VegIndicator vegType={dish.veg_type} />
          {dish.jain_friendly && (
            <span className="rounded-md bg-emerald-600 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-white shadow-sm">
              Jain
            </span>
          )}
        </div>
        <div className="absolute bottom-2 right-2 flex items-center gap-1 rounded-lg bg-black/70 px-2 py-0.5 text-[11px] font-semibold text-white backdrop-blur-sm">
          <Star className="h-3 w-3 fill-amber-400 text-amber-400" />
          {dish.rating.toFixed(1)}
        </div>
      </div>

      <div className="flex flex-col gap-2 p-3.5">
        <div>
          <h4 className="line-clamp-1 text-sm font-semibold text-ink">{dish.name}</h4>
          <p className="line-clamp-1 text-xs text-ink-muted">{dish.restaurant_name}</p>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <SpiceBadge level={dish.spice_level} />
          <span className="inline-flex items-center gap-1 rounded-md bg-surface-muted px-1.5 py-0.5 text-[11px] font-medium text-ink-secondary">
            <Clock className="h-3 w-3" />
            {dish.eta_minutes}m
          </span>
        </div>

        {dish.allergens && dish.allergens.length > 0 && (
          <div className="flex flex-wrap gap-1">
            {dish.allergens.map((alg) => (
              <span
                key={alg}
                className="rounded-md border border-red-200 bg-red-50 px-1.5 py-0.5 text-[10px] font-medium text-red-700 dark:border-red-900/60 dark:bg-red-950/30 dark:text-red-300"
              >
                {allergenDisplay(alg)}
              </span>
            ))}
          </div>
        )}

        {unsafe && dish.safety_violations && dish.safety_violations[0] && (
          <div className="flex items-start gap-1.5 rounded-lg bg-red-50 px-2 py-1.5 text-[11px] text-red-700 dark:bg-red-950/30 dark:text-red-300">
            <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            <span className="line-clamp-2">{dish.safety_violations[0].message}</span>
          </div>
        )}

        <div className="mt-1 flex items-center justify-between pt-1">
          <span className="text-[15px] font-bold text-ink">{formatINR(dish.price)}</span>
          {qty > 0 ? (
            <div className="inline-flex items-center rounded-xl border border-brand bg-brand-soft px-1 py-0.5 text-brand">
              <button
                disabled={busy}
                onClick={() => handleQty(qty - 1)}
                className="rounded-lg p-1 hover:bg-brand/10"
                aria-label={`Decrease quantity of ${dish.name}`}
              >
                <Minus className="h-3.5 w-3.5" />
              </button>
              <span className="min-w-[24px] text-center text-xs font-bold">{qty}</span>
              <button
                disabled={busy}
                onClick={() => handleQty(qty + 1)}
                className="rounded-lg p-1 hover:bg-brand/10"
                aria-label={`Increase quantity of ${dish.name}`}
              >
                <Plus className="h-3.5 w-3.5" />
              </button>
            </div>
          ) : (
            <button
              disabled={busy || isClosed}
              onClick={handleAdd}
              className={cn(
                "rounded-xl px-3 py-1.5 text-xs font-semibold transition-all active:scale-95 disabled:opacity-50",
                unsafe
                  ? "border border-red-200 bg-red-50 text-red-700 hover:bg-red-100"
                  : "bg-brand text-white hover:bg-brand-hover"
              )}
            >
              {isClosed ? "Closed" : unsafe ? "Blocked" : "Add"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
