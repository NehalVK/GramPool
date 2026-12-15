/** Shop, product, cart, orders and tracking. Used by buyers (their home) and helpers (each person they help). */
import { ArrowLeft, Check, ChevronRight, MapPin, PackageCheck, Search, ShieldCheck, Truck, X } from "lucide-react";
import { WeatherNote } from "@/components/Weather";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { MicButton, Notice, SpeakButton, Spinner, TestModeBadge, TruckLoader } from "@/components/common";
import { MapView } from "@/components/MapView";
import { iconFor } from "@/components/icons";
import { AddButton, EmptyState, PackGlyph, ProductEmoji, QtyStepper, Stamp } from "@/components/kit";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { Input, Textarea } from "@/components/ui/misc";
import { del, get, post, put } from "@/lib/api";
import { explain } from "@/lib/auth";
import { clockText, inr, kg as kgText, when } from "@/lib/format";
import { mapsLink } from "@/lib/geo";
import { C, useLang, useT } from "@/lib/i18n";
import { useLive, usePoll } from "@/lib/live";
import { cn } from "@/lib/utils";
import { S } from "./words";

// ------------------------------------------------------------------------------------------- household context
type HH = { id: string; name: string; kind: string; place_name: string; served: boolean; phone: string; lat: number; lng: number;
  hub: { id: string; name: string } | null; landmark?: string; address_line?: string; language?: string; notify?: string;
  digipin?: string };
type Ctx = { hh: HH; base: string; helper: boolean; cart: any; reloadCart: () => Promise<void>;
  setQty: (sku: string, qty: number) => Promise<void>; reloadHH: () => void };
const HHContext = createContext<Ctx | null>(null);
export const useHH = () => useContext(HHContext)!;

export function HouseholdProvider({ hid, base, helper, children }: { hid: string; base: string; helper: boolean; children: ReactNode }) {
  const { lang } = useLang();
  const [hh, setHH] = useState<HH | null>(null);
  const [cart, setCart] = useState<any>(null);
  const reloadHH = useCallback(() => {
    get<{ households: HH[] }>("/api/households").then((r) => setHH(r.households.find((x) => x.id === hid) ?? null)).catch(() => {});
  }, [hid]);
  const reloadCart = useCallback(async () => {
    try {
      setCart(await get(`/api/households/${hid}/cart`));
    } catch {
      /* shown on the cart screen */
    }
  }, [hid]);
  useEffect(() => {
    reloadHH();
    reloadCart();
  }, [reloadHH, reloadCart, lang]);
  const setQty = useCallback(async (sku: string, qty: number) => {
    try {
      setCart(await put(`/api/households/${hid}/cart`, { sku_id: sku, qty }));
    } catch (e) {
      toast.error(explain(e, lang));
    }
  }, [hid, lang]);
  if (!hh) return <div className="grid min-h-[60dvh] place-items-center"><TruckLoader /></div>;
  return <HHContext.Provider value={{ hh, base, helper, cart, reloadCart, setQty, reloadHH }}>{children}</HHContext.Provider>;
}

export function cartCount(cart: any): number {
  return (cart?.lines ?? []).reduce((n: number, l: any) => n + l.qty, 0);
}

// ------------------------------------------------------------------------------------------- items
function save(now?: number | null, local?: number | null) {
  return now && local ? Math.round(((local - now) / local) * 100) : 0;
}

export function ItemRow({ it, compact = false }: { it: any; compact?: boolean }) {
  const t = useT(S);
  const { cart, setQty, base } = useHH();
  const nav = useNavigate();
  const line = cart?.lines?.find((l: any) => l.sku_id === it.id);
  const pct = save(it.now_rs, it.local_rs);
  return (
    <div className="flex items-center gap-3 py-3">
      <button className="flex min-w-0 flex-1 items-center gap-3 text-left" onClick={() => nav(`${base}/shop/item/${it.id}`)}>
        <PackGlyph icon={it.icon} color={it.color} size={compact ? "sm" : "md"} type={it.type_id} pack={it.container} />
        <span className="min-w-0">
          <span className="block font-semibold leading-snug"><ProductEmoji type={it.type_id} />{it.name}</span>
          <span className="block text-small text-muted-foreground">
            {it.pack}
            {it.fresh ? <span className="ml-1.5 rounded bg-success-soft px-1.5 py-px text-[12px] font-bold text-success">{t("fresh")}</span> : null}
          </span>
          {it.orderable ? (
            <span className="mt-0.5 flex flex-wrap items-baseline gap-x-2 num">
              <b className="text-body-lg">{inr(it.now_rs)}</b>
              <span className="text-small text-muted-foreground">{t("shopPrice")} <s>{inr(it.local_rs)}</s></span>
              {pct > 0 ? <span className="text-small font-semibold text-success">{t("save", { p: pct })}</span> : null}
            </span>
          ) : (
            <span className="mt-0.5 block text-small text-warning">
              {it.first_tier > 1 ? t("opensAt", { n: it.first_tier }) : t("notYetWhy")}
            </span>
          )}
        </span>
      </button>
      {it.orderable ? (
        line ? (
          <QtyStepper qty={line.qty} label={it.name} onChange={(q) => setQty(it.id, q)} onRemove={() => setQty(it.id, 0)} />
        ) : (
          <AddButton label={t("add")} onClick={() => setQty(it.id, 1)} />
        )
      ) : (
        <span className="rounded bg-surface px-2 py-1 text-small font-semibold text-muted-foreground">{t("notYet")}</span>
      )}
    </div>
  );
}

