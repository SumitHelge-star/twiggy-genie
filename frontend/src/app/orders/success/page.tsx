"use client";

import { CheckCircle2, MapPin, Sparkles } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { AppShell } from "@/components/AppShell";

function SuccessContent() {
  const params = useSearchParams();
  const orderId = params.get("id") || "";

  return (
    <div className="mx-auto flex max-w-lg flex-col items-center px-4 py-16 text-center">
      <div className="flex h-16 w-16 items-center justify-center rounded-full bg-emerald-100 text-emerald-600 dark:bg-emerald-950/50">
        <CheckCircle2 className="h-9 w-9" />
      </div>
      <h1 className="mt-5 text-2xl font-bold text-ink">Order Confirmed!</h1>
      <p className="mt-2 text-sm text-ink-secondary">
        Your order <span className="font-mono font-bold text-ink">{orderId}</span> has been sent to the kitchen. Watch live progress updates in real time.
      </p>
      <div className="mt-7 flex flex-wrap justify-center gap-3">
        {orderId && (
          <Link href={`/orders/${orderId}`} className="btn-primary">
            <MapPin className="h-4 w-4" /> Track live order
          </Link>
        )}
        <Link href="/" className="btn-secondary">
          <Sparkles className="h-4 w-4" /> Back to Genie Chat
        </Link>
      </div>
    </div>
  );
}

export default function OrderSuccessPage() {
  return (
    <AppShell showCartPanel={false}>
      <Suspense fallback={<div className="p-10 text-center text-sm text-ink-muted">Loading...</div>}>
        <SuccessContent />
      </Suspense>
    </AppShell>
  );
}
