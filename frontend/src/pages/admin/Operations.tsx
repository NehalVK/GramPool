/** Trucks, orders and money across every hub. */
import { ChevronRight, Search } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { Notice, Spinner } from "@/components/common";
import { EmptyState, ProductEmoji } from "@/components/kit";
import { MapView } from "@/components/MapView";
import { PageTitle, Panel, Stat } from "@/components/Shell";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { Input, ScrollBox, Table, TBody, TD, TH, THead, TR } from "@/components/ui/misc";
import { get, post } from "@/lib/api";
import { explain } from "@/lib/auth";
import { clockText, inr, kg, short, when } from "@/lib/format";
import { useLang, useT } from "@/lib/i18n";
import { useLive, usePoll } from "@/lib/live";
import { cn } from "@/lib/utils";
import { HW, useSoon } from "@/pages/hub/HubApp";
import { A, type AK } from "./words";

function RunStateTag({ state }: { state: string }) {
  const t = useT(HW);
  const tone = { confirmed: "bg-warning-soft text-warning", packing: "bg-primary-soft text-primary", loaded: "bg-primary-soft text-primary",
    on_route: "bg-board-soft text-ink", done: "bg-success-soft text-success" }[state] ?? "bg-surface";
  return <span className={cn("rounded px-2 py-0.5 text-small font-semibold", tone)}>{t(`st_${state}` as keyof typeof HW)}</span>;
}