export function useAisles() {
  const { lang } = useLang();
  const [aisles, setAisles] = useState<any[]>([]);
  useEffect(() => {
    get<{ aisles: any[] }>("/api/shop/aisles").then((r) => setAisles(r.aisles)).catch(() => {});
  }, [lang]);
  return aisles;
}

export function AisleGrid() {
  const aisles = useAisles();
  const { base } = useHH();
  return (
    <div className="grid grid-cols-3 gap-2 sm:grid-cols-4">
      {aisles.map((a) => {
        const Icon = iconFor(a.icon);
        return (
          <Link key={a.id} to={`${base}/shop?aisle=${a.id}`}
                className={cn("flex flex-col items-center gap-1.5 rounded-md border p-3 text-center hover:border-primary hover:bg-primary-soft",
                  a.id === "fresh" && "border-success/50 bg-success-soft")}>
            <Icon className={cn("h-7 w-7", a.id === "fresh" ? "text-success" : "text-primary")} />
            <span className="text-small font-semibold leading-tight">{a.name}</span>
          </Link>
        );
      })}
    </div>
  );
}

// ------------------------------------------------------------------------------------------- shop
export function ShopView() {
  const t = useT(S);
  const tc = useT(C);
  const { lang } = useLang();
  const { hh } = useHH();
  const [params, setParams] = useSearchParams();
  const aisle = params.get("aisle") ?? "";
  const [q, setQ] = useState(params.get("q") ?? "");
  const [res, setRes] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const aisles = useAisles();
  const query = params.get("q") ?? "";

  useEffect(() => {
    setBusy(true);
    const u = `/api/shop/items?household=${hh.id}&aisle=${encodeURIComponent(aisle)}&q=${encodeURIComponent(query)}`;
    get(u).then(setRes).catch((e) => toast.error(explain(e, lang))).finally(() => setBusy(false));
  }, [aisle, query, hh.id, lang]);

  const run = (text: string, replace = false) => {
    const next = new URLSearchParams(params);
    if (text.trim()) next.set("q", text.trim());
    else next.delete("q");
    next.delete("aisle");
    setParams(next, { replace });
  };
  // search as you type: a short pause runs it (Enter, or the phone keyboard's search key, runs it at once)
  useEffect(() => {
    if (q.trim() === query) return;
    const id = window.setTimeout(() => run(q, true), 450);
    return () => window.clearTimeout(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q, query]);
  const found = res?.found;
  return (
    <div className="space-y-4">
      <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); run(q); }}>
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-muted-foreground" />
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("searchPh")} className="h-12 pl-10 text-body-lg"
                 aria-label={tc("search")} enterKeyHint="search" autoComplete="off" />
          {q ? (
            <button type="button" className="absolute right-2 top-1/2 -translate-y-1/2 p-1" aria-label={tc("close")}
                    onClick={() => { setQ(""); run(""); }}>
              <X className="h-4 w-4" />
            </button>
          ) : null}
        </div>
        <MicButton onText={(s) => { setQ(s); run(s); }} className="h-12 w-12" />
      </form>
      <div className="-mx-3 flex gap-2 overflow-x-auto px-3 pb-1">
        <button onClick={() => { setQ(""); setParams({}); }}
                className={cn("shrink-0 rounded-full border px-3.5 py-1.5 font-semibold", !aisle && !query ? "border-ink bg-ink text-white" : "bg-white")}>
          {t("all")}
        </button>
        {aisles.map((a) => (
          <button key={a.id} onClick={() => { setQ(""); setParams({ aisle: a.id }); }}
                  className={cn("shrink-0 rounded-full border px-3.5 py-1.5 font-semibold",
                    aisle === a.id ? "border-ink bg-ink text-white" : a.id === "fresh" ? "border-success/40 bg-success-soft" : "bg-white")}>
            {a.name}
          </button>
        ))}
      </div>
      {aisle === "fresh" ? <Notice tone="ok">{t("freshNote")}</Notice> : null}
      {found?.status === "choose" && found.question ? <Notice tone="info"><b>{t("which")}</b> {found.question}</Notice> : null}
      {found?.status === "not_sold" ? <Notice tone="warn">{found.reason || t("notSold")}</Notice> : null}
      {busy && !res ? <div className="grid place-items-center py-10"><Spinner /></div> : null}
      {res && !res.items.length ? <EmptyState title={t("nothingFound", { q: query || "" })} /> : null}
      <div className="divide-y">{(res?.items ?? []).map((it: any) => <ItemRow key={it.id} it={it} />)}</div>
    </div>
  );
}

