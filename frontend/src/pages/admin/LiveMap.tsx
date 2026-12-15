/** The live map: every house, the group it is in right now, each group's progress, and every truck where it is.
 *  Houses join groups as they pay; the map and the feed change the moment the server regroups a hub. */
import { Plus, Truck } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Notice, Spinner } from "@/components/common";
import { MapView, type MapCircle, type MapLine, type MapMarker } from "@/components/MapView";
import { PageTitle, Panel, Stat } from "@/components/Shell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/misc";
import { Progress } from "@/components/ui/progress";
import { get, post } from "@/lib/api";
import { explain, useAuth } from "@/lib/auth";
import { inr, kg, timeOnly } from "@/lib/format";
import { useLang, useT } from "@/lib/i18n";
import { useLive, usePoll } from "@/lib/live";
import { cn } from "@/lib/utils";
import { useSoon } from "@/pages/hub/HubApp";
import { A } from "./words";

const PALETTE = ["#0b5cad", "#7c3aed", "#db2777", "#0891b2", "#4d7c0f", "#c2410c", "#4338ca", "#be123c", "#0f766e", "#a16207",
  "#6d28d9", "#0369a1"];
const NONE = "#94a3b8";
const ON_TRUCK = "#14213d";

/** One colour per group label (G1, G2…), the same every time the page loads. */
export function groupColor(label?: string | null): string {
  if (!label) return NONE;
  const n = Number(label.replace(/\D/g, "")) || 0;
  return PALETTE[(Math.max(n, 1) - 1) % PALETTE.length];
}

type FeedItem = { key: string; at: number; kind: "joined" | "moved" | "left" | "ready"; name: string; place: string; from?: string | null;
  to?: string | null; value?: number; threshold?: number };

