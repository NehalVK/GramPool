/** People and staff accounts; hubs and their trucks. */
import { Building2, Plus, Search, Truck, UserPlus } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Field, Spinner } from "@/components/common";
import { EmptyState } from "@/components/kit";
import { LocationPicker, type PlaceValue } from "@/components/LocationPicker";
import { MapView } from "@/components/MapView";
import { PageTitle, Panel } from "@/components/Shell";
import { Button, buttonVariants } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { Input, Table, TBody, TD, TH, THead, TR } from "@/components/ui/misc";
import { del, get, patch, post } from "@/lib/api";
import { explain } from "@/lib/auth";
import { kg, when } from "@/lib/format";
import { C, useLang, useT } from "@/lib/i18n";
import { usePoll } from "@/lib/live";
import { cn } from "@/lib/utils";
import { A, type AK } from "./words";

const ROLES = ["buyer", "helper", "seller", "hub", "admin"] as const;

/* ------------------------------------------------------------------------------------------------ people */
export function People() {
  const t = useT(A);
  const { lang } = useLang();
  const [role, setRole] = useState("");
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [d, setD] = useState<any>(null);
  const [hubs, setHubs] = useState<any[]>([]);
  useEffect(() => {
    const id = window.setTimeout(() => setQuery(q.trim()), 350);
    return () => window.clearTimeout(id);
  }, [q]);
  const load = useCallback(() => {
    const p = new URLSearchParams();
    if (role) p.set("role_", role);
    if (query) p.set("q", query);
    get(`/api/admin/people${p.size ? `?${p}` : ""}`).then(setD).catch((e) => toast.error(explain(e, lang)));
  }, [role, query, lang]);
  usePoll(load, 30000, [load]);
  useEffect(() => { get("/api/admin/hubs").then((r) => setHubs(r.hubs)).catch(() => {}); }, []);
  const hubName = useMemo(() => new Map(hubs.map((h) => [h.id, h.name])), [hubs]);
  const setStatus = async (id: string, status: "active" | "suspended") => {
    try {
      await post(`/api/admin/users/${id}/status`, { status });
      load();
    } catch (e) {
      toast.error(explain(e, lang));
    }
  };
  return (
    <div className="space-y-4">
      <PageTitle>{t("people")}</PageTitle>
      <StaffPanel hubs={hubs} invites={d?.invites ?? []} adminPhones={d?.admin_phones ?? []} onChange={load} />
      <div className="flex flex-wrap items-center gap-2">
        {(["", ...ROLES] as const).map((r) => (
          <button key={r || "all"} onClick={() => setRole(r)} className={cn("rounded-full border px-3 py-1.5 font-semibold",
            role === r ? "border-ink bg-ink text-white" : "bg-white")}>{r ? t(`role_${r}` as AK) : t("everyone")}</button>
        ))}
        <div className="relative ml-auto w-full sm:w-72">
          <Search className="pointer-events-none absolute left-3 top-3 h-5 w-5 text-muted-foreground" />
          <Input aria-label={t("search")} placeholder={t("search")} className="bg-white pl-10" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
      </div>
      {!d ? <Spinner /> : !d.people.length ? <EmptyState title={t("noPeople")} /> : (
        <div className="overflow-x-auto rounded-md border bg-white">
          <Table>
            <THead><TR><TH>{t("name")}</TH><TH>{t("phone")}</TH><TH>{t("role")}</TH><TH>{t("place")}</TH><TH className="text-right">{t("households")}</TH>
              <TH>{t("lastSeen")}</TH><TH>{t("status")}</TH><TH /></TR></THead>
            <TBody>
              {d.people.map((p: any) => (
                <TR key={p.id}>
                  <TD className="font-semibold">{p.name || "—"}{p.demo ? <span className="ml-1 rounded bg-surface px-1 text-small font-normal">{t("sample")}</span> : null}</TD>
                  <TD className="num">{p.phone}</TD>
                  <TD>{t(`role_${p.role}` as AK)}{p.role === "hub" && p.hub_id ? <span className="block text-small text-muted-foreground">{hubName.get(p.hub_id)}</span> : null}</TD>
                  <TD className="text-small">{p.place || "—"}</TD>
                  <TD className="text-right num">{p.households}</TD>
                  <TD className="text-small">{when(p.last_seen_at)}</TD>
                  <TD><span className={cn("rounded px-2 py-0.5 text-small font-semibold", p.status === "active" ? "bg-success-soft text-success" : "bg-danger-soft text-destructive")}>
                    {p.status === "active" ? t("active") : t("suspended")}</span></TD>
                  <TD>{p.status === "active"
                    ? <Button size="sm" variant="ghost" onClick={() => setStatus(p.id, "suspended")}>{t("suspend")}</Button>
                    : <Button size="sm" variant="outline" onClick={() => setStatus(p.id, "active")}>{t("activate")}</Button>}</TD>
                </TR>
              ))}
            </TBody>
          </Table>
        </div>
      )}
    </div>
  );
}