// ------------------------------------------------------------------------------------------- product
export function ProductView() {
  const t = useT(S);
  const tc = useT(C);
  const { lang } = useLang();
  const { id } = useParams();
  const { hh, cart, setQty } = useHH();
  const nav = useNavigate();
  const [it, setIt] = useState<any>(null);
  useEffect(() => {
    get(`/api/shop/items/${id}?household=${hh.id}`).then(setIt).catch((e) => toast.error(explain(e, lang)));
  }, [id, hh.id, lang]);
  if (!it) return <div className="grid place-items-center py-20"><Spinner /></div>;
  const line = cart?.lines?.find((l: any) => l.sku_id === it.id);
  const say = t("sayItem", { name: it.name, pack: it.pack, now: it.now_rs ?? "-", max: it.ceiling_rs ?? "-", shop: it.local_rs });
  return (
    <div className="space-y-5">
      <button className="inline-flex items-center gap-1 font-semibold text-primary" onClick={() => nav(-1)}>
        <ArrowLeft className="h-5 w-5" /> {tc("back")}
      </button>
      <div className="flex items-start gap-4">
        <PackGlyph icon={it.icon} color={it.color} size="lg" type={it.type_id} pack={it.container} />
        <div className="min-w-0 flex-1">
          <h1 className="text-h2 font-bold leading-tight"><ProductEmoji type={it.type_id} />{it.name}</h1>
          <p className="text-muted-foreground">{it.pack}{it.brand ? ` · ${it.brand}` : ""}</p>
          {it.fresh ? <p className="mt-1 text-small font-semibold text-success">{t("freshNote")}</p> : null}
        </div>
      </div>
      <div className="grid grid-cols-3 gap-2 text-center num">
        <div className="rounded-md bg-primary-soft p-3"><div className="text-small">{t("now")}</div><div className="text-h2 font-bold">{inr(it.now_rs)}</div></div>
        <div className="rounded-md border p-3"><div className="text-small">{t("atMost")}</div><div className="text-h3 font-bold">{inr(it.ceiling_rs)}</div></div>
        <div className="rounded-md border p-3"><div className="text-small">{t("shopPrice")}</div><div className="text-h3 font-bold"><s>{inr(it.local_rs)}</s></div></div>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        {it.orderable ? (
          line ? <QtyStepper qty={line.qty} label={it.name} onChange={(q) => setQty(it.id, q)} onRemove={() => setQty(it.id, 0)} />
            : <AddButton label={t("add")} onClick={() => setQty(it.id, 1)} />
        ) : <Notice tone="warn">{it.first_tier > 1 ? t("opensAt", { n: it.first_tier }) : t("notYetWhy")}</Notice>}
        <SpeakButton text={say} />
      </div>
      {it.ceiling_rs ? <Notice tone="info">{t("ceilingNote", { max: inr(it.ceiling_rs) })}</Notice> : null}
      {it.breakdown ? (
        <section className="rounded-md border p-4">
          <h2 className="mb-2 font-bold">{t("priceParts")}</h2>
          <ul className="space-y-1.5 num">
            {it.breakdown.parts.map((p: any) => (
              <li key={p.key} className="flex justify-between gap-3">
                <span>{t(`part_${p.key}` as keyof typeof S)}</span>
                <span>{inr(p.rs, { paise: true })}</span>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      <section className="rounded-md border p-4">
        <h2 className="mb-2 font-bold">{t("details")}</h2>
        <dl className="grid grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)] gap-x-3 gap-y-1.5 text-small">
          {it.declarations.map((d: any) => (
            <div key={d.label} className="contents"><dt className="text-muted-foreground">{d.label}</dt><dd>{d.value}</dd></div>
          ))}
          {it.seller_names?.length ? <><dt className="text-muted-foreground">{t("soldBy")}</dt><dd>{it.seller_names.join(", ")}</dd></> : null}
        </dl>
      </section>
      {it.others?.length ? (
        <section>
          <h2 className="mb-1 font-bold">{t("otherPacks")}</h2>
          <div className="divide-y">{it.others.map((o: any) => <ItemRow key={o.id} it={o} compact />)}</div>
        </section>
      ) : null}
    </div>
  );
}

// ------------------------------------------------------------------------------------------- cart
export function CartView({ onPaid }: { onPaid?: (orderId: string) => void }) {
  const t = useT(S);
  const tc = useT(C);
  const { lang } = useLang();
  const { hh, cart, setQty, reloadCart, helper, base } = useHH();
  const nav = useNavigate();
  const [voice, setVoice] = useState<any>(null);
  const [paying, setPaying] = useState(false);
  const [busy, setBusy] = useState(false);
  const lines = cart?.lines ?? [];
  const blocked = lines.some((l: any) => !l.orderable);

  const speakIn = async (text: string) => {
    try {
      const r = await post(`/api/households/${hh.id}/cart/voice`, { text });
      setVoice({ ...r, heard: text });
      await reloadCart();
    } catch (e) {
      toast.error(explain(e, lang));
    }
  };

  const pay = async () => {
    setBusy(true);
    try {
      const o = await post(`/api/households/${hh.id}/pay`, { method: "upi_test" });
      toast.success(t("paidOk"));
      setPaying(false);
      await reloadCart();
      onPaid ? onPaid(o.id) : nav(`${base}/orders/${o.id}`);
    } catch (e) {
      toast.error(explain(e, lang));
    } finally {
      setBusy(false);
    }
  };

  const sendLink = async () => {
    setBusy(true);
    try {
      const r = await post(`/api/households/${hh.id}/pay-link`);
      toast.success(t("payLinkSent", { phone: r.sent_to }));
      setPaying(false);
    } catch (e) {
      toast.error(explain(e, lang));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3 rounded-md border bg-primary-soft p-3">
        <MicButton onText={speakIn} big />
        <p className="text-small">{t("voiceHint")}</p>
      </div>
      {voice ? (
        <Notice tone={voice.questions?.length ? "warn" : "ok"}>
          <p className="text-small">{t("heard", { t: voice.heard })}</p>
          {voice.readback ? <p className="font-semibold">{voice.readback}</p> : null}
          {(voice.questions ?? []).map((q: any, i: number) => (
            <div key={i} className="mt-2">
              <p className="font-semibold">{q.question}</p>
              <div className="mt-1 flex flex-wrap gap-2">
                {(q.options ?? []).map((o: any) => (
                  <Button key={o.item_id} size="sm" variant="secondary"
                          onClick={async () => { await setQty(o.item_id, (lines.find((l: any) => l.sku_id === o.item_id)?.qty ?? 0) + (o.qty || 1));
                            setVoice(null); }}>
                    <ProductEmoji type={o.type_id} />{o.label}
                  </Button>
                ))}
              </div>
            </div>
          ))}
        </Notice>
      ) : null}
      {!cart ? <div className="grid place-items-center py-10"><Spinner /></div> : null}
      {cart && !lines.length ? (
        <EmptyState title={t("cartEmpty")} action={<Button asChild size="lg"><Link to={`${base}/shop`}>{t("goShop")}</Link></Button>}>
          {t("cartEmptyHint")}
        </EmptyState>
      ) : null}
      {lines.length ? (
        <>
          <div className="divide-y rounded-md border px-3">
            {lines.map((l: any) => (
              <div key={l.sku_id} className="flex items-center gap-3 py-3">
                <PackGlyph icon={l.icon} color={l.color} size="sm" type={l.type_id} pack={l.container} />
                <div className="min-w-0 flex-1">
                  <div className="font-semibold leading-snug"><ProductEmoji type={l.type_id} />{l.name}</div>
                  <div className="text-small text-muted-foreground">{l.pack}</div>
                  {l.orderable ? (
                    <div className="text-small num">{inr(l.now_rs)} · {t("atMost")} {inr(l.ceiling_rs)}</div>
                  ) : <div className="text-small font-semibold text-warning">{t("notYet")}</div>}
                </div>
                <QtyStepper qty={l.qty} label={l.name} onChange={(q) => setQty(l.sku_id, q)} onRemove={() => setQty(l.sku_id, 0)} />
              </div>
            ))}
          </div>
          <div className="space-y-1.5 rounded-md border p-4 num">
            <div className="flex justify-between"><span>{t("totalNow")}</span><b>{inr(cart.totals.now_rs)}</b></div>
            <div className="flex justify-between text-h3"><span className="font-semibold">{t("totalMax")}</span><b>{inr(cart.totals.ceiling_rs)}</b></div>
            <div className="flex justify-between text-muted-foreground"><span>{t("totalShop")}</span><s>{inr(cart.totals.local_rs)}</s></div>
            <div className="flex justify-between text-small text-muted-foreground"><span>{t("weight")}</span><span>{kgText(cart.totals.kg)}</span></div>
          </div>
          {!hh.served ? <Notice tone="warn">{t("notServed")}</Notice> : null}
          {blocked ? <Notice tone="warn">{t("cantPay")}</Notice> : null}
          <Button size="xl" className="w-full" disabled={!hh.served || blocked} onClick={() => setPaying(true)}>
            <ShieldCheck className="h-5 w-5" /> {t("pay", { amount: inr(cart.totals.ceiling_rs) })}
          </Button>
          <Button variant="ghost" className="w-full" onClick={async () => { await del(`/api/households/${hh.id}/cart`); reloadCart(); }}>
            {t("clearCart")}
          </Button>
        </>
      ) : null}
      <Dialog open={paying} onOpenChange={setPaying}>
        <DialogContent className="max-w-md">
          <DialogTitle>{t("payTitle")}</DialogTitle>
          <div className="space-y-3">
            <p className="text-body-lg">{t("payBody", { amount: inr(cart?.totals?.ceiling_rs) })}</p>
            <p className="text-small font-semibold">{t("payNoPin")}</p>
            <TestModeBadge />
            {helper && hh.kind === "helped" ? (
              <>
                <Button size="lg" className="w-full" variant="secondary" disabled={busy} onClick={sendLink}>
                  {t("payLink", { name: hh.name })}
                </Button>
                <p className="text-center text-small text-muted-foreground">{t("orPayYourself")}</p>
              </>
            ) : null}
            <Button size="xl" className="w-full" disabled={busy} onClick={pay}>
              {busy ? <Spinner className="text-white" /> : <ShieldCheck className="h-5 w-5" />} {t("payConfirm")}
            </Button>
            <Button variant="ghost" className="w-full" onClick={() => setPaying(false)}>{tc("cancel")}</Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

// ------------------------------------------------------------------------------------------- orders
export function stateLabel(t: (k: keyof typeof S) => string, s: string) {
  return t(`st_${s}` as keyof typeof S) || s;
}

export function OrdersView() {
  const t = useT(S);
  const { lang } = useLang();
  const { hh, base } = useHH();
  const [orders, setOrders] = useState<any[] | null>(null);
  const load = useCallback(() => get(`/api/households/${hh.id}/orders`).then((r) => setOrders(r.orders)).catch(() => {}), [hh.id]);
  usePoll(load, 30000, [hh.id, lang]);
  useLive(() => load());
  if (!orders) return <div className="grid place-items-center py-20"><Spinner /></div>;
  if (!orders.length) return <EmptyState title={t("noOrders")} />;
  return (
    <div className="space-y-2">
      {orders.map((o) => (
        <Link key={o.id} to={`${base}/orders/${o.id}`} className="flex items-center gap-3 rounded-md border p-3 hover:bg-surface">
          <PackageCheck className={cn("h-7 w-7", o.state === "delivered" ? "text-success" : "text-primary")} />
          <div className="min-w-0 flex-1">
            <div className="font-semibold">{stateLabel(t, o.state)}</div>
            <div className="text-small text-muted-foreground">{when(o.paid_at || o.created_at)} · {o.lines.length} × · {inr(o.totals.final_rs ?? o.totals.ceiling_rs)}</div>
          </div>
          <ChevronRight className="h-5 w-5 text-muted-foreground" />
        </Link>
      ))}
    </div>
  );
}

export function Steps({ steps }: { steps: { key: string; done: boolean }[] }) {
  const t = useT(S);
  const next = steps.findIndex((s) => !s.done);
  return (
    <ol className="grid gap-1.5 sm:grid-cols-5 sm:gap-1" aria-label={t("progress")}>
      {steps.map((s, i) => (
        <li key={s.key} className="flex items-center gap-3 sm:block sm:text-center" aria-current={i === next ? "step" : undefined}>
          <span className={cn("grid h-8 w-8 shrink-0 place-items-center rounded-full border-2 text-small font-bold sm:mx-auto sm:mb-1",
            s.done ? "border-success bg-success text-white" : i === next ? "border-primary text-primary" : "border-input text-muted-foreground")}>
            {s.done ? <Check className="h-4 w-4" aria-hidden /> : i + 1}
          </span>
          <span className={cn("block leading-snug sm:text-small sm:leading-tight",
            s.done ? "font-semibold" : i === next ? "font-semibold text-primary" : "text-muted-foreground")}>
            {stateLabel(t, s.key)}{s.done ? <span className="sr-only"> ({t("stepDone")})</span> : null}
          </span>
        </li>
      ))}
    </ol>
  );
}

/** The truck card is for a bag that is still coming: confirmed, packed or on the truck. */
export function showTruck(o: any): boolean {
  return !!o?.tracking && ["frozen", "packed", "out"].includes(o.state);
}

export function TruckCard({ tracking }: { tracking: any }) {
  const t = useT(S);
  const { lang } = useLang();
  if (!tracking) return null;
  const on = tracking.state === "on_route" && tracking.position;
  const markers = [
    { id: "home", lat: tracking.home.lat, lng: tracking.home.lng, kind: "home" as const, color: "#c0392b", title: "Home" },
    { id: "hub", lat: tracking.hub.lat, lng: tracking.hub.lng, kind: "hub" as const, color: "#ffcb05", title: tracking.hub.name },
    ...(on ? [{ id: "truck", lat: tracking.position.lat, lng: tracking.position.lng, kind: "truck" as const }] : []),
  ];
  return (
    <section className="space-y-3 rounded-md border p-4">
      <div className="flex flex-wrap items-center gap-2">
        <Truck className="h-6 w-6 text-primary" />
        <h2 className="flex-1 whitespace-nowrap text-body-lg font-bold">{t("truck")} · {tracking.truck}</h2>
        {on ? <span className={cn("rounded px-2 py-0.5 text-small font-semibold", tracking.position.source === "gps" ? "bg-success-soft text-success" : "bg-surface")}>
          {tracking.position.source === "gps" ? t("gps") : t("estimated")}</span> : null}
      </div>
      {on ? (
        <>
          <p className="text-body-lg font-semibold">{t("eta", { t: tracking.eta ? clockText(tracking.eta, lang) : tracking.eta_clock ?? "—" })}</p>
          <p>{(tracking.stops_before ?? 0) === 0 ? t("truckNext") : tracking.stops_before === 1 ? t("truckOne")
            : t("truckOnWay", { n: tracking.stops_before })}</p>
          <WeatherNote weather={tracking.weather} timing={tracking.timing} />
        </>
      ) : <><p>{t("truckWaiting")}</p><WeatherNote weather={tracking.weather} /></>}
      <MapView height={220} markers={markers} fitKey={on ? "on" : "off"} />
      {on ? <a className="inline-flex min-h-10 items-center gap-1 font-semibold text-primary underline" target="_blank" rel="noreferrer"
                href={mapsLink(tracking.position.lat, tracking.position.lng)}><MapPin className="h-4 w-4" />{t("openMaps")}</a> : null}
    </section>
  );
}

export function OrderView() {
  const t = useT(S);
  const tc = useT(C);
  const { lang } = useLang();
  const { oid } = useParams();
  const { base, reloadCart } = useHH();
  const nav = useNavigate();
  const [o, setO] = useState<any>(null);
  const [problem, setProblem] = useState<"confirm" | "report" | null>(null);
  const load = useCallback(() => get(`/api/orders/${oid}`).then(setO).catch((e) => toast.error(explain(e, lang))), [oid, lang]);
  usePoll(load, 20000, [oid, lang]);
  useLive((e) => { if (["orders", "runs", "truck"].includes(e.topic)) load(); });
  if (!o) return <div className="grid place-items-center py-20"><Spinner /></div>;
  const act = async (fn: () => Promise<any>, msg?: string) => {
    try {
      await fn();
      if (msg) toast.success(msg);
      await load();
    } catch (e) {
      toast.error(explain(e, lang));
    }
  };
  const openCase = o.cases?.find((c: any) => c.state === "asked" && !c.choice);
  return (
    <div className="space-y-4">
      <button className="inline-flex min-h-10 items-center gap-1 font-semibold text-primary" onClick={() => nav(`${base}/orders`)}>
        <ArrowLeft className="h-5 w-5" /> {tc("back")}
      </button>
      <div className="flex items-baseline justify-between gap-2">
        <h1 className="text-h2 font-bold">{stateLabel(t, o.state)}</h1>
        {o.anon_id ? <span className="text-small text-muted-foreground">{t("myBatch", { id: o.anon_id })}</span> : null}
      </div>
      <Steps steps={o.steps} />
      {o.can.wait_choice ? (
        <Notice tone="warn">
          <p className="font-semibold">{t("waitAsk")}</p>
          <div className="mt-2 flex flex-wrap gap-2">
            <Button onClick={() => act(() => post(`/api/orders/${o.id}/wait`, { choice: "wait" }))}>{t("wait")}</Button>
            <Button variant="secondary" onClick={() => act(() => post(`/api/orders/${o.id}/wait`, { choice: "refund" }))}>{t("refund")}</Button>
          </div>
        </Notice>
      ) : null}
      {openCase ? (
        <Notice tone="warn">
          <p className="font-semibold">{t("caseAsk")}</p>
          <div className="mt-2 flex gap-2">
            <Button onClick={() => act(() => post(`/api/cases/${openCase.id}/choice`, { choice: "replace" }))}>{t("replace")}</Button>
            <Button variant="secondary" onClick={() => act(() => post(`/api/cases/${openCase.id}/choice`, { choice: "refund" }))}>{t("refund")}</Button>
          </div>
        </Notice>
      ) : null}
      {o.delivery_code ? (
        <div className="board flex items-center justify-between gap-3 px-4 py-3">
          <div>
            <div className="font-semibold">{t("code")}</div>
            <div className="text-small">{t("codeHint")}</div>
          </div>
          <div className="text-[2.2rem] font-bold tracking-[0.3em] num">{o.delivery_code}</div>
        </div>
      ) : null}
      {showTruck(o) ? <TruckCard tracking={o.tracking} /> : null}
      {o.can.confirm ? (
        <div className="grid gap-2">
          <Button size="xl" onClick={() => act(() => post(`/api/orders/${o.id}/confirm`, { problems: [] }))}>
            <PackageCheck className="h-5 w-5" /> {t("gotBag")}
          </Button>
          <Button size="lg" variant="secondary" onClick={() => setProblem("confirm")}>{t("somethingWrong")}</Button>
        </div>
      ) : null}
      <div className="divide-y rounded-md border px-3">
        {o.lines.map((l: any) => (
          <div key={l.sku_id} className="flex items-center gap-3 py-2.5">
            <PackGlyph icon={l.icon} color={l.color} size="sm" type={l.type_id} pack={l.container} />
            <div className="min-w-0 flex-1">
              <div className="font-semibold"><ProductEmoji type={l.type_id} />{l.name}</div>
              <div className="text-small text-muted-foreground">{l.pack} · {l.qty} ×</div>
              {l.refunded_qty ? <div className="text-small text-warning">{t("shortfall", { n: l.refunded_qty })}</div> : null}
            </div>
            <div className="text-right num">
              {l.final_rs ? <div className="font-semibold">{inr(l.final_rs)} <span className="text-small font-normal">{t("each")}</span></div>
                : <div className="font-semibold">{t("atMost")} {inr(l.ceiling_rs)}</div>}
            </div>
          </div>
        ))}
      </div>
      {o.money ? (
        <div className="flex flex-wrap gap-3">
          <Stamp>{t("held")} {inr(o.money.held_rs)}</Stamp>
          {o.money.refunded_rs ? <Stamp>{t("returned")} {inr(o.money.refunded_rs)}</Stamp> : null}
          {o.money.released_rs ? <Stamp>{t("released")} {inr(o.money.released_rs)}</Stamp> : null}
          {o.money.still_held_rs && o.state !== "paid" ? <Stamp flat>{t("stillHeld")} {inr(o.money.still_held_rs)}</Stamp> : null}
        </div>
      ) : null}
      <div className="flex flex-wrap gap-2">
        {o.can.withdraw ? (
          <Button variant="secondary" onClick={() => act(async () => { await post(`/api/orders/${o.id}/withdraw`); await reloadCart(); nav(`${base}/cart`); }, t("withdrawn"))}>
            {t("withdraw")}
          </Button>
        ) : null}
        {o.can.problem ? <Button variant="secondary" onClick={() => setProblem("report")}>{t("reportProblem")}</Button> : null}
        {o.run ? <Button variant="quiet" asChild><Link to={`/check/${o.run.id}`}>{tc("checkBatch")}</Link></Button> : null}
      </div>
      <ProblemDialog order={o} mode={problem} onClose={() => setProblem(null)} onDone={load} />
    </div>
  );
}

function ProblemDialog({ order, mode, onClose, onDone }: { order: any; mode: "confirm" | "report" | null; onClose: () => void; onDone: () => void }) {
  const t = useT(S);
  const tc = useT(C);
  const { lang } = useLang();
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [kind, setKind] = useState("quality");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { setCounts({}); setText(""); }, [mode]);
  const items = useMemo(() => Object.entries(counts).filter(([, q]) => q > 0).map(([sku_id, qty]) => ({ sku_id, qty })), [counts]);
  const send = async () => {
    setBusy(true);
    try {
      if (mode === "confirm") await post(`/api/orders/${order.id}/confirm`, { problems: items, text });
      else await post(`/api/orders/${order.id}/problem`, { items, kind, text });
      toast.success(t("reported"));
      onClose();
      onDone();
    } catch (e) {
      toast.error(explain(e, lang));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog open={!!mode} onOpenChange={(v) => !v && onClose()}>
      <DialogContent className="max-w-md">
        <DialogTitle>{t("whichItems")}</DialogTitle>
        <div className="max-h-[55vh] space-y-3 overflow-y-auto">
          {order.lines.filter((l: any) => l.filled > 0).map((l: any) => (
            <div key={l.sku_id} className="flex items-center justify-between gap-2">
              <span className="min-w-0 flex-1 font-semibold"><ProductEmoji type={l.type_id} />{l.name} <span className="font-normal text-muted-foreground">({l.filled})</span></span>
              <QtyStepper qty={counts[l.sku_id] ?? 0} label={l.name} onChange={(q) => setCounts({ ...counts, [l.sku_id]: Math.min(q, l.filled) })}
                          onRemove={() => setCounts({ ...counts, [l.sku_id]: 0 })} />
            </div>
          ))}
          {mode === "report" ? (
            <div className="grid grid-cols-2 gap-2">
              {["damaged", "missing", "wrong", "quality"].map((k) => (
                <button key={k} onClick={() => setKind(k)} className={cn("rounded-md border p-2 font-semibold", kind === k && "border-primary bg-primary-soft")}>
                  {t(`kind_${k}` as keyof typeof S)}
                </button>
              ))}
            </div>
          ) : null}
          <Textarea value={text} onChange={(e) => setText(e.target.value)} placeholder={t("describe")} maxLength={1000} />
        </div>
        <div className="flex gap-2">
          <Button className="flex-1" size="lg" disabled={busy || !items.length} onClick={send}>{t("sendReport")}</Button>
          <Button variant="ghost" onClick={onClose}>{tc("cancel")}</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

// ------------------------------------------------------------------------------------------- home pieces
export function GroupCard({ group }: { group: any }) {
  const t = useT(S);
  if (!group) return null;
  if (!group.in_group) return <Notice tone="info">{t("noGroup")}</Notice>;
  return (
    <section className="space-y-3 rounded-md border p-4">
      <h2 className="text-body-lg font-bold">{group.ready ? t("groupReady") : t("group")}</h2>
      <div className="h-8 overflow-hidden rounded-[4px] border-2 border-ink bg-white">
        <div className={cn("h-full transition-[width] duration-700", group.ready ? "bg-success" : "bg-board")} style={{ width: `${Math.max(group.pct, 4)}%` }} />
      </div>
      <p>{group.ready ? t("groupReadyText", { n: group.houses, v: inr(group.value_rs) })
        : t("groupGrowing", { n: group.houses, v: inr(group.value_rs), th: inr(group.threshold_rs), miss: inr(group.missing_rs) })}</p>
      <p className="text-small text-muted-foreground">{t("truckFill", { kg: Math.round(group.hub_kg).toLocaleString("en-IN"),
        min: Number(group.truck_min_kg).toLocaleString("en-IN") })}</p>
    </section>
  );
}
