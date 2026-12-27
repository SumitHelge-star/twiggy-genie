"use client";

import { useQuery } from "@tanstack/react-query";
import { Heart, Star } from "lucide-react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { DishCard } from "@/components/DishCard";
import { api } from "@/lib/api";
import { getCuisineImage } from "@/lib/food-images";
import { useAppStore } from "@/store/useAppStore";

export default function FavouritesPage() {
  const user = useAppStore((s) => s.user);
  const { data, isLoading } = useQuery({
    queryKey: ["favourites"],
    queryFn: () => api.getFavourites(),
    enabled: Boolean(user),
  });

  const empty = !isLoading && (!data || (data.restaurants.length === 0 && data.dishes.length === 0));

  return (
    <AppShell>
      <div className="mx-auto max-w-5xl px-4 py-6 sm:px-6">
        <h1 className="text-2xl font-bold text-ink">Favourites</h1>
        <p className="text-sm text-ink-muted">Your saved restaurants and go-to dishes.</p>

        {isLoading ? (
          <div className="mt-6 grid gap-4 sm:grid-cols-3">
            {Array.from({ length: 3 }).map((_, i) => (
              <div key={i} className="card h-44 animate-pulse bg-surface-muted" />
            ))}
          </div>
        ) : empty ? (
          <div className="card mt-8 p-12 text-center">
            <Heart className="mx-auto h-9 w-9 text-ink-muted" />
            <p className="mt-2 text-sm font-semibold text-ink">No favourites saved yet</p>
            <p className="mt-1 text-xs text-ink-muted">Tap the heart icon on any restaurant while discovering.</p>
            <Link href="/discover" className="btn-primary mt-4 inline-flex">Discover restaurants</Link>
          </div>
        ) : (
          <div className="mt-6 space-y-6">
            {data && data.restaurants.length > 0 && (
              <section>
                <h2 className="mb-3 text-sm font-bold text-ink">Saved Restaurants</h2>
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  {data.restaurants.map((r) => (
                    <Link key={r.id} href={`/restaurants/${r.id}`} className="card overflow-hidden hover:shadow-card">
                      <img src={getCuisineImage(r.cuisine)} alt={r.name} className="h-32 w-full object-cover" />
                      <div className="p-3.5 flex items-center justify-between">
                        <div>
                          <h3 className="text-sm font-bold text-ink">{r.name}</h3>
                          <p className="text-xs text-ink-muted">{r.cuisine} · {r.city}</p>
                        </div>
                        <span className="inline-flex items-center gap-0.5 rounded-lg bg-emerald-600 px-1.5 py-0.5 text-xs font-bold text-white">
                          <Star className="h-3 w-3 fill-white" /> {r.rating.toFixed(1)}
                        </span>
                      </div>
                    </Link>
                  ))}
                </div>
              </section>
            )}
            {data && data.dishes.length > 0 && (
              <section>
                <h2 className="mb-3 text-sm font-bold text-ink">Saved Dishes</h2>
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  {data.dishes.map((d) => <DishCard key={d.dish_id} dish={d} />)}
                </div>
              </section>
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
}
