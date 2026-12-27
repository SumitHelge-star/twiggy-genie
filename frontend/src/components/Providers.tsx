"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";
import { useEffect, useState } from "react";
import { useAppStore } from "@/store/useAppStore";

export function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () => new QueryClient({ defaultOptions: { queries: { staleTime: 30_000, retry: 1 } } })
  );
  const hydrateAuth = useAppStore((s) => s.hydrateAuth);
  const toasts = useAppStore((s) => s.toasts);
  const dismissToast = useAppStore((s) => s.dismissToast);

  useEffect(() => {
    hydrateAuth();
  }, [hydrateAuth]);

  return (
    <QueryClientProvider client={queryClient}>
      {children}
      <div className="pointer-events-none fixed right-4 top-4 z-[90] flex flex-col gap-2">
        <AnimatePresence>
          {toasts.map((t) => (
            <motion.div
              key={t.id}
              initial={{ opacity: 0, y: 12, scale: 0.96 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 8, scale: 0.96 }}
              className="pointer-events-auto flex items-center gap-2.5 rounded-xl border border-surface-border bg-surface-card px-4 py-3 text-sm font-medium text-ink shadow-card"
            >
              {t.tone === "success" && <CheckCircle2 className="h-4 w-4 text-emerald-600" />}
              {t.tone === "error" && <AlertCircle className="h-4 w-4 text-red-600" />}
              {t.tone === "info" && <Info className="h-4 w-4 text-brand" />}
              <span>{t.message}</span>
              <button
                onClick={() => dismissToast(t.id)}
                className="ml-1 text-ink-muted hover:text-ink"
                aria-label="Dismiss notification"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </QueryClientProvider>
  );
}
