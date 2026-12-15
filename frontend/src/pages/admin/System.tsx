/** Messages sent, what the agents did, and the settings: rules, connections, price rules and demo tools. */
import { Bot, Play, Trash2 } from "lucide-react";
import { Link } from "react-router-dom";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Field, Notice, Spinner } from "@/components/common";
import { EmptyState } from "@/components/kit";
import { PageTitle, Panel } from "@/components/Shell";
import { Button } from "@/components/ui/button";
import { Input, Switch, Table, TBody, TD, TH, THead, TR } from "@/components/ui/misc";
import { get, post, put } from "@/lib/api";
import { explain, useAuth } from "@/lib/auth";
import { inr, kg, when } from "@/lib/format";
import { C, LANG_NAMES, useLang, useT, type Lang } from "@/lib/i18n";
import { useLive, usePoll } from "@/lib/live";
import { cn } from "@/lib/utils";
import { A, type AK } from "./words";

/* ------------------------------------------------------------------------------------------------ messages */
export function Messages() {
  const t = useT(A);
  const [channel, setChannel] = useState("");
  const [d, setD] = useState<any>(null);
  const load = useCallback(() => get(`/api/admin/messages${channel ? `?channel=${channel}` : ""}`).then(setD).catch(() => {}), [channel]);
  usePoll(load, 20000, [load]);
  return (
    <div className="space-y-4">
      <PageTitle sub={d ? (d.provider === "console" ? t("consoleProvider") : t("provider", { x: d.provider })) : undefined}>{t("messages")}</PageTitle>
      <div className="flex gap-2">
        {(["", "sms", "missed_call"] as const).map((c) => (
          <button key={c || "all"} onClick={() => setChannel(c)} className={cn("rounded-full border px-3 py-1.5 font-semibold",
            channel === c ? "border-ink bg-ink text-white" : "bg-white")}>{t(c === "sms" ? "ch_sms" : c === "missed_call" ? "callsFilter" : "allChannels")}</button>
        ))}
      </div>
      {!d ? <Spinner /> : !d.messages.length ? <EmptyState title={t("noMessages")} /> : (
        <div className="overflow-x-auto rounded-md border bg-white">
          <Table>
            <THead><TR><TH>{t("when")}</TH><TH>{t("to")}</TH><TH>{t("text")}</TH><TH>{t("status")}</TH></TR></THead>
            <TBody>
              {d.messages.map((m: any) => (
                <TR key={m.id}>
                  <TD className="whitespace-nowrap text-small">{when(m.at)}</TD>
                  <TD className="whitespace-nowrap num">{m.to}<span className="block text-small text-muted-foreground">{t(`ch_${m.channel}` as AK) || m.channel} · {LANG_NAMES[m.lang as Lang] ?? m.lang}</span></TD>
                  <TD className="max-w-xl text-small" title={m.template}>{m.body}</TD>
                  <TD><span className={cn("rounded px-2 py-0.5 text-small font-semibold", m.status === "sent" ? "bg-success-soft text-success"
                    : m.status === "failed" ? "bg-danger-soft text-destructive" : "bg-surface")}>{t(`ms_${m.status}` as AK) || m.status}</span>
                    {m.error ? <span className="block max-w-48 truncate text-small text-destructive">{m.error}</span> : null}</TD>
                </TR>
              ))}
            </TBody>
          </Table>
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------------------------------------ agents */
export function Agents() {
  const t = useT(A);
  const { lang } = useLang();
  const [rows, setRows] = useState<any[] | null>(null);
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => get("/api/admin/agents").then((r) => setRows(r.runs)).catch(() => {}), []);
  usePoll(load, 20000);
  useLive((e) => { if (e.topic === "agents" || e.topic === "approvals") load(); });
  const tick = async () => {
    setBusy(true);
    try {
      await post("/api/admin/agents/tick");
      load();
    } catch (e) {
      toast.error(explain(e, lang));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="max-w-5xl space-y-4">
      <PageTitle sub={t("agentsHint")} action={<Button variant="outline" disabled={busy} onClick={tick}><Play className="h-4 w-4" />{t("runAgents")}</Button>}>
        {t("agents")}
      </PageTitle>
      {!rows ? <Spinner /> : !rows.length ? <EmptyState title={t("noAgentRuns")} /> : rows.map((r) => (
        <Panel key={r.id} title={<span className="flex items-center gap-2"><Bot className="h-5 w-5 text-primary" />{t(`ag_${r.agent}` as AK) || r.name}</span>}
               action={<span className={cn("rounded px-2 py-0.5 text-small font-semibold", r.state === "done" ? "bg-success-soft text-success"
                 : r.state === "waiting" ? "bg-warning-soft text-warning" : "bg-primary-soft text-primary")}>{t(`a_${r.state}` as AK) || r.state}</span>}>
          <p className="mb-2">{r.goal}</p>
          <ol className="space-y-1.5">
            {r.steps.map((s: any, i: number) => (
              <li key={i} className="flex gap-2 text-small">
                <span className={cn("h-fit shrink-0 rounded px-1.5 py-0.5 font-bold", s.level === "A2" ? "bg-warning-soft text-warning"
                  : s.level === "A3" ? "bg-danger-soft text-destructive" : "bg-surface")}>{s.level}</span>
                <span className="min-w-0 flex-1">{s.detail}</span>
                <span className="shrink-0 text-muted-foreground">{when(s.at)}</span>
              </li>
            ))}
          </ol>
        </Panel>
      ))}
    </div>
  );
}

/* ------------------------------------------------------------------------------------------------ settings */
const RULE_KEYS = ["group_radius_m", "group_threshold_rs", "group_max_houses", "truck_min_kg", "pool_days", "speed_kmh", "minutes_per_house"] as const;

export function SettingsPage() {
  const t = useT(A);
  const tc = useT(C);
  const { lang } = useLang();
  const { config } = useAuth();
  const [d, setD] = useState<any>(null);
  const [form, setForm] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => get("/api/admin/settings").then((r) => {
    setD(r);
    setForm(Object.fromEntries(RULE_KEYS.map((k) => [k, String(r.rules[k])])));
  }).catch((e) => toast.error(explain(e, lang))), [lang]);
  useEffect(() => { load(); }, [load]);
  if (!d) return <Spinner />;
  const changed = RULE_KEYS.filter((k) => form[k] !== String(d.rules[k]));
  const save = async () => {
    setBusy(true);
    try {
      await put("/api/admin/settings", Object.fromEntries(changed.map((k) => [k, Number(form[k])])));
      toast.success(tc("saved"));
      load();
    } catch (e) {
      toast.error(explain(e, lang));
    } finally {
      setBusy(false);
    }
  };
  const ints = d.integrations;
  const tiers = Object.entries(d.published.tiers ?? {}) as [string, any][];
  return (
    <div className="max-w-5xl space-y-4">
      <PageTitle>{t("settings")}</PageTitle>
      {d.warnings?.length ? (
        <Notice tone="warn"><p className="font-semibold">{t("goLive")}</p><ul className="mt-1 list-disc pl-5">{d.warnings.map((w: string) => <li key={w}>{w}</li>)}</ul></Notice>
      ) : null}
      <Panel title={t("rules")}>
        <p className="mb-3 text-small text-muted-foreground">{t("rulesHint")}</p>
        <div className="grid gap-3 sm:grid-cols-2">
          {RULE_KEYS.map((k) => {
            const [lo, hi] = d.limits[k] ?? [0, 0];
            return (
              <Field key={k} label={t(`r_${k}` as AK)} hint={t("between", { lo: lo.toLocaleString("en-IN"), hi: hi.toLocaleString("en-IN") })}>
                <Input inputMode="decimal" className="num" value={form[k] ?? ""} onChange={(e) => setForm({ ...form, [k]: e.target.value.replace(/[^\d.]/g, "") })} />
              </Field>
            );
          })}
        </div>
        <Button className="mt-4" disabled={busy || !changed.length} onClick={save}>{t("saveRules")}</Button>
      </Panel>
      <Panel title={t("integrations")} action={<Link to="/admin/integrations" className="inline-flex min-h-10 items-center text-small font-semibold text-primary underline">{t("seeAllServices")}</Link>}>
        <ul className="divide-y">
          {(["maps", "geocoding", "speech", "llm"] as const).map((k) => (
            <li key={k} className="flex items-center justify-between gap-2 py-2">
              <span>{t(`i_${k}` as AK)}</span>
              <span className={cn("rounded px-2 py-0.5 text-small font-semibold", ints[k] ? "bg-success-soft text-success" : "bg-surface text-muted-foreground")}>
                {ints[k] ? t("on") : t(`off_${k}` as AK)}</span>
            </li>
          ))}
          <li className="flex items-center justify-between gap-2 py-2"><span>{t("i_sms")}</span>
            <span className={cn("rounded px-2 py-0.5 text-small font-semibold", ints.sms !== "console" ? "bg-success-soft text-success" : "bg-surface text-muted-foreground")}>
              {ints.sms !== "console" ? ints.sms : t("off_sms")}</span></li>
          <li className="flex items-center justify-between gap-2 py-2"><span>{t("i_db")}</span><span className="text-small font-semibold">{ints.db}</span></li>
        </ul>
      </Panel>
      <Panel title={t("published")}>
        <div className="grid gap-3 sm:grid-cols-3">
          {tiers.map(([n, tier]) => (
            <div key={n} className="rounded-md border p-3">
              <div className="font-bold">{t("tier", { n })}</div>
              <div className="text-small text-muted-foreground">{t("fromKg", { kg: kg(tier.min_kg) })}</div>
              <div className="text-small">{t("tripRs", { rs: inr(tier.trip_rs) })}</div>
            </div>
          ))}
        </div>
      </Panel>
      {config?.demo_tools ? <DemoTools /> : <Notice tone="info">{t("demoOff")}</Notice>}
    </div>
  );
}

function DemoTools() {
  const t = useT(A);
  const { lang } = useLang();
  const [hubs, setHubs] = useState<any[]>([]);
  const [f, setF] = useState({ hub_id: "", count: "60", spread: "5", stagger: true });
  const [busy, setBusy] = useState(false);
  useEffect(() => { get("/api/admin/hubs").then((r) => setHubs(r.hubs.filter((h: any) => h.active))).catch(() => {}); }, []);
  const hubId = f.hub_id || hubs[0]?.id || "";
  const add = async () => {
    setBusy(true);
    try {
      const r = await post("/api/admin/demo/households", { hub_id: hubId, count: Number(f.count) || 30, spread_km: Number(f.spread) || 5, stagger: f.stagger });
      toast.success(t("demoAdded", { n: r.created }));
    } catch (e) {
      toast.error(explain(e, lang));
    } finally {
      setBusy(false);
    }
  };
  const clear = async () => {
    setBusy(true);
    try {
      await post("/api/admin/demo/clear");
      toast.success(t("cleared"));
    } catch (e) {
      toast.error(explain(e, lang));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Panel title={t("demo")}>
      <p className="mb-3 text-small text-muted-foreground">{t("demoHint")}</p>
      {!hubs.length ? <Notice tone="info">{t("step1")}</Notice> : (
        <div className="grid gap-3 sm:grid-cols-3">
          <Field label={t("hubName")}>
            <select className="h-11 w-full rounded-md border border-input bg-surface px-3" value={hubId} onChange={(e) => setF({ ...f, hub_id: e.target.value })}>
              {hubs.map((h) => <option key={h.id} value={h.id}>{h.name}</option>)}
            </select>
          </Field>
          <Field label={t("count")}><Input inputMode="numeric" value={f.count} onChange={(e) => setF({ ...f, count: e.target.value.replace(/\D/g, "").slice(0, 3) })} /></Field>
          <Field label={t("spread")}><Input inputMode="decimal" value={f.spread} onChange={(e) => setF({ ...f, spread: e.target.value.replace(/[^\d.]/g, "").slice(0, 4) })} /></Field>
          <label className="flex items-center gap-3 sm:col-span-3">
            <Switch checked={f.stagger} onCheckedChange={(v) => setF({ ...f, stagger: v })} />
            <span>{t("stagger")}</span>
          </label>
        </div>
      )}
      <div className="mt-4 flex flex-wrap gap-2">
        <Button disabled={busy || !hubId} onClick={add}>{t("generate")}</Button>
        <Button variant="outline" disabled={busy} onClick={clear}><Trash2 className="h-4 w-4" />{t("clearDemo")}</Button>
      </div>
    </Panel>
  );
}