function StaffPanel({ hubs, invites, adminPhones, onChange }: { hubs: any[]; invites: any[]; adminPhones: string[]; onChange: () => void }) {
  const t = useT(A);
  const { lang } = useLang();
  const [f, setF] = useState({ phone: "", name: "", role: "hub", hub_id: "" });
  const [busy, setBusy] = useState(false);
  const hubId = f.hub_id || hubs[0]?.id || "";
  const add = async () => {
    setBusy(true);
    try {
      await post("/api/admin/staff", { phone: f.phone, name: f.name, role: f.role, hub_id: f.role === "hub" ? hubId : null });
      toast.success(t("invited"));
      setF({ ...f, phone: "", name: "" });
      onChange();
    } catch (e) {
      toast.error(explain(e, lang));
    } finally {
      setBusy(false);
    }
  };
  const revoke = async (id: string) => {
    try {
      await del(`/api/admin/staff/${id}`);
      onChange();
    } catch (e) {
      toast.error(explain(e, lang));
    }
  };
  const hubName = new Map(hubs.map((h) => [h.id, h.name]));
  return (
    <Panel title={t("staff")}>
      <p className="mb-3 text-small text-muted-foreground">{t("staffHint")}</p>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-[repeat(4,minmax(0,1fr))_auto] lg:items-end">
        <Field label={t("mobile")}>
          <div className="flex items-center rounded-md border border-input bg-surface focus-within:ring-[3px] focus-within:ring-ring/40">
            <span className="px-3 font-semibold text-muted-foreground">+91</span>
            <input className="h-11 w-full rounded-r-md bg-transparent pr-3 outline-none num" inputMode="numeric" maxLength={10} value={f.phone}
                   onChange={(e) => setF({ ...f, phone: e.target.value.replace(/\D/g, "").slice(0, 10) })} aria-label={t("mobile")} />
          </div>
        </Field>
        <Field label={t("name")}><Input value={f.name} maxLength={80} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
        <Field label={t("role")}>
          <select className="h-11 w-full rounded-md border border-input bg-surface px-3" value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}>
            <option value="hub">{t("role_hub")}</option>
            <option value="admin">{t("role_admin")}</option>
          </select>
        </Field>
        {f.role === "hub" ? (
          <Field label={t("atHub")}>
            <select className="h-11 w-full rounded-md border border-input bg-surface px-3" value={hubId} onChange={(e) => setF({ ...f, hub_id: e.target.value })}>
              {!hubs.length ? <option value="">{t("noHubs")}</option> : null}
              {hubs.map((h) => <option key={h.id} value={h.id}>{h.name}</option>)}
            </select>
          </Field>
        ) : <div className="hidden lg:block" />}
        <Button disabled={busy || f.phone.length !== 10 || (f.role === "hub" && !hubId)} onClick={add}><UserPlus className="h-4 w-4" />{t("invite")}</Button>
      </div>
      {invites.length ? (
        <div className="mt-4 divide-y rounded-md border">
          {invites.map((i) => (
            <div key={i.id} className="flex flex-wrap items-center gap-3 px-3 py-2">
              <span className="w-36 font-semibold num">{i.phone}</span>
              <span className="min-w-0 flex-1">{i.name || "—"} · {t(`role_${i.role}` as AK)}{i.hub_id ? ` · ${hubName.get(i.hub_id) ?? ""}` : ""}</span>
              <span className={cn("text-small", i.used_at ? "text-success" : "text-muted-foreground")}>{i.used_at ? t("used") : t("notUsed")}</span>
              <Button size="sm" variant="ghost" onClick={() => revoke(i.id)}>{t("revoke")}</Button>
            </div>
          ))}
        </div>
      ) : null}
      {adminPhones.length ? <p className="mt-2 text-small text-muted-foreground">{t("fromEnv", { x: adminPhones.join(", ") })}</p> : null}
    </Panel>
  );
}

