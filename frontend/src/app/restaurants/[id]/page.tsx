"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Clock, Heart, MapPin, ShieldCheck, Star } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { AppShell } from "@/components/AppShell";
import { DishCard } from "@/components/DishCard";
import { api } from "@/lib/api";
import { getCuisineImage } from "@/lib/food-images";
import { cn } from "@/lib/utils";
import { useAppStore } from "@/store/useAppStore";

export default function RestaurantDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const user = useAppStore((s) => s.user);
  const setUser = useAppStore((s) => s.setUser);
  const pushToast = useAppStore((s) => s.pushToast);

  const [safeOnly, setSafeOnly] = useState(false);
  const [search, setSearch] = useState("");
  const [sortBy, setSortBy] = useState("rating");

  const { data, isLoading } = useQuery({
    queryKey: ["menu", id, safeOnly, search, sortBy],
    queryFn: () => api.menu(id, { safe_only: safeOnly, q: search || undefined, sort_by: sortBy }),
    enabled: Boolean(user && id),
  });

  const rest = data?.restaurant;
  const isFav = rest ? user?.favourite_restaurant_ids?.includes(rest.id) : false;

  const toggleFav = async () => {
    if (!rest) return;
    const res = await api.toggleFavRestaurant(rest.id);
    if (user) setUser({ ...user, favourite_restaurant_ids: res.favourite_restaurant_ids });
    pushToast(res.is_favourite ? "Added to favourites" : "Removed from favourites", "info");
  };

  return (
    <AppShell>
      <div className="mx-auto max-w-5xl px-4 py-6 sm:px-6">
        <Link href="/discover" className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-secondary hover:text-brand">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to restaurants
        </Link>

        {isLoading || !rest ? (
          <div className="mt-4 h-48 animate-pulse rounded-3xl bg-surface-muted" />
        ) : (
          <>
            <div className="card mt-4 overflow-hidden">
              <div className="relative h-44 bg-surface-muted sm:h-52">
                <img src={getCuisineImage(rest.cuisine)} alt={rest.name} className="h-full w-full object-cover" />
                <div className="absolute inset-0 bg-gradient-to-t from-black/75 via-black/25 to-transparent" />
                <div className="absolute bottom-4 left-5 right-5 flex items-end justify-between gap-4 text-white">
                  <div>
                    <div className="mb-1 flex items-center gap-2">
                      <span className={cn("rounded-full px-2 py-0.5 text-[10px] font-bold uppercase", rest.is_open ? "bg-emerald-500" : "bg-red-500")}>
                        {rest.is_open ? "Open" : "Closed"}
                      </span>
                      <span className="font-mono text-xs text-white/80">{rest.id}</span>
                    </div>
                    <h1 className="text-2xl font-bold sm:text-3xl">{rest.name}</h1>
                    <p className="text-sm text-white/85">
                      {rest.cuisine} · {rest.city} · {rest.open_hours}
                    </p>
                  </div>
                  <button onClick={toggleFav} className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-white/90 text-ink">
                    <Heart className={cn("h-5 w-5", isFav && "fill-red-500 text-red-500")} />
                  </button>
                </div>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-3 p-4 text-xs text-ink-secondary">
                <div className="flex flex-wrap items-center gap-4">
                  <span className="inline-flex items-center gap-1 font-bold text-ink">
                    <Star className="h-4 w-4 fill-amber-400 text-amber-400" /> {rest.rating.toFixed(1)}
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <Clock className="h-4 w-4 text-ink-muted" /> ~{rest.eta_minutes} min
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <MapPin className="h-4 w-4 text-ink-muted" /> {rest.distance_km} km away
                  </span>
                </div>
                {rest.data_safety_note && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-1 text-[11px] font-medium text-amber-800">
                    <ShieldCheck className="h-3.5 w-3.5" /> {rest.data_safety_note}
                  </span>
                )}
              </div>
            </div>

            {!rest.is_open && (
              <div className="mt-4 rounded-2xl border border-red-200 bg-red-50 p-3.5 text-sm font-medium text-red-700">
                This restaurant is currently closed and cannot accept new orders.
              </div>
            )}

            <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search menu..."
                  className="input w-48 sm:w-64"
                />
                <button
                  onClick={() => setSafeOnly((v) => !v)}
                  className={cn(
                    "rounded-xl border px-3 py-2 text-xs font-semibold",
                    safeOnly ? "border-emerald-300 bg-emerald-50 text-emerald-700" : "border-surface-border bg-surface-card text-ink-secondary"
                  )}
                >
                  Safe for me only
                </button>
              </div>
              <select value={sortBy} onChange={(e) => setSortBy(e.target.value)} className="input w-40">
                <option value="rating">Sort: Rating</option>
                <option value="price">Sort: Price</option>
                <option value="eta">Sort: Fastest ETA</option>
                <option value="spice">Sort: Spiciest</option>
              </select>
            </div>

            <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {data.dishes.map((d) => (
                <DishCard key={d.dish_id} dish={d} />
              ))}
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
