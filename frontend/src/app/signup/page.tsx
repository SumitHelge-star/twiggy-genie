"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { TwiggyLogo } from "@/components/Logo";
import { api } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"];
const DIETS = [
  { id: "veg", label: "Vegetarian" },
  { id: "jain", label: "Jain" },
  { id: "eggetarian", label: "Eggetarian" },
  { id: "nonveg", label: "Non-Veg" },
];
const ALLERGENS = ["peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"];

export default function SignupPage() {
  const router = useRouter();
  const setAuth = useAppStore((s) => s.setAuth);
  const pushToast = useAppStore((s) => s.pushToast);

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [city, setCity] = useState("Bengaluru");
  const [diet, setDiet] = useState("veg");
  const [allergens, setAllergens] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const toggleAllergen = (a: string) => {
    setAllergens((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await api.register({ name, email, password, city, diet, allergens });
      setAuth(res.access_token, res.user);
      pushToast("Account created! Personalize your preferences.", "success");
      router.push("/onboarding");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create account");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-surface-bg px-4 py-10">
      <div className="w-full max-w-lg rounded-3xl border border-surface-border bg-surface-card p-8 shadow-card">
        <TwiggyLogo />
        <h1 className="mt-6 text-2xl font-bold text-ink">Create your account</h1>
        <p className="mt-1 text-sm text-ink-muted">Your dietary &amp; allergy profile is enforced on every single order.</p>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-ink-secondary">Full name</label>
              <input required value={name} onChange={(e) => setName(e.target.value)} placeholder="Aarav Sharma" className="input" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-ink-secondary">City</label>
              <select value={city} onChange={(e) => setCity(e.target.value)} className="input">
                {CITIES.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-ink-secondary">Email</label>
            <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" className="input" />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-ink-secondary">Password</label>
            <input type="password" required minLength={6} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Min. 6 characters" className="input" />
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-ink-secondary">Dietary preference</label>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {DIETS.map((d) => (
                <button
                  key={d.id}
                  type="button"
                  onClick={() => setDiet(d.id)}
                  className={`rounded-xl border px-2 py-2 text-xs font-semibold transition-all ${
                    diet === d.id
                      ? "border-brand bg-brand-soft text-brand"
                      : "border-surface-border bg-surface-bg text-ink-secondary hover:border-brand/50"
                  }`}
                >
                  {d.label}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-ink-secondary">Allergies to strictly block</label>
            <div className="flex flex-wrap gap-1.5">
              {ALLERGENS.map((a) => (
                <button
                  key={a}
                  type="button"
                  onClick={() => toggleAllergen(a)}
                  className={`rounded-full border px-3 py-1 text-xs font-medium capitalize transition-all ${
                    allergens.includes(a)
                      ? "border-red-300 bg-red-50 text-red-700"
                      : "border-surface-border bg-surface-bg text-ink-secondary hover:border-red-200"
                  }`}
                >
                  {a.replace("_", " ")}
                </button>
              ))}
            </div>
          </div>

          {error && (
            <div className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-700">
              {error}
            </div>
          )}

          <button type="submit" disabled={loading} className="btn-primary w-full">
            {loading ? "Creating account..." : "Create account"}
            <ArrowRight className="h-4 w-4" />
          </button>
        </form>

        <p className="mt-5 text-center text-xs text-ink-muted">
          Already have an account?{" "}
          <Link href="/login" className="font-semibold text-brand hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