/* ------------------------------------------------------------------------------------------------ hubs and trucks */
export function Hubs({ onChange }: { onChange: () => void }) {
  const t = useT(A);
  const { lang } = useLang();
  const [sp, setSp] = useSearchParams();
  const [hubs, setHubs] = useState<any[] | null>(null);
  const load = useCallback(() => get("/api/admin/hubs").then((r) => setHubs(r.hubs)).catch((e) => toast.error(explain(e, lang))), [lang]);
  usePoll(load, 30000, [load]);
  const creating = sp.get("new") === "1";
  const setCreating = (v: boolean) => setSp(v ? { new: "1" } : {});
  const changed = () => { load(); onChange(); };
  const circles = useMemo(() => (hubs ?? []).filter((h) => h.active).map((h) => ({ id: h.id, lat: h.lat, lng: h.lng, radius: h.radius_km * 1000,
    color: "#0b5cad", title: h.name })), [hubs]);
  const markers = useMemo(() => (hubs ?? []).map((h) => ({ id: h.id, lat: h.lat, lng: h.lng, kind: "hub" as const,
    color: h.active ? "#ffcb05" : "#94a3b8", title: h.name })), [hubs]);
  return (
    <div className="space-y-4">
      <PageTitle action={<Button onClick={() => setCreating(true)}><Plus className="h-4 w-4" />{t("createHub")}</Button>}>{t("hubs")}</PageTitle>
      {!hubs ? <Spinner /> : !hubs.length ? (
        <EmptyState title={t("noHubs")} action={<Button onClick={() => setCreating(true)}><Plus className="h-4 w-4" />{t("createHub")}</Button>}>{t("step1")}</EmptyState>
      ) : (
        <>
          <MapView markers={markers} circles={circles} height={320} fitKey={`hubs-${hubs.length}`} />
          <div className="grid gap-4 xl:grid-cols-2">{hubs.map((h) => <HubCard key={h.id} hub={h} onChange={changed} />)}</div>
        </>
      )}
      <NewHub open={creating} onClose={() => setCreating(false)} onDone={changed} />
    </div>
  );
}

