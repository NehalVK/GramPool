/** The v2 household kit (DESIGN.md): the yellow board, money stamps, pack glyphs, prices and the quantity stepper. */
import { Check, Minus, Plus, Trash2, Truck } from "lucide-react";
import { useState, type ReactNode } from "react";
import { iconFor } from "@/components/icons";
import { inr } from "@/lib/format";
import type { Lang } from "@/lib/i18n";
import { emojiFor } from "@/lib/productEmoji";
import { cn } from "@/lib/utils";

/** A station-style name board: the place in up to three scripts, stacked. */
export function VillageBoard({ names, sub, size = "lg" }: { names: Record<string, string>; sub?: ReactNode; size?: "sm" | "lg" }) {
  const order = ["kn", "hi", "en"].filter((k) => names?.[k]);
  return (
    <div className={cn("board text-center", size === "lg" ? "px-5 py-4" : "px-3 py-1.5")}>
      {order.map((k, i) => (
        <div
          key={k}
          className={cn(
            "font-bold leading-tight",
            size === "lg" ? (i === 0 ? "text-[2.375rem]" : "text-h2") : i === 0 ? "text-[1.0625rem]" : "hidden",
            k === "en" && "wide",
          )}
        >
          {names[k]}
        </div>
      ))}
      {sub ? <div className={cn("mt-1 font-medium", size === "lg" ? "text-body-lg" : "text-small")}>{sub}</div> : null}
    </div>
  );
}

export function Stamp({ children, flat = false, className }: { children: ReactNode; flat?: boolean; className?: string }) {
  return <span className={cn("stamp", flat && "stamp-flat", className)}>{children}</span>;
}

// The product pictures drawn by tools/product_pictures/make.py: "tomato", "sunflower-oil", "sunflower-oil.tin" ...
// Each is its own small file (never folded into the script), fetched when a product is first shown and then cached.
const PICTURES: Record<string, string> = Object.fromEntries(
  Object.entries(import.meta.glob("../assets/products/*.svg", { eager: true, query: "?no-inline", import: "default" }) as Record<string, string>)
    .map(([path, url]) => [path.slice(path.lastIndexOf("/") + 1, -4), url]),
);

/** The picture for a product type in a given pack ("sunflower-oil" in a "tin" is the 5 L tin), if there is one. */
export function pictureFor(type?: string | null, pack?: string | null): string | undefined {
  if (!type) return undefined;
  return (pack ? PICTURES[`${type}.${pack}`] : undefined) ?? PICTURES[type];
}

/** A product on a tinted square: a picture of the fruit or vegetable itself, or of its pack (pouch, tin, bag,
 *  packet, bottle). A product without a picture, or one whose picture cannot load, shows its icon instead. */
export function PackGlyph({ icon, color, size = "md", type, pack }: {
  icon: string; color?: string; size?: "sm" | "md" | "lg"; type?: string | null; pack?: string | null;
}) {
  const [broken, setBroken] = useState(false);
  const src = broken ? undefined : pictureFor(type, pack);
  const box = { sm: "h-12 w-12", md: "h-16 w-16", lg: "h-28 w-28" }[size];
  const tint = color ?? "#0b5cad";
  if (src) {
    return (
      <div className={cn("shrink-0 overflow-hidden rounded-md", box)} style={{ background: `${tint}1a` }}>
        <img src={src} alt="" draggable={false} decoding="async" loading={size === "lg" ? "eager" : "lazy"}
             className="h-full w-full select-none" onError={() => setBroken(true)} />
      </div>
    );
  }
  const Icon = iconFor(icon);
  const ic = { sm: "h-6 w-6", md: "h-8 w-8", lg: "h-12 w-12" }[size];
  return (
    <div className={cn("grid shrink-0 place-items-center rounded-md", box)} style={{ background: `${tint}1a`, color: tint }}>
      <Icon className={ic} strokeWidth={1.75} aria-hidden />
    </div>
  );
}

/** The product's emoji in front of its name (🍅 Tomato). Screen readers skip it: the name says the same. */
export function ProductEmoji({ type }: { type?: string | null }) {
  const e = emojiFor(type);
  return e ? <span aria-hidden="true" className="mr-1.5">{e}</span> : null;
}

/** Pool price now, the most you can pay, and the village shop, with the saving against the shop. */
export function PriceBlock({ now, ceiling, local, labels, align = "right" }: {
  now: number; ceiling: number; local: number; align?: "left" | "right";
  labels: { now: string; atMost: string; shop: string };
}) {
  const save = local > 0 ? Math.round(((local - now) / local) * 100) : 0;
  return (
    <div className={cn("num", align === "right" ? "text-right" : "text-left")}>
      <div className="text-[1.375rem] font-bold leading-7">{inr(now)}</div>
      <div className="text-small text-muted-foreground">
        {labels.atMost} {inr(ceiling)}
      </div>
      <div className="text-small text-muted-foreground">
        {labels.shop} {inr(local)}
        {save > 0 ? <span className="ml-1 font-semibold text-success">−{save}%</span> : null}
      </div>
    </div>
  );
}