/* ------------------------------------------------------------------------------------------------ trucks */
export function Runs() {
  const t = useT(A);
  const { lang } = useLang();
  const [rows, setRows] = useState<any[] | null>(null);
  const [err, setErr] = useState("");
  const load = useCallback(() => get("/api/admin/runs").then((r) => { setRows(r.runs); setErr(""); }).catch((e) => setErr(explain(e, lang))), [lang]);
  usePoll(load, 20000, [load]);
  const soon = useSoon(load, 1000);
  useLive((e) => { if (e.topic === "runs") soon(); });
  if (err && !rows) return <Notice tone="warn">{err}</Notice>;
  return (
    <div className="space-y-4">
      <PageTitle>{t("runs")}</PageTitle>
      {!rows ? <Spinner /> : !rows.length ? <EmptyState title={t("noRuns")} /> : (
        <div className="overflow-x-auto rounded-md border bg-white">
          <Table>
            <THead><TR><TH>{t("run", { n: "" }).trim()}</TH><TH>{t("hubName")}</TH><TH>{t("state")}</TH><TH className="text-right">{t("bags")}</TH>
              <TH className="text-right">{t("weight")}</TH><TH className="text-right">{t("value")}</TH><TH>{t("created")}</TH><TH /></TR></THead>
            <TBody>
              {rows.map((r) => {
                const s = r.bag_states ?? {};
                return (
                  <TR key={r.id}>
                    <TD className="font-bold num">{r.number}<span className="block text-small font-normal text-muted-foreground">{r.truck?.name}</span></TD>
                    <TD>{r.hub}</TD>
                    <TD><RunStateTag state={r.state} />
                      {r.state === "on_route" || r.state === "done" ? <span className="block text-small text-muted-foreground num">
                        {(s.delivered ?? 0) + (s.returned ?? 0)} / {r.bags}</span> : null}</TD>
                    <TD className="text-right num">{r.bags}</TD>
                    <TD className="text-right num">{kg(r.kg)}</TD>
                    <TD className="text-right num">{inr(r.value_rs)}</TD>
                    <TD className="text-small">{when(r.created_at)}</TD>
                    <TD><Link className="inline-flex min-h-10 items-center gap-1 font-semibold text-primary" to={`/admin/hubs/${r.hub_id}/desk/runs/${r.id}`}>
                      {t("details")}<ChevronRight className="h-4 w-4" /></Link></TD>
                  </TR>
                );
              })}
            </TBody>
          </Table>
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------------------------------------ orders */
const ORDER_STATES = ["paid", "frozen", "packed", "out", "delivered", "problem", "refunded"] as const;

function OrderTag({ state }: { state: string }) {
  const t = useT(A);
  const tone = { paid: "bg-primary-soft text-primary", frozen: "bg-board-soft text-ink", packed: "bg-board-soft text-ink", out: "bg-board-soft text-ink",
    delivered: "bg-success-soft text-success", problem: "bg-danger-soft text-destructive", refunded: "bg-surface text-muted-foreground" }[state] ?? "bg-surface";
  return <span className={cn("whitespace-nowrap rounded px-2 py-0.5 text-small font-semibold", tone)}>{t(`o_${state}` as AK)}</span>;
}

export function Orders() {
  const t = useT(A);
  const { lang } = useLang();
  const [state, setState] = useState("");
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [rows, setRows] = useState<any[] | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  useEffect(() => {
    const id = window.setTimeout(() => setQuery(q.trim()), 350);
    return () => window.clearTimeout(id);
  }, [q]);
  const load = useCallback(() => {
    const p = new URLSearchParams();
    if (state) p.set("state", state);
    if (query) p.set("q", query);
    get(`/api/admin/orders${p.size ? `?${p}` : ""}`).then((r) => setRows(r.orders)).catch((e) => toast.error(explain(e, lang)));
  }, [state, query, lang]);
  usePoll(load, 30000, [load]);
  return (
    <div className="space-y-4">
      <PageTitle>{t("orders")}</PageTitle>
      <div className="flex flex-wrap gap-2">
        <select aria-label={t("state")} className="h-11 rounded-md border border-input bg-white px-3" value={state} onChange={(e) => setState(e.target.value)}>
          <option value="">{t("anyState")}</option>
          {ORDER_STATES.map((s) => <option key={s} value={s}>{t(`o_${s}` as AK)}</option>)}
        </select>
        <div className="relative min-w-64 flex-1">
          <Search className="pointer-events-none absolute left-3 top-3 h-5 w-5 text-muted-foreground" />
          <Input aria-label={t("search")} placeholder={t("search")} className="bg-white pl-10" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
      </div>
      {!rows ? <Spinner /> : !rows.length ? <EmptyState title={t("noOrders")} /> : (
        <div className="overflow-x-auto rounded-md border bg-white">
          <Table>
            <THead><TR><TH>{t("household")}</TH><TH>{t("state")}</TH><TH className="text-right">{t("ceiling")}</TH><TH className="text-right">{t("final")}</TH>
              <TH className="text-right">{t("stillHeld")}</TH><TH>{t("tracking")}</TH><TH>{t("paidAt")}</TH></TR></THead>
            <TBody>
              {rows.map((o) => (
                <TR key={o.id} className="cursor-pointer hover:bg-surface" onClick={() => setOpen(o.id)}>
                  <TD>
                    <div className="font-semibold">{o.household}{o.demo ? <span className="ml-1 rounded bg-surface px-1 text-small font-normal">{t("sample")}</span> : null}</div>
                    <div className="text-small text-muted-foreground">{o.place}{o.kind === "helped" ? ` · ${t("helped")}` : ""}</div>
                  </TD>
                  <TD><OrderTag state={o.state} /></TD>
                  <TD className="text-right num">{inr(o.ceiling_rs, { paise: true })}</TD>
                  <TD className="text-right num">{o.final_rs != null ? inr(o.final_rs, { paise: true }) : "—"}</TD>
                  <TD className="text-right num">{inr(o.still_held_rs, { paise: true })}</TD>
                  <TD className="num">{o.run ?? "—"}</TD>
                  <TD className="text-small">{when(o.paid_at)}</TD>
                </TR>
              ))}
            </TBody>
          </Table>
        </div>
      )}
      <OrderDialog id={open} onClose={() => setOpen(null)} />
    </div>
  );
}

function OrderDialog({ id, onClose }: { id: string | null; onClose: () => void }) {
  const t = useT(A);
  const { lang } = useLang();
  const [o, setO] = useState<any>(null);
  useEffect(() => {
    setO(null);
    if (id) get(`/api/admin/orders/${id}`).then(setO).catch((e) => toast.error(explain(e, lang)));
  }, [id, lang]);
  const tr = o?.tracking;
  return (
    <Dialog open={!!id} onOpenChange={(v) => !v && onClose()}>
      <DialogContent className="max-h-[90vh] max-w-3xl overflow-y-auto">
        <DialogTitle>{o ? `${o.household?.name ?? ""} · ${o.anon_id ?? short(o.id, 8)}` : t("order")}</DialogTitle>
        {!o ? <Spinner /> : (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <OrderTag state={o.state} />
              <span className="text-small text-muted-foreground">{o.household?.place_name}{o.household?.landmark ? ` · ${o.household.landmark}` : ""}</span>
              {o.household?.kind === "helped" ? <span className="text-small">{t("helped")}</span> : null}
            </div>
            <Table>
              <THead><TR><TH>{t("item")}</TH><TH className="text-right">{t("qty")}</TH><TH className="text-right">{t("ceiling")}</TH>
                <TH className="text-right">{t("final")}</TH><TH className="text-right">{t("filled")}</TH></TR></THead>
              <TBody>
                {o.lines.map((l: any) => (
                  <TR key={l.sku_id}>
                    <TD><ProductEmoji type={l.type_id} />{l.name} <span className="text-small text-muted-foreground">{l.pack}</span></TD>
                    <TD className="text-right num">{l.qty}</TD>
                    <TD className="text-right num">{inr(l.ceiling_rs, { paise: true })}</TD>
                    <TD className="text-right num">{l.final_rs != null ? inr(l.final_rs, { paise: true }) : "—"}</TD>
                    <TD className={cn("text-right num", l.refunded_qty ? "text-destructive" : "")}>{o.run ? l.filled : "—"}</TD>
                  </TR>
                ))}
              </TBody>
            </Table>
            {o.money ? (
              <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
                <Stat label={t("held")} value={inr(o.money.held_rs, { paise: true })} />
                <Stat label={t("released")} value={inr(o.money.released_rs, { paise: true })} />
                <Stat label={t("refunded")} value={inr(o.money.refunded_rs, { paise: true })} />
                <Stat label={t("stillHeld")} value={inr(o.money.still_held_rs, { paise: true })} />
              </div>
            ) : null}
            {o.moves?.length ? (
              <div>
                <h3 className="mb-1 font-bold">{t("moves")}</h3>
                <Table>
                  <TBody>
                    {o.moves.map((m: any, i: number) => (
                      <TR key={i}><TD className="text-small">{when(m.at)}</TD><TD>{t(`mv_${m.kind}` as AK)}</TD>
                        <TD className="text-right num">{inr(m.rs, { paise: true })}</TD><TD className="text-small text-muted-foreground">{m.reason}</TD></TR>
                    ))}
                  </TBody>
                </Table>
              </div>
            ) : null}
            {tr ? (
              <div className="space-y-2">
                <h3 className="font-bold">{t("tracking")}: {t("run", { n: tr.run })} · {tr.truck}</h3>
                {tr.eta_clock ? <p>{t("eta", { t: tr.eta ? clockText(tr.eta, lang) : tr.eta_clock })}</p> : null}
                <MapView height={240} fitKey={o.id} markers={[
                  { id: "hub", lat: tr.hub.lat, lng: tr.hub.lng, kind: "hub", color: "#ffcb05", title: tr.hub.name },
                  { id: "home", lat: tr.home.lat, lng: tr.home.lng, kind: "home", color: "#c0392b", title: o.household?.name },
                  ...(tr.position ? [{ id: "truck", lat: tr.position.lat, lng: tr.position.lng, kind: "truck" as const, title: tr.truck }] : []),
                ]} />
              </div>
            ) : null}
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

/* ------------------------------------------------------------------------------------------------ money */
export function Money() {
  const t = useT(A);
  const { lang } = useLang();
  const [esc, setEsc] = useState<any>(null);
  const [pay, setPay] = useState<any[] | null>(null);
  const [led, setLed] = useState<any>(null);
  const load = useCallback(() => {
    get("/api/admin/escrow").then(setEsc).catch((e) => toast.error(explain(e, lang)));
    get("/api/admin/payouts").then((r) => setPay(r.payouts)).catch(() => {});
    get("/api/admin/ledger").then(setLed).catch(() => {});
  }, [lang]);
  usePoll(load, 30000, [load]);
  const markPaid = async (id: string) => {
    try {
      await post(`/api/admin/payouts/${id}/paid`);
      load();
    } catch (e) {
      toast.error(explain(e, lang));
    }
  };
  if (!esc) return <Spinner />;
  const a = esc.audit;
  return (
    <div className="space-y-4">
      <PageTitle>{t("money")}</PageTitle>
      <Panel title={t("moneyBook")} action={<span className={cn("rounded px-2 py-0.5 text-small font-semibold", a.ok ? "bg-success-soft text-success" : "bg-danger-soft text-destructive")}>
        {a.ok ? t("balanced") : t("unbalanced")}</span>}>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Stat label={t("held")} value={inr(a.held_rs)} />
          <Stat label={t("released")} value={inr(a.released_rs)} />
          <Stat label={t("refunded")} value={inr(a.refunded_rs)} />
          <Stat label={t("stillHeld")} value={inr(a.still_held_rs)} />
        </div>
        {a.problems?.length ? <Notice tone="error" className="mt-3"><ul className="list-disc pl-5">{a.problems.map((p: string) => <li key={p}>{p}</li>)}</ul></Notice> : null}
      </Panel>
      <Panel title={t("payouts")}>
        {!pay ? <Spinner /> : !pay.length ? <p className="text-muted-foreground">{t("noPayouts")}</p> : (
          <div className="overflow-x-auto">
            <Table>
              <THead><TR><TH>{t("seller")}</TH><TH className="text-right">{t("net")}</TH><TH>{t("status")}</TH><TH>{t("when")}</TH><TH /></TR></THead>
              <TBody>
                {pay.map((p) => (
                  <TR key={p.id}>
                    <TD>{p.seller}</TD>
                    <TD className="text-right font-bold num">{inr(p.net_rs, { paise: true })}</TD>
                    <TD><span className={cn("rounded px-2 py-0.5 text-small font-semibold", p.state === "paid" ? "bg-success-soft text-success" : "bg-warning-soft text-warning")}>
                      {p.state === "paid" ? t("paid") : t("due")}</span></TD>
                    <TD className="text-small">{when(p.due_at)}</TD>
                    <TD>{p.state === "due" ? <Button size="sm" variant="outline" onClick={() => markPaid(p.id)}>{t("markPaid")}</Button> : null}</TD>
                  </TR>
                ))}
              </TBody>
            </Table>
          </div>
        )}
      </Panel>
      <Panel title={t("recentMoves")}>
        {esc.moves.length ? (
          <ScrollBox className="max-h-96 overflow-y-auto" label={t("recentMoves")}>
            <Table>
              <THead><TR><TH>{t("when")}</TH><TH>{t("order")}</TH><TH /><TH className="text-right">{t("amount")}</TH><TH>{t("reason")}</TH></TR></THead>
              <TBody>
                {esc.moves.map((m: any, i: number) => (
                  <TR key={i}>
                    <TD className="text-small">{when(m.at)}</TD><TD className="font-mono text-small">{short(m.order, 10)}</TD>
                    <TD>{t(`mv_${m.kind}` as AK)}</TD><TD className="text-right num">{inr(m.rs, { paise: true })}</TD>
                    <TD className="text-small text-muted-foreground">{reasonText(t, m.reason)}</TD>
                  </TR>
                ))}
              </TBody>
            </Table>
          </ScrollBox>
        ) : <p className="text-muted-foreground">—</p>}
      </Panel>
      {led ? (
        <Panel title={t("ledger")} action={<span className={cn("rounded px-2 py-0.5 text-small font-semibold", led.verify.ok ? "bg-success-soft text-success" : "bg-danger-soft text-destructive")}>
          {led.verify.ok ? t("ledgerOk", { n: led.verify.length }) : t("ledgerBad", { n: led.verify.first_bad ?? "?" })}</span>}>
          <p className="mb-2 break-all font-mono text-small text-muted-foreground">#{led.head.seq} · {led.head.hash}</p>
          <ScrollBox className="max-h-80 overflow-y-auto" label={t("ledger")}>
            <Table>
              <TBody>
                {led.events.map((e: any) => (
                  <TR key={e.seq}><TD className="align-top num">{e.seq}</TD>
                    <TD className="align-top"><div className="font-semibold">{t(`ev_${e.type}` as AK) || e.type}</div>
                      <div className="text-small text-muted-foreground num">{ledgerFacts(t, e.payload)}</div></TD>
                    <TD className="align-top font-mono text-small" title={e.hash}>{short(e.hash, 8)}</TD></TR>
                ))}
              </TBody>
            </Table>
          </ScrollBox>
        </Panel>
      ) : null}
    </div>
  );
}

/** A money reason the site wrote, in the chosen language when it is one of the fixed ones. */
function reasonText(t: (k: AK) => string, reason?: string | null): string {
  if (!reason) return "";
  return t(`rs_${reason}` as AK) || reason;
}

/** The facts of one record in the money book, readable: batch, bag, amounts in rupees, weights in kg, seal and reason
 *  (internal ids stay out; the hash beside it proves the record). */
const LEDGER_SKIP = new Set(["order", "hub", "run", "approval", "case", "replacement", "how", "kind"]);
function ledgerFacts(t: (k: AK) => string, payload: unknown): string {
  if (!payload || typeof payload !== "object") return "";
  const out: string[] = [];
  for (const [k, v] of Object.entries(payload as Record<string, unknown>)) {
    if (v === null || v === undefined || v === "" || LEDGER_SKIP.has(k)) continue;
    if (typeof v === "number" && k.endsWith("paise")) out.push(inr(v / 100, { paise: true }));
    else if (typeof v === "number" && k === "kg") out.push(kg(v));
    else if (typeof v === "number" && k === "grams") out.push(kg(v / 1000));
    else if (k === "reason" && typeof v === "string") out.push(reasonText(t, v));
    else if (typeof v === "string" || typeof v === "number") out.push(String(v));
  }
  return out.join(" · ");
}