function NewHub({ open, onClose, onDone }: { open: boolean; onClose: () => void; onDone: () => void }) {
  const t = useT(A);
  const tc = useT(C);
  const { lang } = useLang();
  const [name, setName] = useState("");
  const [place, setPlace] = useState<PlaceValue | null>(null);
  const [radius, setRadius] = useState("40");
  const [busy, setBusy] = useState(false);
  const create = async () => {
    if (!place) return;
    setBusy(true);
    try {
      await post("/api/admin/hubs", { name: name.trim(), lat: place.lat, lng: place.lng, place_name: place.place_name, radius_km: Number(radius) || 40 });
      toast.success(t("hubCreated"));
      setName("");
      setPlace(null);
      onDone();
      onClose();
    } catch (e) {
      toast.error(explain(e, lang));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog open={open} onOpenChange={(v) => !v && onClose()}>
      <DialogContent className="max-h-[92vh] max-w-xl overflow-y-auto">
        <DialogTitle>{t("createHub")}</DialogTitle>
        <div className="space-y-4">
          <Field label={t("hubNameLabel")}><Input value={name} maxLength={80} onChange={(e) => setName(e.target.value)} /></Field>
          <div>
            <p className="mb-2 font-semibold">{t("hubSite")}</p>
            <LocationPicker kind="hub" value={place} onChange={setPlace} />
          </div>
          <Field label={t("radius")} hint={t("radiusHint")}>
            <Input inputMode="numeric" className="w-32 num" value={radius} onChange={(e) => setRadius(e.target.value.replace(/\D/g, "").slice(0, 3))} />
          </Field>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={onClose}>{tc("cancel")}</Button>
            <Button disabled={busy || name.trim().length < 2 || !place} onClick={create}><Building2 className="h-4 w-4" />{t("createHub")}</Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function HubCard({ hub, onChange }: { hub: any; onChange: () => void }) {
  const t = useT(A);
  const tc = useT(C);
  const { lang } = useLang();
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(hub.name);
  const [radius, setRadius] = useState(String(hub.radius_km));
  const [truck, setTruck] = useState({ name: "", capacity: "2000" });
  const act = async (fn: () => Promise<unknown>): Promise<boolean> => {
    try {
      await fn();
      onChange();
      return true;
    } catch (e) {
      toast.error(explain(e, lang));
      return false;
    }
  };
  return (
    <Panel title={<span className="flex items-center gap-2"><Building2 className="h-5 w-5 text-primary" />{hub.name}
      {!hub.active ? <span className="rounded bg-surface px-2 py-0.5 text-small font-semibold">{t("hubOff")}</span> : null}</span>}
           action={<Link className={buttonVariants({ variant: "outline", size: "sm" })} to={`/admin/hubs/${hub.id}/desk`}>{t("openDesk")}</Link>}>
      <p className="text-muted-foreground">{hub.place_name}</p>
      <p className="text-small text-muted-foreground">{t("servesKm", { km: hub.radius_km })} · {t("housesHere", { n: hub.households })}</p>
      {editing ? (
        <div className="mt-3 grid gap-2 sm:grid-cols-[1fr_8rem_auto] sm:items-end">
          <Field label={t("hubNameLabel")}><Input value={name} maxLength={80} onChange={(e) => setName(e.target.value)} /></Field>
          <Field label={t("radius")}><Input inputMode="numeric" value={radius} onChange={(e) => setRadius(e.target.value.replace(/\D/g, "").slice(0, 3))} /></Field>
          <div className="flex gap-2">
            <Button onClick={() => act(() => patch(`/api/admin/hubs/${hub.id}`, { name: name.trim(), radius_km: Number(radius) || hub.radius_km })).then((ok) => ok && setEditing(false))}>{tc("save")}</Button>
            <Button variant="ghost" onClick={() => setEditing(false)}>{tc("cancel")}</Button>
          </div>
        </div>
      ) : (
        <div className="mt-2 flex flex-wrap gap-2">
          <Button size="sm" variant="ghost" onClick={() => setEditing(true)}>{t("edit")}</Button>
          <Button size="sm" variant="ghost" onClick={() => act(() => patch(`/api/admin/hubs/${hub.id}`, { active: !hub.active }))}>
            {hub.active ? t("closeHub") : t("openHub")}</Button>
        </div>
      )}
      <h3 className="mb-1 mt-4 font-bold">{t("trucks")}</h3>
      <div className="divide-y rounded-md border">
        {hub.trucks.map((tr: any) => <TruckRow key={tr.id} truck={tr} onChange={onChange} />)}
      </div>
      <div className="mt-3 grid gap-2 sm:grid-cols-[1fr_8rem_auto] sm:items-end">
        <Field label={t("truckName")}><Input value={truck.name} maxLength={40} placeholder={`Truck ${hub.trucks.length + 1}`} onChange={(e) => setTruck({ ...truck, name: e.target.value })} /></Field>
        <Field label={t("capacity")}><Input inputMode="numeric" value={truck.capacity} onChange={(e) => setTruck({ ...truck, capacity: e.target.value.replace(/\D/g, "").slice(0, 5) })} /></Field>
        <Button variant="outline" disabled={Number(truck.capacity) < 100} onClick={() => act(() => post(`/api/admin/hubs/${hub.id}/trucks`,
          { name: truck.name.trim() || `Truck ${hub.trucks.length + 1}`, capacity_kg: Number(truck.capacity) })).then((ok) => ok && setTruck({ name: "", capacity: "2000" }))}>
          <Truck className="h-4 w-4" />{t("addTruck")}</Button>
      </div>
    </Panel>
  );
}

function TruckRow({ truck, onChange }: { truck: any; onChange: () => void }) {
  const t = useT(A);
  const tc = useT(C);
  const { lang } = useLang();
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(truck.name);
  const [cap, setCap] = useState(String(truck.capacity_kg));
  const save = async (body: any) => {
    try {
      await patch(`/api/admin/trucks/${truck.id}`, { name: truck.name, capacity_kg: truck.capacity_kg, ...body });
      setEditing(false);
      onChange();
    } catch (e) {
      toast.error(explain(e, lang));
    }
  };
  if (editing) {
    return (
      <div className="grid gap-2 p-2 sm:grid-cols-[1fr_7rem_auto] sm:items-center">
        <Input aria-label={t("truckName")} value={name} maxLength={40} onChange={(e) => setName(e.target.value)} />
        <Input aria-label={t("capacity")} inputMode="numeric" value={cap} onChange={(e) => setCap(e.target.value.replace(/\D/g, "").slice(0, 5))} />
        <div className="flex gap-1">
          <Button size="sm" onClick={() => save({ name: name.trim(), capacity_kg: Number(cap) })}>{tc("save")}</Button>
          <Button size="sm" variant="ghost" onClick={() => setEditing(false)}>{tc("cancel")}</Button>
        </div>
      </div>
    );
  }
  return (
    <div className={cn("flex flex-wrap items-center gap-2 px-3 py-2", !truck.active && "opacity-60")}>
      <Truck className="h-4 w-4 text-muted-foreground" />
      <span className="font-semibold">{truck.name}</span>
      <span className="text-small text-muted-foreground num">{kg(truck.capacity_kg)}</span>
      <span className={cn("rounded px-1.5 py-0.5 text-small font-semibold", truck.status === "busy" ? "bg-primary-soft text-primary" : "bg-surface")}>
        {truck.status === "busy" ? t("busy") : t("idle")}</span>
      <span className="flex-1" />
      <Button size="sm" variant="ghost" onClick={() => setEditing(true)}>{t("edit")}</Button>
      {truck.status !== "busy" ? (
        <Button size="sm" variant="ghost" onClick={() => save({ active: !truck.active })}>{truck.active ? t("retire") : t("restore")}</Button>
      ) : null}
    </div>
  );
}