/** − qty +; at one the minus becomes a bin that removes the line. 48 px tall for thumbs. */
export function QtyStepper({ qty, onChange, onRemove, disabled, label }: {
  qty: number; onChange: (q: number) => void; onRemove: () => void; disabled?: boolean; label: string;
}) {
  return (
    <div className="inline-flex h-12 items-stretch overflow-hidden rounded-md border border-primary bg-white" role="group" aria-label={label}>
      <button
        className="grid w-12 place-items-center text-primary hover:bg-primary-soft disabled:opacity-40"
        onClick={() => (qty <= 1 ? onRemove() : onChange(qty - 1))}
        disabled={disabled}
        aria-label={qty <= 1 ? "Remove" : "One less"}
      >
        {qty <= 1 ? <Trash2 className="h-5 w-5" /> : <Minus className="h-5 w-5" />}
      </button>
      <span className="grid min-w-10 place-items-center border-x border-primary/30 px-1 text-[1.125rem] font-bold num" aria-live="polite">
        {qty === 0.5 ? "½" : qty}
      </span>
      <button
        className="grid w-12 place-items-center text-primary hover:bg-primary-soft disabled:opacity-40"
        onClick={() => onChange(qty + 1)}
        disabled={disabled || qty === 0.5}
        aria-label="One more"
      >
        <Plus className="h-5 w-5" />
      </button>
    </div>
  );
}

export function AddButton({ onClick, disabled, label, done }: { onClick: () => void; disabled?: boolean; label: string; done?: boolean }) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      className={cn(
        "inline-flex h-12 min-w-24 items-center justify-center gap-1.5 rounded-md px-4 text-[1.0625rem] font-semibold transition-colors disabled:opacity-45",
        done ? "bg-success-soft text-success" : "bg-primary text-white hover:bg-primary-hover",
      )}
    >
      {done ? <Check className="h-5 w-5" /> : <Plus className="h-5 w-5" />}
      {label}
    </button>
  );
}

/** The shared truck: paid kilograms on the route against the 1,500 kg the truck needs. */
export function TruckMeter({ route, title, lang }: { route: any; title: string; lang: Lang }) {
  if (!route) return null;
  const pct = Math.min(100, (route.paid_kg / route.min_kg) * 100);
  const words = {
    en: { paid: "paid", toGo: "to go", ok: "Truck confirmed", day: "Day" },
    kn: { paid: "ಪಾವತಿ", toGo: "ಬಾಕಿ", ok: "ಲಾರಿ ಖಚಿತ", day: "ದಿನ" },
    hi: { paid: "भुगतान", toGo: "बाकी", ok: "ट्रक पक्का", day: "दिन" },
  }[lang];
  return (
    <section aria-label={title} className="rounded-md border p-4">
      <div className="flex items-baseline justify-between gap-2">
        <h2 className="text-body-lg font-semibold">{title}</h2>
        <span className="text-small text-muted-foreground num">
          {words.day} {route.day_n}/{route.pool_days}
        </span>
      </div>
      <div className="mt-3 h-9 overflow-hidden rounded-[4px] border-2 border-ink bg-white">
        <div className="relative h-full bg-board transition-[width] duration-700" style={{ width: `${Math.max(pct, 4)}%` }}>
          <Truck className="absolute right-1 top-1/2 h-5 w-5 -translate-y-1/2" aria-hidden />
        </div>
      </div>
      <div className="mt-2 flex items-baseline justify-between gap-2 num">
        <span>
          <b className="text-h3">{Math.round(route.paid_kg).toLocaleString("en-IN")}</b>
          <span className="text-muted-foreground"> / {route.min_kg.toLocaleString("en-IN")} kg {words.paid}</span>
        </span>
        {route.confirmed ? (
          <span className="font-semibold text-success">{words.ok}</span>
        ) : (
          <span className="font-semibold text-warning">
            {Math.round(route.to_go_kg).toLocaleString("en-IN")} kg {words.toGo}
          </span>
        )}
      </div>
    </section>
  );
}

export function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="rounded-md border border-dashed p-8 text-center">
      <p className="text-body-lg font-semibold">{title}</p>
      {children ? <div className="mx-auto mt-1 max-w-sm text-muted-foreground">{children}</div> : null}
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}

export function Rupees({ v, className }: { v: number | null | undefined; className?: string }) {
  return <span className={cn("num", className)}>{inr(v)}</span>;
}
