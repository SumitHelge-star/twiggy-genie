"use client";

import { AppShell } from "@/components/AppShell";
import { SmartCart } from "@/components/SmartCart";

export default function CartPage() {
  return (
    <AppShell showCartPanel={false}>
      <div className="mx-auto max-w-2xl px-4 py-6">
        <div className="card overflow-hidden min-h-[70vh]">
          <SmartCart />
        </div>
      </div>
    </AppShell>
  );
}
