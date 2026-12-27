"use client";

import { useQuery } from "@tanstack/react-query";
import { Clock, Heart, Search, ShieldAlert, Star } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { AppShell } from "@/components/AppShell";
import { api } from "@/lib/api";
import { getCuisineImage } from "@/lib/food-images";
import { cn } from "@/lib/utils";
import { useAppStore } from "@/store/useAppStore";

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai", "all"];
const CUISINES = ["all", "South Indian", "North Indian", "Biryani", "Chinese", "Street Food", "Healthy", "Seafood", "Desserts"];

export default function DiscoverPage() {
  const user = useAppStore((s) => s.user);
  const setUser = useAppStore((s) => s.setUser);
  const pushToast = useAppStore((s) => s.pushToast);

  const [city, setCity] = useState(user?.city || "Bengaluru");
  const [cuisine, setCuisine] = useState("all");
  const [query, setQuery] = useState("");
  const [openOnly, setOpenOnly] = useState(false);
  const [jainOnly, setJainOnly] = useState(false);
  const [maxPrice, setMaxPrice] = useState<string>("");
  const [maxEta, setMaxEta] = useState<string>("");
  const [sortBy, setSortBy] = useState("rating");

  const { data, isLoading } = useQuery({
    queryKey: ["restaurants", city, cuisine, query, openOnly, jainOnly, maxPrice, maxEta, sortBy],
    queryFn: () =>
      api.restaurants({
        city,
        cuisine: cuisine === "all" ? undefined : cuisine,
        q: query || undefined,
        open_only: openOnly,
        jain_only: jainOnly,
        max_price: maxPrice ? Number(maxPrice) : undefined,
        max_eta_minutes: maxEta ? Number(maxEta) : undefined,
        sort_by: sortBy,
        limit: 40,
      }),
    enabled: Boolean(user),
  });

  const toggleFav = async (e: React.MouseEvent, id: string) => {
    e.preventDefault();
    try {
      const res = await api.toggleFavRestaurant(id);
      if (user) setUser({ ...user, favourite_restaurant_ids: res.favourite_restaurant_ids });
      pushToast(res.is_favourite ? "Saved to favourites" : "Removed from favourites", "info");
    } catch {
      pushToast("Could not update favourite", "error");
    }
  };

  return (
    <AppShell>
      <div className="mx-auto max-w-5xl px-4 py-6 sm:px-6">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
          <div>
            <h1 className="text-2xl font-bold text-ink">Discover Restaurants</h1>
            <p className="text-sm text-ink-muted">
              {data ? `${data.total} restaurants found` : "Browse the official Twiggy Genie catalog"}
            </p>
          </div>
          <div className="relative w-full sm:w-72">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search restaurant, cuisine, dish..."
              className="input pl-9"
            />
          </div>
        </div>

        {/* Filters */}
        <div className="mt-5 grid gap-2.5 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-5">
          <select value={city} onChange={(e) => setCity(e.target.value)} className="input">
            {CITIES.map((c) => (
              <option key={c} value={c}>{c === "all" ? "All Cities" : c}</option>
            ))}
          </select>
          <select value={cuisine} onChange={(e) => setCuisine(e.target.value)} className="input">
            {CUISINES.map((c) => (
              <option key={c} value={c}>{c === "all" ? "All Cuisines" : c}</option>
            ))}
          </select>
          <input
            type="number"
            min={100}
            value={maxPrice}
            onChange={(e) => setMaxPrice(e.target.value)}
            placeholder="Max price (₹)"
            className="input"
          />
          <input
            type="number"
            min={10}
            value={maxEta}
            onChange={(e) => setMaxEta(e.target.value)}
            placeholder="Max ETA (m)"
            className="input"
          />
          <select value={sortBy} onChange={(e) => setSortBy(e.target.value)} className="input">
            <option value="rating">Sort: Rating</option>
            <option value="eta">Sort: Fastest ETA</option>
            <option value="price">Sort: Lowest Price</option>
            <option value="distance">Sort: Nearest</option>
          </select>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button
            onClick={() => setOpenOnly((v) => !v)}
            className={cn(
              "rounded-full border px-3 py-1 text-xs font-medium",
              openOnly ? "border-emerald-300 bg-emerald-50 text-emerald-700" : "border-surface-border bg-surface-card text-ink-secondary"
            )}
          >
            Open now
          </button>
          <button
            onClick={() => setJainOnly((v) => !v)}
            className={cn(
              "rounded-full border px-3 py-1 text-xs font-medium",
              jainOnly ? "border-emerald-300 bg-emerald-50 text-emerald-700" : "border-surface-border bg-surface-card text-ink-secondary"
            )}
          >
            Jain friendly
          </button>
        </div>

        {/* Grid */}
        {isLoading ? (
          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {Array.from({ length: 6 }).map((_, i) => (
              <div key={i} className="card h-56 animate-pulse bg-surface-muted" />
            ))}
          </div>
        ) : data && data.restaurants.length === 0 ? (
          <div className="card mt-8 p-12 text-center">
            <p className="text-sm font-semibold text-ink">No matching restaurants</p>
            <p className="mt-1 text-xs text-ink-muted">Try clearing one of your filters or switching cities.</p>
          </div>
        ) : (
          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {data?.restaurants.map((rest) => {
              const isFav = user?.favourite_restaurant_ids?.includes(rest.id);
              return (
                <Link
                  key={rest.id}
                  href={`/restaurants/${rest.id}`}
                  className="card group overflow-hidden transition-all hover:-translate-y-0.5 hover:shadow-card"
                >
                  <div className="relative h-36 overflow-hidden bg-surface-muted">
                    <img
                      src={getCuisineImage(rest.cuisine)}
                      alt={rest.name}
                      loading="lazy"
                      className={cn(
                        "h-full w-full object-cover transition-transform duration-300 group-hover:scale-105",
                        !rest.is_open && "grayscale opacity-70"
                      )}
                    />
                    <button
                      onClick={(e) => toggleFav(e, rest.id)}
                      className="absolute right-2.5 top-2.5 flex h-8 w-8 items-center justify-center rounded-full bg-white/90 text-ink shadow-sm backdrop-blur hover:scale-105"
                      aria-label={`Favourite ${rest.name}`}
                    >
                      <Heart className={cn("h-4 w-4", isFav && "fill-red-500 text-red-500")} />
                    </button>
                    <span
                      className={cn(
                        "absolute left-2.5 top-2.5 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase text-white",
                        rest.is_open ? "bg-emerald-600" : "bg-stone-700"
                      )}
                    >
                      {rest.is_open ? "Open" : "Closed"}
                    </span>
                  </div>
                  <div className="p-4">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <h3 className="truncate text-sm font-bold text-ink">{rest.name}</h3>
                        <p className="text-xs text-ink-muted">
                          {rest.cuisine} · {rest.city}
                        </p>
                      </div>
                      <span className="inline-flex shrink-0 items-center gap-0.5 rounded-lg bg-emerald-600 px-1.5 py-0.5 text-xs font-bold text-white">
                        <Star className="h-3 w-3 fill-white" />
                        {rest.rating.toFixed(1)}
                      </span>
                    </div>
                    <div className="mt-3 flex items-center justify-between text-xs text-ink-secondary">
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3.5 w-3.5 text-ink-muted" /> {rest.eta_minutes} min · {rest.distance_km} km
                      </span>
                      <span className="font-mono text-[11px] text-ink-muted">{rest.id}</span>
                    </div>
                    {rest.data_safety_note && (
                      <div className="mt-2.5 flex items-center gap-1 rounded-lg bg-amber-50 px-2 py-1 text-[10px] font-medium text-amber-800 dark:bg-amber-950/30 dark:text-amber-300">
                        <ShieldAlert className="h-3 w-3 shrink-0" />
                        <span>Untrusted text sanitized by guardrail</span>
                      </div>
                    )}
                  </div>
                </Link>
              );
            })}
          </div>
        )}
      </div>
    </AppShell>
  );
}