export function LiveMap() {
  const t = useT(A);
  const { lang } = useLang();
  const { config } = useAuth();
  const [sp, setSp] = useSearchParams();
  const hub = sp.get("hub") ?? "";
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState("");
  const [feed, setFeed] = useState<FeedItem[]>([]);
  const [pulse, setPulse] = useState<Record<string, number>>({});
  const [focus, setFocus] = useState<{ lat: number; lng: number } | undefined>();
  const readyRef = useRef<Set<string>>(new Set());
  const load = useCallback(() => get(`/api/admin/map${hub ? `?hub=${encodeURIComponent(hub)}` : ""}`)
    .then((r) => {
      setD(r);
      setErr("");
      readyRef.current = new Set(r.groups.filter((g: any) => g.ready).map((g: any) => `${g.hub_id}:${g.id}`));
    }).catch((e) => setErr(explain(e, lang))), [hub, lang]);
  usePoll(load, 20000, [load]);
  const soon = useSoon(load, 1500);
  useEffect(() => { setFeed([]); setFocus(undefined); }, [hub]);

  useLive((e) => {
    if (e.topic === "groups") {
      const hubId = e.data?.hub_id;
      if (hub && hubId !== hub) return;
      const at = typeof e.ts === "number" ? e.ts * 1000 : Date.now();   // the server's time: a phone's clock can be wrong
      const glowUntil = Date.now() + 6000;                                  // the glow fades on this screen's own clock
      const moves: any[] = e.data?.moves ?? [];
      const items: FeedItem[] = [];
      for (const m of moves) {
        items.push({ key: `${at}-${m.house}`, at, kind: !m.to ? "left" : m.from ? "moved" : "joined", name: m.name, place: m.place,
          from: m.from, to: m.to, value: m.group?.value_rs, threshold: m.group?.threshold_rs });
        const gk = `${hubId}:${m.to}`;
        if (m.to && m.group?.ready && !readyRef.current.has(gk)) {
          readyRef.current.add(gk);
          items.push({ key: `${at}-ready-${m.to}`, at, kind: "ready", name: "", place: "", to: m.to, value: m.group.value_rs, threshold: m.group.threshold_rs });
        }
      }
      setFeed((f) => [...items.reverse(), ...f].slice(0, 40));
      setPulse((p) => ({ ...p, ...Object.fromEntries(moves.map((m) => [m.house, glowUntil])) }));
      setD((prev: any) => {
        if (!prev) return prev;
        const byId = new Map<string, any>(prev.houses.map((h: any) => [h.id, h]));
        for (const m of moves) {
          const h = byId.get(m.house);
          if (h) byId.set(m.house, { ...h, group: m.to });
          else if (m.to && m.lat != null) byId.set(m.house, { id: m.house, name: m.name, place: m.place, lat: m.lat, lng: m.lng, kind: "self",
            hub_id: hubId, group: m.to, on_truck: null, demo: false });
        }
        return { ...prev, houses: [...byId.values()] };
      });
      soon();
    } else if (e.topic === "truck") {
      const at = new Date(typeof e.ts === "number" ? e.ts * 1000 : Date.now()).toISOString();
      setD((prev: any) => prev ? { ...prev, trucks: prev.trucks.map((tr: any) => tr.id === e.data?.truck
        ? { ...tr, position: { lat: e.data.lat, lng: e.data.lng, source: e.data.source, at } } : tr) } : prev);
    } else if (e.topic === "runs" || e.topic === "orders") soon();
  });

  // pulses fade after a few seconds
  useEffect(() => {
    if (!Object.keys(pulse).length) return;
    const id = window.setInterval(() => {
      const now = Date.now();
      setPulse((p) => {
        const next = Object.fromEntries(Object.entries(p).filter(([, until]) => until > now));
        return Object.keys(next).length === Object.keys(p).length ? p : next;
      });
    }, 1000);
    return () => window.clearInterval(id);
  }, [pulse]);

  const hubsById = useMemo(() => new Map<string, any>((d?.hubs ?? []).map((h: any) => [h.id, h])), [d?.hubs]);
  const markers = useMemo(() => {
    if (!d) return [] as MapMarker[];
    const now = Date.now();
    const m: MapMarker[] = d.houses.map((h: any) => ({
      id: h.id, lat: h.lat, lng: h.lng, kind: "house" as const, pulse: (pulse[h.id] ?? 0) > now,
      color: h.on_truck ? ON_TRUCK : groupColor(h.group),
      title: `${h.name}${h.place ? ` · ${h.place}` : ""}${h.group ? ` · ${h.group}` : ""}`,
    }));
    for (const h of d.hubs) if (!hub || h.id === hub) m.push({ id: `hub-${h.id}`, lat: h.lat, lng: h.lng, kind: "hub", color: "#ffcb05", title: h.name });
    for (const tr of d.trucks) {        // trucks at the hub are listed beside the map; the map shows the ones out
      if (!tr.run || !tr.position || (hub && tr.hub_id !== hub)) continue;
      m.push({ id: `truck-${tr.id}`, lat: tr.position.lat, lng: tr.position.lng, kind: "truck",
        title: `${tr.name}${tr.run ? ` · ${t("run", { n: tr.run.number })}` : ""}` });
    }
    return m;
  }, [d, pulse, hub, t]);
  const circles: MapCircle[] = useMemo(() => (d?.groups ?? []).map((g: any) => ({
    id: `${g.hub_id}:${g.id}`, lat: g.lat, lng: g.lng, radius: Math.max(g.radius_m, 120), color: g.ready ? "#11795a" : "#b45309",
    title: `${g.id} · ${inr(g.value_rs)} / ${inr(g.threshold_rs)}`,
  })), [d?.groups]);
  const lines: MapLine[] = useMemo(() => (d?.routes ?? []).filter((r: any) => !hub || r.hub_id === hub)
    .map((r: any) => ({ id: r.run, path: r.road?.length ? r.road : r.path, color: "#0b5cad", dashed: !r.road?.length })), [d?.routes, hub]);

  if (err && !d) return <Notice tone="warn">{err}</Notice>;
  if (!d) return <Spinner />;
  const groups = [...d.groups].sort((a: any, b: any) => Number(b.ready) - Number(a.ready) || b.pct - a.pct);
  const waiting = d.houses.filter((h: any) => h.group).length;
  const ready = d.groups.filter((g: any) => g.ready).length;
  const trucks = d.trucks.filter((tr: any) => !hub || tr.hub_id === hub);
  const onRoad = trucks.filter((tr: any) => tr.run?.state === "on_route").length;
  return (
    <div className="space-y-4">
      <PageTitle action={
        <select aria-label={t("hubName")} className="h-11 rounded-md border border-input bg-white px-3 font-semibold" value={hub}
                onChange={(e) => setSp(e.target.value ? { hub: e.target.value } : {})}>
          <option value="">{t("allHubs")}</option>
          {d.hubs.map((h: any) => <option key={h.id} value={h.id}>{h.name}</option>)}
        </select>
      }>{t("map")}</PageTitle>
      <div className="grid grid-cols-3 gap-3">
        <Stat label={t("housesWaiting")} value={waiting} />
        <Stat label={t("groupsReady")} value={<span>{ready} <span className="text-muted-foreground">/ {d.groups.length - ready}</span></span>} />
        <Stat label={t("trucksOnRoad")} value={onRoad} />
      </div>
      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_380px]">
        <div className="space-y-2">
          <MapView markers={markers} circles={circles} lines={lines} height="68vh" focus={focus}
                   fitKey={`${hub}|${d.houses.length ? "h" : "0"}|${d.hubs.length}`} />
          <div className="flex flex-wrap gap-x-4 gap-y-1 text-small text-muted-foreground">
            <span className="flex items-center gap-1.5"><span className="flex">{PALETTE.slice(0, 4).map((c) => <span key={c} className="-mr-1 h-3 w-3 rounded-full border border-white" style={{ background: c }} />)}</span>{t("legendGroup")}</span>
            <span className="flex items-center gap-1.5"><span className="h-3 w-3 rounded-full" style={{ background: NONE }} />{t("legendNone")}</span>
            <span className="flex items-center gap-1.5"><span className="h-3 w-3 rounded-full" style={{ background: ON_TRUCK }} />{t("legendTruck")}</span>
            <span>{t("legendCircle")}</span>
          </div>
        </div>
        <aside className="space-y-4">
          <Panel title={t("feed")}>
            {feed.length ? (
              <ol className="max-h-72 space-y-1.5 overflow-y-auto" aria-live="polite">
                {feed.map((f) => (
                  <li key={f.key} className={cn("fade-in rounded-md px-2 py-1.5", f.kind === "ready" ? "bg-success-soft font-semibold text-success" : "bg-surface")}>
                    {f.kind === "ready" ? t("nowReady", { g: f.to ?? "" }) : (
                      <>
                        <span className="mr-1 inline-block h-2.5 w-2.5 rounded-full align-middle" style={{ background: groupColor(f.to ?? f.from) }} />
                        <b>{f.name || t("newHouse")}</b>{f.place ? <span className="text-muted-foreground"> · {f.place}</span> : null}{" "}
                        {f.kind === "joined" ? t("joined", { g: f.to ?? "" }) : f.kind === "moved" ? t("moved", { f: f.from ?? "", g: f.to ?? "" }) : t("left", { f: f.from ?? "" })}
                        {f.value != null && f.kind !== "left" ? <span className="text-small text-muted-foreground num"> · {t("groupVal", { v: inr(f.value), t: inr(f.threshold) })}</span> : null}
                      </>
                    )}
                    <span className="ml-1 text-small text-muted-foreground">{timeOnly(new Date(f.at).toISOString())}</span>
                  </li>
                ))}
              </ol>
            ) : <p className="text-small text-muted-foreground">{t("feedHint")}</p>}
          </Panel>
          <Panel title={`${t("groups")} · ${d.groups.length}`}>
            {groups.length ? (
              <div className="max-h-80 space-y-1 overflow-y-auto">
                {groups.map((g: any) => (
                  <button key={`${g.hub_id}:${g.id}`} onClick={() => setFocus({ lat: g.lat, lng: g.lng })}
                          className="w-full rounded-md px-2 py-1.5 text-left hover:bg-surface">
                    <div className="flex items-center gap-2">
                      <span className="h-3 w-3 shrink-0 rounded-full" style={{ background: groupColor(g.id) }} />
                      <span className="font-bold">{g.id}</span>
                      {!hub ? <span className="truncate text-small text-muted-foreground">{hubsById.get(g.hub_id)?.name}</span> : null}
                      <span className="flex-1" />
                      <span className={cn("text-small font-semibold", g.ready ? "text-success" : "text-warning")}>{g.ready ? t("ready") : t("filling")}</span>
                    </div>
                    <div className="mt-0.5 flex justify-between text-small text-muted-foreground num">
                      <span>{t("housesN", { n: g.houses })} · {kg(g.kg)}</span><span>{t("groupVal", { v: inr(g.value_rs), t: inr(g.threshold_rs) })}</span>
                    </div>
                    <Progress value={g.pct} className="mt-1 h-1.5" indicatorClassName={g.ready ? "bg-success" : "bg-warning"} />
                  </button>
                ))}
              </div>
            ) : <p className="text-small text-muted-foreground">{t("feedHint")}</p>}
          </Panel>
          <Panel title={`${t("trucks")} · ${trucks.length}`}>
            <div className="space-y-1">
              {trucks.map((tr: any) => (
                <button key={tr.id} onClick={() => tr.position && setFocus({ lat: tr.position.lat, lng: tr.position.lng })}
                        className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left hover:bg-surface">
                  <Truck className={cn("h-5 w-5 shrink-0", tr.run ? "text-primary" : "text-muted-foreground")} />
                  <span className="min-w-0 flex-1">
                    <span className="font-semibold">{tr.name}</span>{!hub ? <span className="text-small text-muted-foreground"> · {hubsById.get(tr.hub_id)?.name}</span> : null}
                    <span className="block text-small text-muted-foreground">
                      {tr.run ? `${t("run", { n: tr.run.number })} · ` : ""}
                      {tr.position?.source === "gps" ? t("posGps") : tr.position?.source === "estimated" ? t("posEst") : t("posHub")}
                      {tr.position?.at ? ` · ${timeOnly(tr.position.at)}` : ""}
                    </span>
                  </span>
                  <span className={cn("rounded px-1.5 py-0.5 text-small font-semibold", tr.status === "busy" ? "bg-primary-soft text-primary" : "bg-surface")}>
                    {tr.status === "busy" ? t("busy") : t("idle")}
                  </span>
                </button>
              ))}
            </div>
          </Panel>
          {config?.demo_tools ? <DemoAdd hub={hub} onDone={load} /> : null}
        </aside>
      </div>
    </div>
  );
}

function DemoAdd({ hub, onDone }: { hub: string; onDone: () => void }) {
  const t = useT(A);
  const { lang } = useLang();
  const [count, setCount] = useState("40");
  const [busy, setBusy] = useState(false);
  const add = async () => {
    setBusy(true);
    try {
      const r = await post("/api/admin/demo/households", { hub_id: hub, count: Math.min(300, Math.max(1, Number(count) || 40)), spread_km: 5, stagger: true });
      toast.success(t("demoAdded", { n: r.created }));
      onDone();
    } catch (e) {
      toast.error(explain(e, lang));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Panel title={t("demoAdd")}>
      {hub ? (
        <div className="flex items-end gap-2">
          <label className="flex-1 text-small font-semibold">{t("count")}
            <Input inputMode="numeric" value={count} onChange={(e) => setCount(e.target.value.replace(/\D/g, "").slice(0, 3))} className="mt-1" />
          </label>
          <Button disabled={busy} onClick={add}><Plus className="h-4 w-4" />{t("generate")}</Button>
        </div>
      ) : <p className="text-small text-muted-foreground">{t("chooseHubFirst")}</p>}
    </Panel>
  );
}
