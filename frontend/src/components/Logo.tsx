import { cn } from "@/lib/utils";

export function TwiggyLogo({ compact = false, className }: { compact?: boolean; className?: string }) {
  return (
    <div className={cn("flex items-center gap-2.5 select-none", className)}>
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-[#FF6E3B] to-[#E84510] shadow-float">
        <svg viewBox="0 0 28 28" className="h-5 w-5 text-white" fill="none" aria-hidden="true">
          <path
            d="M5 17.5C5 12.8 9.03 9 14 9s9 3.8 9 8.5v1a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 5 18.5v-1Z"
            fill="currentColor"
            fillOpacity="0.95"
          />
          <path
            d="M14 5.5c.6 1.5 1.6 2.1 2.7 2.5-1.1.4-2.1 1-2.7 2.5-.6-1.5-1.6-2.1-2.7-2.5 1.1-.4 2.1-1 2.7-2.5Z"
            fill="#FFE082"
          />
          <rect x="7" y="21.5" width="14" height="2" rx="1" fill="currentColor" fillOpacity="0.8" />
        </svg>
      </div>
      {!compact && (
        <div className="leading-tight">
          <div className="text-[15px] font-bold tracking-tight text-ink">
            Twiggy <span className="text-brand">Genie</span>
          </div>
          <div className="text-[10px] font-medium uppercase tracking-wider text-ink-muted">AI Food Concierge</div>
        </div>
      )}
    </div>
  );
}
