"use client";

import { ArrowRight, ShieldCheck, Sparkles } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { TwiggyLogo } from "@/components/Logo";
import { API_BASE, api } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";

export default function LoginPage() {
  const router = useRouter();
  const setAuth = useAppStore((s) => s.setAuth);
  const pushToast = useAppStore((s) => s.pushToast);

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [demoEnabled, setDemoEnabled] = useState(false);

  useEffect(() => {
    fetch(`${API_BASE}/api/health`)
      .then((r) => r.json())
      .then((d) => setDemoEnabled(Boolean(d.demo_user_enabled)))
      .catch(() => setDemoEnabled(false));
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await api.login({ email, password });
      setAuth(res.access_token, res.user);
      pushToast(`Welcome back, ${res.user.name.split(" ")[0]}!`, "success");
      router.push(res.user.is_onboarded ? "/" : "/onboarding");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign in failed");
    } finally {
      setLoading(false);
    }
  };

  const fillDemo = () => {
    setEmail("aarav@twiggygenie.ai");
    setPassword("Twiggy@2026");
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-surface-bg px-4 py-10">
      <div className="grid w-full max-w-4xl overflow-hidden rounded-3xl border border-surface-border bg-surface-card shadow-card md:grid-cols-2">
        {/* Visual Side */}
        <div className="relative hidden flex-col justify-between bg-gradient-to-br from-[#FF5C24] via-[#F24B16] to-[#B82D08] p-9 text-white md:flex">
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-white/20 backdrop-blur">
              <Sparkles className="h-5 w-5" />
            </div>
            <span className="text-lg font-bold tracking-tight">Twiggy Genie</span>
          </div>
          <div>
            <h1 className="text-3xl font-bold leading-tight">
              Crave naturally.
              <br />
              Order safely.
            </h1>
            <p className="mt-3 text-sm text-white/85">
              India&apos;s AI-native food concierge powered by a verified remote MCP server, strict dietary &amp; allergen guardrails, and explicit order confirmation.
            </p>
            <div className="mt-6 flex items-center gap-2 rounded-xl bg-white/15 px-3.5 py-2.5 text-xs backdrop-blur">
              <ShieldCheck className="h-4 w-4 shrink-0" />
              <span>120 restaurants · 3,000 dishes · 6 Indian cities</span>
            </div>
          </div>
        </div>

        {/* Form Side */}
        <div className="p-8 md:p-10">
          <div className="mb-7 md:hidden">
            <TwiggyLogo />
          </div>
          <h2 className="text-2xl font-bold text-ink">Sign in</h2>
          <p className="mt-1 text-sm text-ink-muted">Continue to your personalized AI food assistant.</p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-semibold text-ink-secondary">Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="input"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-semibold text-ink-secondary">Password</label>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="input"
              />
            </div>

            {error && (
              <div className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-700">
                {error}
              </div>
            )}

            <button type="submit" disabled={loading} className="btn-primary w-full">
              {loading ? "Signing in..." : "Sign in"}
              <ArrowRight className="h-4 w-4" />
            </button>
          </form>

          {demoEnabled && (
            <button
              type="button"
              onClick={fillDemo}
              className="btn-secondary mt-3 w-full text-xs"
            >
              Fill Demo Account (aarav@twiggygenie.ai)
            </button>
          )}

          <p className="mt-6 text-center text-xs text-ink-muted">
            New to Twiggy Genie?{" "}
            <Link href="/signup" className="font-semibold text-brand hover:underline">
              Create an account
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
