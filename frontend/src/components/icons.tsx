import {
  Apple, Banana, Bean, Candy, Carrot, Cherry, Citrus, Coffee, CookingPot, Cookie, Droplet, Droplets, Egg, Flame, FlaskConical,
  Flower2, Grape, HeartHandshake, Leaf, Milk, Nut, Package, Salad, Shirt, Smile, Soup, Sparkles, SprayCan, Sprout, Tractor,
  WashingMachine, Wheat, type LucideIcon,
} from "lucide-react";
import { cn } from "@/lib/utils";

const MAP: Record<string, LucideIcon> = {
  Droplets, Droplet, Wheat, Soup, Bean, Candy, Coffee, Cookie, WashingMachine, Sparkles, Package, Flame, Smile,
  SprayCan, Milk, FlaskConical, Shirt, Sparkle: Sparkles, CookingPot, Tractor, HeartHandshake,
  Apple, Banana, Carrot, Cherry, Citrus, Grape, Leaf, Salad, Sprout, Nut, Egg, Flower2,
};

export function iconFor(name: string): LucideIcon {
  return MAP[name] ?? Package;
}

export function ItemIcon({ icon, color, size = "md", card }: { icon: string; color?: string; size?: "sm" | "md" | "lg"; card?: string }) {
  const Icon = MAP[icon] ?? Package;
  const box = { sm: "h-8 w-8", md: "h-11 w-11", lg: "h-14 w-14" }[size];
  const ic = { sm: "h-4 w-4", md: "h-6 w-6", lg: "h-7 w-7" }[size];
  return (
    <div className="relative shrink-0">
      <div className={cn("grid place-items-center rounded-md", box)} style={{ background: `${color ?? "#0b5cad"}1f`, color: color ?? "#0b5cad" }}>
        <Icon className={ic} strokeWidth={1.75} />
      </div>
      {card ? (
        <span className="absolute -bottom-1.5 -right-1.5 rounded-sm border border-white bg-ink px-1 text-[10px] font-semibold leading-4 text-white num">
          {card}
        </span>
      ) : null}
    </div>
  );
}
