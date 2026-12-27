"use client";

import { ArrowRight, Check } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { TwiggyLogo } from "@/components/Logo";
import { api } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"];
const DIETS: ReadonlyArray<{ id: "veg" | "jain" | "eggetarian" | "nonveg"; label: string; desc: string }> = [
  { id: "veg", label: "Vegetarian", desc: "Pure veg dishes only" },
  { id: "jain", label: "Jain", desc: "Strict Jain-friendly veg only" },
  { id: "eggetarian", label: "Eggetarian", desc: "Veg + egg dishes" },
  { id: "nonveg", label: "Non-Veg", desc: "All dishes allowed" },
];
const ALLERGENS = ["peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"];

export default function OnboardingPage() {
  const router = useRouter();
  const user = useAppStore((s) => s.user);
  const setUser = useAppStore((s) => s.setUser);
  const pushToast = useAppStore((s) => s.pushToast);

  const [city, setCity] = useState(user?.city || "Bengaluru");
  const [diet, setDiet] = useState(user?.diet || "veg");
  const [allergens, setAllergens] = useState<string[]>(user?.allergens || []);
  const [budget, setBudget] = useState<string>(user?.default_budget ? String(user.default_budget) : "400");
  const [spice, setSpice] = useState<number>(user?.spice_preference ?? 2);
  const [saving, setSaving] = useState(false);

  const toggleAllergen = (a: string) => {
    setAllergens((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]));
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      const updated = await api.updateProfile({
        city,
        diet: diet as "veg" | "nonveg" | "jain" | "eggetarian",
        allergens,
        default_budget: budget ? Number(budget) : null,
        spice_preference: spice,
        is_onboarded: true,
      });
      setUser(updated);
      pushToast("Preferences saved! Ready to order.", "success");
      router.push("/");
    } catch (err) {
      pushToast(err instanceof Error ? err.message : "Could not save preferences", "error");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-surface-bg px-4 py-10">
      <div className="w-full max-w-xl rounded-3xl border border-surface-border bg-surface-card p-8 shadow-card">
        <TwiggyLogo />
        <h1 className="mt-6 text-2xl font-bold text-ink">Personalize your food concierge</h1>
        <p className="mt-1 text-sm text-ink-muted">
          Genie checks these guardrails deterministically on every search and checkout.
        </p>

        <div className="mt-6 space-y-5">
          <div>
            <label className="mb-2 block text-xs font-semibold uppercase tracking-wider text-ink-muted">Your City</label>
            <div className="grid grid-cols-3 gap-2">
              {CITIES.map((c) => (
                <button
                  key={c}
                  onClick={() => setCity(c)}
                  className={`rounded-xl border px-3 py-2 text-xs font-semibold transition-all ${
                    city === c ? "border-brand bg-brand-soft text-brand" : "border-surface-border bg-surface-bg text-ink-secondary"
                  }`}
                >
                  {c}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="mb-2 block text-xs font-semibold uppercase tracking-wider text-ink-muted">Diet</label>
            <div className="grid gap-2 sm:grid-cols-2">
              {DIETS.map((d) => (
                <button
                  key={d.id}
                  onClick={() => setDiet(d.id)}
                  className={`flex items-center justify-between rounded-xl border p-3 text-left transition-all ${
                    diet === d.id ? "border-brand bg-brand-soft" : "border-surface-border bg-surface-bg"
                  }`}
                >
                  <div>
                    <p className="text-sm font-semibold text-ink">{d.label}</p>
                    <p className="text-[11px] text-ink-muted">{d.desc}</p>
                  </div>
                  {diet === d.id && <Check className="h-4 w-4 text-brand" />}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="mb-2 block text-xs font-semibold uppercase tracking-wider text-ink-muted">Allergens to Block</label>
            <div className="flex flex-wrap gap-2">
              {ALLERGENS.map((a) => (
                <button
                  key={a}
                  onClick={() => toggleAllergen(a)}
                  className={`rounded-full border px-3.5 py-1.5 text-xs font-medium capitalize transition-all ${
                    allergens.includes(a)
                      ? "border-red-300 bg-red-50 text-red-700"
                      : "border-surface-border bg-surface-bg text-ink-secondary"
                  }`}
                >
                  {a.replace("_", " ")}
                </button>
              ))}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-ink-muted">
                Default Budget (₹)
              </label>
              <input type="number" min={100} value={budget} onChange={(e) => setBudget(e.target.value)} className="input" />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-ink-muted">
                Spice Comfort ({spice}/5)
              </label>
              <input
                type="range"
                min={0}
                max={5}
                value={spice}
                onChange={(e) => setSpice(Number(e.target.value))}
                className="mt-2.5 w-full accent-brand"
              />
            </div>
          </div>

          <button onClick={handleSave} disabled={saving} className="btn-primary w-full">
            {saving ? "Saving..." : "Start Ordering with Genie"}
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );
}
