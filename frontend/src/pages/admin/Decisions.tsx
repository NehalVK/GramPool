/** What waits for an admin's decision: agent proposals, household problems, sellers and new packs. */
import { CheckCircle2, XCircle } from "lucide-react";
import { useCallback, useState } from "react";
import { toast } from "sonner";
import { Field, Spinner } from "@/components/common";
import { EmptyState, ProductEmoji } from "@/components/kit";
import { PageTitle, Panel } from "@/components/Shell";
import { Button } from "@/components/ui/button";
import { Input, Table, TBody, TD, TH, THead, TR } from "@/components/ui/misc";
import { get, post } from "@/lib/api";
import { explain } from "@/lib/auth";
import { inr, kg, plainCase, when } from "@/lib/format";
import { useLang, useT } from "@/lib/i18n";
import { useLive, usePoll } from "@/lib/live";
import { cn } from "@/lib/utils";
import { A, type AK } from "./words";

function useDecide(onDone: () => void) {
  const { lang } = useLang();
  const [busy, setBusy] = useState("");
  const run = async (key: string, path: string, body: any) => {
    setBusy(key);
    try {
      await post(path, body);
      onDone();
    } catch (e) {
      toast.error(explain(e, lang));
    } finally {
      setBusy("");
    }
  };
  return { busy, run };
}

/* ------------------------------------------------------------------------------------------------ approvals and cases */
export function Approvals({ onChange }: { onChange: () => void }) {
  const t = useT(A);
  const [rows, setRows] = useState<any[] | null>(null);
  const [cases, setCases] = useState<any[] | null>(null);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const load = useCallback(() => {
    get("/api/admin/approvals").then((r) => setRows(r.approvals)).catch(() => {});
    get("/api/admin/cases").then((r) => setCases(r.cases)).catch(() => {});
  }, []);
  usePoll(load, 20000);
  useLive((e) => { if (e.topic === "approvals" || e.topic === "cases" || e.topic === "agents") load(); });
  const { busy, run } = useDecide(() => { load(); onChange(); });
  if (!rows) return <Spinner />;
  const pending = rows.filter((a) => a.state === "pending");
  const decided = rows.filter((a) => a.state !== "pending");
  return (
    <div className="max-w-5xl space-y-4">
      <PageTitle sub={t("agentsHint")}>{t("approvals")}</PageTitle>
      <h2 className="text-h3 font-bold">{t("pending")}</h2>
      {!pending.length ? <EmptyState title={t("noApprovals")} /> : pending.map((a) => (
        <Panel key={a.id} title={a.kind === "refund" || a.kind === "cancel_po" ? t(`k_${a.kind}` as AK) : a.kind}
               action={a.amount_rs ? <span className="text-h3 font-bold num">{inr(a.amount_rs, { paise: true })}</span> : null}>
          <p>{a.summary}</p>
          <p className="mt-1 text-small text-muted-foreground">{t("proposedBy", { x: a.proposed_by })} · {when(a.created_at)}</p>
          <div className="mt-3 flex flex-wrap items-end gap-2">
            <div className="min-w-64 flex-1">
              <Field label={t("note")}><Input value={notes[a.id] ?? ""} maxLength={200} onChange={(e) => setNotes({ ...notes, [a.id]: e.target.value })} /></Field>
            </div>
            <Button disabled={!!busy} onClick={() => run(a.id, `/api/admin/approvals/${a.id}`, { approve: true, note: notes[a.id] ?? "" })}>
              <CheckCircle2 className="h-4 w-4" />{t("approve")}</Button>
            <Button variant="outline" disabled={!!busy} onClick={() => run(a.id, `/api/admin/approvals/${a.id}`, { approve: false, note: notes[a.id] ?? "" })}>
              <XCircle className="h-4 w-4" />{t("reject")}</Button>
          </div>
        </Panel>
      ))}
      <Panel title={t("cases")}>
        {!cases ? <Spinner /> : !cases.length ? <p className="text-muted-foreground">{t("noCases")}</p> : (
          <div className="overflow-x-auto">
            <Table>
              <THead><TR><TH>{t("household")}</TH><TH>{t("reason")}</TH><TH>{t("status")}</TH><TH>{t("fault")}</TH>
                <TH className="text-right">{t("amount")}</TH><TH>{t("when")}</TH></TR></THead>
              <TBody>
                {cases.map((c) => (
                  <TR key={c.id}>
                    <TD className="font-semibold">{c.household}</TD>
                    <TD><span className="font-semibold">{t(`ck_${c.kind}` as AK) || c.kind}</span>
                      {c.text ? <span className="block max-w-xs truncate text-small text-muted-foreground" title={c.text}>{c.text}</span> : null}
                      {c.text_en ? <span className="block max-w-xs text-small" title={c.text_en.by}>{t("inEnglish")}: {c.text_en.text}</span> : null}</TD>
                    <TD><span className={cn("rounded px-2 py-0.5 text-small font-semibold", ["refunded", "replaced", "closed"].includes(c.state)
                      ? "bg-success-soft text-success" : c.state === "approval" ? "bg-warning-soft text-warning" : "bg-primary-soft text-primary")}>
                      {t(`c_${c.state}` as AK) || c.state}</span></TD>
                    <TD className="text-small">{c.fault ? t(`f_${c.fault}` as AK) || c.fault : "—"}</TD>
                    <TD className="text-right num">{inr(c.amount_rs, { paise: true })}</TD>
                    <TD className="text-small">{when(c.created_at)}</TD>
                  </TR>
                ))}
              </TBody>
            </Table>
          </div>
        )}
      </Panel>
      {decided.length ? (
        <Panel title={t("decided")}>
          <div className="divide-y">
            {decided.map((a) => (
              <div key={a.id} className="flex flex-wrap items-baseline gap-2 py-2">
                <span className={cn("rounded px-2 py-0.5 text-small font-semibold", a.state === "approved" ? "bg-success-soft text-success" : "bg-surface")}>
                  {a.state === "approved" ? t("wasApproved") : t("wasRejected")}</span>
                <span className="min-w-0 flex-1">{a.summary}{a.note ? <span className="text-muted-foreground"> · {a.note}</span> : null}</span>
                <span className="text-small text-muted-foreground">{when(a.decided_at)}</span>
              </div>
            ))}
          </div>
        </Panel>
      ) : null}
    </div>
  );
}

