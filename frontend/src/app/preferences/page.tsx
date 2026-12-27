"use client";

import { Brain, Check, ShieldCheck, Trash2 } from "lucide-react";
import { useState } from "react";
import { AppShell } from "@/components/AppShell";
import { api } from "@/lib/api";
import { formatINR } from "@/lib/utils";
import { useAppStore } from "@/store/useAppStore";

const DIETS: ReadonlyArray<{ id: "veg" | "jain" | "eggetarian" | "nonveg"; label: string; desc: string }> = [
  { id: "veg", label: "Vegetarian", desc: "veg_type = veg" },
  { id: "jain", label: "Jain", desc: "veg + jain_friendly only" },
  { id: "eggetarian", label: "Eggetarian", desc: "veg + egg" },
  { id: "nonveg", label: "Non-Veg", desc: "All dishes allowed" },
];
const ALLERGENS = ["peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"];

export default function PreferencesPage() {
  const user = useAppStore((s) => s.user);
  const setUser = useAppStore((s) => s.setUser);
  const pushToast = useAppStore((s) => s.pushToast);

  const [diet, setDiet] = useState(user?.diet || "veg");
  const [allergens, setAllergens] = useState<string[]>(user?.allergens || []);
  const [budget, setBudget] = useState(user?.default_budget ? String(user.default_budget) : "");
  const [spice, setSpice] = useState(user?.spice_preference ?? 2);
  const [saving, setSaving] = useState(false);

  const memory = user?.remembered_preferences?.summary;

  const toggleAllergen = (a: string) => {
    setAllergens((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]));
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      const updated = await api.updateProfile({
        diet: diet as "veg" | "nonveg" | "jain" | "eggetarian",
        allergens,
        default_budget: budget ? Number(budget) : 0,
        spice_preference: spice,
      });
      setUser(updated);
      pushToast("Safety guardrails & diet updated", "success");
    } catch (err) {
      pushToast(err instanceof Error ? err.message : "Could not save", "error");
    } finally {
      setSaving(false);
    }
  };

  const handleClearMemory = async () => {
    try {
      await api.clearMemory();
      const fresh = await api.me();
      setUser(fresh);
      pushToast("Preference memory cleared", "info");
    } catch {
      pushToast("Could not clear memory", "error");
    }
  };

  return (
    <AppShell>
      <div className="mx-auto max-w-3xl px-4 py-6 sm:px-6 space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-ink">Dietary Rules &amp; Safety Memory</h1>
          <p className="text-sm text-ink-muted">
            Deterministic Python guardrails enforce these rules across REST API, MCP server, and AI chat.
          </p>
        </div>

        <div className="card p-5 space-y-5">
          <div>
            <h2 className="mb-2 flex items-center gap-1.5 text-sm font-bold text-ink">
              <ShieldCheck className="h-4 w-4 text-emerald-600" /> Dietary Preference
            </h2>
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
                    <p className="text-[11px] font-mono text-ink-muted">{d.desc}</p>
                  </div>
                  {diet === d.id && <Check className="h-4 w-4 text-brand" />}
                </button>
              ))}
            </div>
          </div>

          <div>
            <h2 className="mb-2 text-sm font-bold text-ink">Blocked Allergens</h2>
            <div className="flex flex-wrap gap-2">
              {ALLERGENS.map((a) => (
                <button
                  key={a}
                  onClick={() => toggleAllergen(a)}
                  className={`rounded-full border px-3.5 py-1.5 text-xs font-semibold capitalize transition-all ${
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
              <label className="mb-1 block text-xs font-semibold text-ink-secondary">Default Soft Budget (₹)</label>
              <input
                type="number"
                value={budget}
                onChange={(e) => setBudget(e.target.value)}
                placeholder="No default budget"
                className="input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-ink-secondary">Spice Comfort ({spice}/5)</label>
              <input type="range" min={0} max={5} value={spice} onChange={(e) => setSpice(Number(e.target.value))} className="mt-2.5 w-full accent-brand" />
            </div>
          </div>

          <button onClick={handleSave} disabled={saving} className="btn-primary text-xs">
            {saving ? "Saving..." : "Save Safety Preferences"}
          </button>
        </div>

        {/* Preference Memory Card (G2) */}
        <div className="card p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="flex items-center gap-1.5 text-sm font-bold text-ink">
              <Brain className="h-4 w-4 text-brand" /> Remembered Preferences (from past orders)
            </h2>
            <button onClick={handleClearMemory} className="inline-flex items-center gap-1 text-xs font-medium text-ink-muted hover:text-red-600">
              <Trash2 className="h-3.5 w-3.5" /> Clear memory
            </button>
          </div>
          {!memory || memory.total_orders_tracked === 0 ? (
            <p className="text-xs text-ink-muted">
              No past orders tracked yet. Once you place orders, Genie remembers your usual dishes, cuisines, and typical spend (without ever overriding active safety rules!).
            </p>
          ) : (
            <div className="grid gap-3 sm:grid-cols-3 text-xs">
              <div className="rounded-xl bg-surface-bg p-3">
                <p className="text-ink-muted">Usual Dish</p>
                <p className="mt-1 font-bold text-ink">{memory.usual_dish?.name || "—"}</p>
              </div>
              <div className="rounded-xl bg-surface-bg p-3">
                <p className="text-ink-muted">Typical Spend</p>
                <p className="mt-1 font-bold text-ink">{memory.typical_budget ? formatINR(memory.typical_budget) : "—"}</p>
              </div>
              <div className="rounded-xl bg-surface-bg p-3">
                <p className="text-ink-muted">Top Cuisines</p>
                <p className="mt-1 font-bold text-ink">{memory.top_cuisines?.join(", ") || "—"}</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
