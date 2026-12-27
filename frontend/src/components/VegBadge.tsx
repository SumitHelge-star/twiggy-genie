import { Flame } from "lucide-react";
import { cn, spiceLabel } from "@/lib/utils";

export function VegIndicator({ vegType, className }: { vegType: string; className?: string }) {
  const t = (vegType || "veg").toLowerCase();
  const isVeg = t === "veg";
  const isEgg = t === "egg";
  const borderColor = isVeg ? "border-emerald-600" : isEgg ? "border-amber-500" : "border-red-600";
  const dotColor = isVeg ? "bg-emerald-600" : isEgg ? "bg-amber-500" : "bg-red-600";
  const label = isVeg ? "Vegetarian" : isEgg ? "Contains Egg" : "Non-Vegetarian";

  return (
    <span
      title={label}
      aria-label={label}
      className={cn(
        "inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-[3px] border-[1.5px] bg-white",
        borderColor,
        className
      )}
    >
      <span className={cn("h-2 w-2 rounded-full", dotColor)} />
    </span>
  );
}

export function SpiceBadge({ level }: { level: number }) {
  if (level <= 0) {
    return (
      <span className="inline-flex items-center gap-0.5 rounded-md bg-surface-muted px-1.5 py-0.5 text-[11px] font-medium text-ink-secondary">
        No spice
      </span>
    );
  }
  const color = level >= 4 ? "text-red-600 bg-red-50 dark:bg-red-950/40" : level >= 3 ? "text-orange-600 bg-orange-50 dark:bg-orange-950/40" : "text-amber-700 bg-amber-50 dark:bg-amber-950/40";
  return (
    <span className={cn("inline-flex items-center gap-0.5 rounded-md px-1.5 py-0.5 text-[11px] font-medium", color)}>
      <Flame className="h-3 w-3" />
      {spiceLabel(level)}
    </span>
  );
}
