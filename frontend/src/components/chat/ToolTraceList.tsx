"use client";

import { AlertCircle, CheckCircle2, ChevronDown, ChevronRight, Wrench } from "lucide-react";
import { useState } from "react";
import type { ToolTrace } from "@/lib/types";
import { cn } from "@/lib/utils";

export function ToolTraceList({ traces }: { traces?: ToolTrace[] }) {
  const [open, setOpen] = useState(false);
  if (!traces || traces.length === 0) return null;

  const totalMs = traces.reduce((acc, t) => acc + (t.duration_ms || 0), 0);

  return (
    <div className="mb-2 rounded-xl border border-surface-border bg-surface-bg/80">
      <button
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center justify-between gap-2 px-3 py-1.5 text-xs text-ink-secondary hover:text-ink"
      >
        <span className="flex items-center gap-1.5 font-medium">
          <Wrench className="h-3.5 w-3.5 text-brand" />
          Used {traces.length} MCP tool{traces.length > 1 ? "s" : ""} · {totalMs}ms
        </span>
        {open ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
      </button>
      {open && (
        <div className="space-y-1.5 border-t border-surface-border px-3 py-2 text-[11px]">
          {traces.map((t, i) => (
            <div key={`${t.tool}-${i}`} className="rounded-lg bg-surface-card p-2 border border-surface-border">
              <div className="flex items-center justify-between gap-2">
                <span className="flex items-center gap-1.5 font-mono font-semibold text-ink">
                  {t.status === "ok" ? (
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                  ) : (
                    <AlertCircle className="h-3.5 w-3.5 text-red-600" />
                  )}
                  {t.tool}
                </span>
                <span className="font-mono text-ink-muted">{t.duration_ms}ms</span>
              </div>
              <p className="mt-1 text-ink-secondary">{t.output_summary}</p>
              <p
                className={cn(
                  "mt-1 truncate font-mono text-[10px] text-ink-muted"
                )}
              >
                args: {JSON.stringify(t.input)}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
