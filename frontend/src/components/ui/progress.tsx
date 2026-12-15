import * as ProgressPrimitive from "@radix-ui/react-progress";
import { cn } from "@/lib/utils";

export function Progress({ value = 0, className, indicatorClassName, label }: {
  value?: number; className?: string; indicatorClassName?: string; label?: string;
}) {
  const v = Math.max(0, Math.min(100, value));
  return (
    <ProgressPrimitive.Root className={cn("relative h-4 w-full overflow-hidden rounded-full bg-muted", className)} value={v}
                            aria-label={label} aria-hidden={label ? undefined : true}>
      <ProgressPrimitive.Indicator
        className={cn("h-full bg-primary transition-all duration-700 ease-out", indicatorClassName)}
        style={{ width: `${v}%` }}
      />
    </ProgressPrimitive.Root>
  );
}