/* ------------------------------------------------------------------------------------------------ reviews */
export function Reviews({ onChange }: { onChange: () => void }) {
  const t = useT(A);
  const [d, setD] = useState<any>(null);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [local, setLocal] = useState<Record<string, string>>({});
  const load = useCallback(() => get("/api/admin/review").then(setD).catch(() => {}), []);
  usePoll(load, 30000);
  useLive((e) => { if (e.topic === "approvals" || e.topic === "seller") load(); });
  const { busy, run } = useDecide(() => { load(); onChange(); });
  if (!d) return <Spinner />;
  const waiting = d.sellers.filter((s: any) => s.state === "submitted");
  const others = d.sellers.filter((s: any) => s.state !== "submitted");
  return (
    <div className="max-w-5xl space-y-4">
      <PageTitle>{t("reviews")}</PageTitle>
      <h2 className="text-h3 font-bold">{t("sellersToReview")}</h2>
      {!waiting.length ? <EmptyState title={t("noApprovals")} /> : waiting.map((s: any) => {
        const p = s.profile ?? {};
        const missing = s.checklist.filter((c: any) => !c.done);
        return (
          <Panel key={s.id} title={s.name} action={<span className="rounded bg-primary-soft px-2 py-0.5 text-small font-semibold text-primary">{t("s_submitted")}</span>}>
            <dl className="grid gap-x-6 gap-y-1 text-body sm:grid-cols-2">
              <Row k={t("phone")} v={s.phone} />
              <Row k={t("legalName")} v={p.legal_name} />
              <Row k={t("contact")} v={p.contact} />
              <Row k={t("address")} v={p.address} />
              <Row k={t("gstin")} v={p.gstin || p.gst_note} />
              <Row k={t("fssai")} v={p.fssai} />
              <Row k={t("pan")} v={p.pan_last4 ? `••••${p.pan_last4}` : ""} />
              <Row k={t("bank")} v={p.bank_last4 ? `••••${p.bank_last4} · ${p.ifsc ?? ""}${p.bank_check ? ` · ${p.bank_check}` : ""}` : ""} />
              <Row k={t("branch")} v={p.ifsc_bank?.bank ? `${p.ifsc_bank.bank} · ${plainCase(p.ifsc_bank.branch)}, ${plainCase(p.ifsc_bank.city || p.ifsc_bank.district)} (${t("rbiList")})`
                : p.ifsc_bank?.unchecked ? t("notChecked") : ""} />
            </dl>
            <p className="mt-2 text-small text-muted-foreground">{s.listings === 1 ? t("oneListing") : t("listings", { n: s.listings })}{s.agreement ? ` · ${t("agreement")}` : ""}</p>
            {missing.length ? <p className="mt-1 text-small font-semibold text-warning">{missing.map((c: any) => c.key).join(", ")}</p> : null}
            <div className="mt-3 flex flex-wrap items-end gap-2">
              <div className="min-w-64 flex-1">
                <Field label={t("note")}><Input value={notes[s.id] ?? ""} maxLength={200} onChange={(e) => setNotes({ ...notes, [s.id]: e.target.value })} /></Field>
              </div>
              <Button disabled={!!busy || missing.length > 0} onClick={() => run(s.id, `/api/admin/sellers/${s.id}/review`, { approve: true, note: notes[s.id] ?? "" })}>
                <CheckCircle2 className="h-4 w-4" />{t("approve")}</Button>
              <Button variant="outline" disabled={!!busy || !(notes[s.id] ?? "").trim()} title={t("noteNeeded")}
                      onClick={() => run(s.id, `/api/admin/sellers/${s.id}/review`, { approve: false, note: notes[s.id] ?? "" })}>
                <XCircle className="h-4 w-4" />{t("reject")}</Button>
            </div>
          </Panel>
        );
      })}
      <Panel title={t("newPacks")}>
        {!d.skus.length ? <p className="text-muted-foreground">{t("noPacks")}</p> : (
          <div className="divide-y">
            {d.skus.map((k: any) => (
              <div key={k.id} className="flex flex-wrap items-end gap-3 py-3">
                <div className="min-w-56 flex-1">
                  <div className="font-bold"><ProductEmoji type={k.type_id} />{[k.brand, k.type, k.variant].filter(Boolean).join(" ")} · {k.pack}</div>
                  <div className="text-small text-muted-foreground num">{k.seller} · {kg(k.grams / 1000)}{k.mrp_rs ? ` · MRP ${inr(k.mrp_rs, { paise: true })}` : ""}
                    {k.maker ? ` · ${k.maker}` : ""}{k.barcode ? ` · ${t("barcodeNo", { x: k.barcode })}` : ""}</div>
                  {k.price_rs != null ? <div className="text-small">{t("sellerAsks", { p: inr(k.price_rs, { paise: true }) })}</div> : null}
                </div>
                <div className="w-44">
                  <Field label={t("villagePrice")}>
                    <Input inputMode="decimal" value={local[k.id] ?? String(k.local_rs ?? "")} onChange={(e) => setLocal({ ...local, [k.id]: e.target.value })} />
                  </Field>
                </div>
                <Button disabled={!!busy} onClick={() => run(k.id, `/api/admin/skus/${k.id}/review`, { approve: true, local_rs: Number(local[k.id] ?? k.local_rs) || null })}>
                  {t("approve")}</Button>
                <Button variant="outline" disabled={!!busy} onClick={() => run(k.id, `/api/admin/skus/${k.id}/review`, { approve: false })}>{t("reject")}</Button>
              </div>
            ))}
          </div>
        )}
      </Panel>
      <Panel title={t("sellers")}>
        {!others.length ? <p className="text-muted-foreground">{t("noSellers")}</p> : (
          <Table>
            <THead><TR><TH>{t("name")}</TH><TH>{t("phone")}</TH><TH>{t("status")}</TH><TH className="text-right">{t("productsCol")}</TH></TR></THead>
            <TBody>
              {others.map((s: any) => (
                <TR key={s.id}>
                  <TD className="font-semibold">{s.name}{s.sample ? <span className="ml-1 rounded bg-surface px-1 text-small font-normal">{t("sample")}</span> : null}</TD>
                  <TD className="num">{s.phone || "—"}</TD>
                  <TD><span className={cn("rounded px-2 py-0.5 text-small font-semibold", s.state === "approved" ? "bg-success-soft text-success"
                    : s.state === "rejected" ? "bg-danger-soft text-destructive" : "bg-surface")}>{t(`s_${s.state}` as AK)}</span></TD>
                  <TD className="text-right num">{s.listings}</TD>
                </TR>
              ))}
            </TBody>
          </Table>
        )}
      </Panel>
    </div>
  );
}

function Row({ k, v }: { k: string; v?: string }) {
  return (
    <div className="flex gap-2">
      <dt className="w-28 shrink-0 text-muted-foreground">{k}</dt>
      <dd className="min-w-0 break-words font-semibold">{v || "—"}</dd>
    </div>
  );
}
