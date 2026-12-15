/** The admin console: everything across every hub. Each page loads only what it shows and refreshes live. */
import { Bot, Building2, CheckCircle2, ClipboardCheck, ClipboardList, Clock, Home, LayoutDashboard, Map as MapIcon, MessageSquare,
  PlugZap, Settings, ShieldCheck, Store, Truck, Users, Wallet } from "lucide-react";
import { useCallback, useState } from "react";
import { Link, Navigate, Route, Routes, useParams } from "react-router-dom";
import { Notice, Spinner } from "@/components/common";
import { ConsoleShell, PageTitle, Panel, Stat } from "@/components/Shell";
import { WeatherChip } from "@/components/Weather";
import { buttonVariants } from "@/components/ui/button";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/misc";
import { get } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { inr, kg } from "@/lib/format";
import { useT } from "@/lib/i18n";
import { useLive, usePoll } from "@/lib/live";
import { cn } from "@/lib/utils";
import { HubDesk, useSoon } from "@/pages/hub/HubApp";
import { Approvals, Reviews } from "./Decisions";
import { Integrations } from "./Integrations";
import { LiveMap } from "./LiveMap";
import { Money, Orders, Runs } from "./Operations";
import { Hubs, People } from "./PeopleHubs";
import { Agents, Messages, SettingsPage } from "./System";
import { A } from "./words";

export default function AdminApp() {
  const t = useT(A);
  const { me } = useAuth();
  const [o, setO] = useState<any>(null);
  const load = useCallback(() => get("/api/admin/overview").then(setO).catch(() => {}), []);
  usePoll(load, 30000);
  useLive((e) => { if (["approvals", "cases", "seller"].includes(e.topic)) load(); });
  const nav = [
    { to: "/admin", label: t("overview"), icon: LayoutDashboard, end: true },
    { to: "/admin/map", label: t("map"), icon: MapIcon },
    { to: "/admin/runs", label: t("runs"), icon: Truck },
    { to: "/admin/orders", label: t("orders"), icon: ClipboardList },
    { to: "/admin/money", label: t("money"), icon: Wallet },
    { to: "/admin/approvals", label: t("approvals"), icon: ShieldCheck, badge: (o?.approvals ?? 0) + (o?.cases_open ?? 0) || undefined },
    { to: "/admin/reviews", label: t("reviews"), icon: ClipboardCheck, badge: o?.reviews || undefined },
    { to: "/admin/people", label: t("people"), icon: Users },
    { to: "/admin/hubs", label: t("hubs"), icon: Building2 },
    { to: "/admin/messages", label: t("messages"), icon: MessageSquare, badge: o?.messages_failed || undefined },
    { to: "/admin/agents", label: t("agents"), icon: Bot },
    { to: "/admin/integrations", label: t("integrationsNav"), icon: PlugZap },
    { to: "/admin/settings", label: t("settings"), icon: Settings },
  ];
  return (
    <ConsoleShell nav={nav} title={t("console")} sub={me?.name}>
      <Routes>
        <Route index element={<Overview o={o} reload={load} />} />
        <Route path="map" element={<LiveMap />} />
        <Route path="runs" element={<Runs />} />
        <Route path="orders" element={<Orders />} />
        <Route path="money" element={<Money />} />
        <Route path="approvals" element={<Approvals onChange={load} />} />
        <Route path="reviews" element={<Reviews onChange={load} />} />
        <Route path="people" element={<People />} />
        <Route path="hubs" element={<Hubs onChange={load} />} />
        <Route path="hubs/:hubId/desk/*" element={<DeskForHub />} />
        <Route path="messages" element={<Messages />} />
        <Route path="agents" element={<Agents />} />
        <Route path="integrations" element={<Integrations />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/admin" replace />} />
      </Routes>
    </ConsoleShell>
  );
}

/** The hub desk, opened by an admin for one hub (every call carries ?hub=). */
function DeskForHub() {
  const { hubId = "" } = useParams();
  return <HubDesk key={hubId} hubId={hubId} base={`/admin/hubs/${hubId}/desk`} tabs />;
}

function Overview({ o, reload }: { o: any; reload: () => void }) {
  const t = useT(A);
  const soon = useSoon(reload, 1500);
  useLive((e) => { if (["orders", "runs", "groups"].includes(e.topic)) soon(); });
  if (!o) return <Spinner />;
  const os = o.orders ?? {};
  const onTrucks = (os.frozen ?? 0) + (os.packed ?? 0) + (os.out ?? 0);
  const m = o.money;
  return (
    <div className="space-y-4">
      <PageTitle>{t("overview")}</PageTitle>
      {!o.hubs.length ? (
        <Panel title={t("startHere")} className="border-primary">
          <ol className="list-decimal space-y-1.5 pl-5">
            <li>{t("step1")}</li>
            <li>{t("step2")}</li>
            <li>{t("step3")}</li>
          </ol>
          <div className="mt-3 flex flex-wrap gap-2">
            <Link className={buttonVariants()} to="/admin/hubs?new=1">{t("createHub")}</Link>
            <Link className={buttonVariants({ variant: "outline" })} to="/admin/people">{t("inviteStaff")}</Link>
            <Link className={buttonVariants({ variant: "outline" })} to="/admin/reviews">{t("reviews")}</Link>
          </div>
        </Panel>
      ) : null}
      {o.warnings?.length ? (
        <Notice tone="warn">
          <p className="font-semibold">{t("goLive")}</p>
          <ul className="mt-1 list-disc pl-5">{o.warnings.map((w: string) => <li key={w}>{w}</li>)}</ul>
        </Notice>
      ) : null}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Stat icon={Home} label={t("households")} value={o.people.households} />
        <Stat icon={Clock} label={t("waitingOrders")} value={os.paid ?? 0} />
        <Stat icon={Truck} label={t("onTrucks")} value={onTrucks} />
        <Stat icon={CheckCircle2} label={t("deliveredN")} value={os.delivered ?? 0} tone="ok" />
        <Stat icon={Wallet} label={t("heldNow")} value={inr(m.still_held_rs)} />
        <Stat icon={Truck} label={t("trucksActive")} value={o.runs_active} />
        <Stat icon={Users} label={t("buyersHelpers")} value={`${o.people.buyers} · ${o.people.helpers}`} />
        <Stat icon={Store} label={t("sellers")} value={o.people.sellers} />
      </div>
      {o.services ? (
        <Link to="/admin/integrations" className={cn("flex flex-wrap items-center gap-2 rounded-md border bg-white px-4 py-3 hover:bg-surface",
          o.services.problems.length && "border-warning")}>
          <PlugZap className={cn("h-5 w-5", o.services.problems.length ? "text-[#7a3d06]" : "text-success")} />
          <span className="font-semibold">{t("servicesLine", { w: o.services.working, n: o.services.total })}</span>
          {o.services.problems.length ? <span className="text-small text-[#7a3d06]">{t("servicesProblems", { x: o.services.problems.join(", ") })}</span> : null}
          <span className="ml-auto text-small font-semibold text-primary underline">{t("integrationsNav")}</span>
        </Link>
      ) : null}
      {o.people.unserved ? <p className="text-small text-muted-foreground">{t("unserved", { n: o.people.unserved })}</p> : null}
      {o.approvals || o.reviews || o.cases_open ? (
        <Link to={o.approvals || o.cases_open ? "/admin/approvals" : "/admin/reviews"}
              className="block rounded-md border border-warning bg-warning-soft px-4 py-3 font-semibold text-[#7a3d06] hover:underline">
          {t("toDecide")}: {t("toDecideVal", { a: o.approvals, r: o.reviews, c: o.cases_open })}
        </Link>
      ) : null}
      {o.messages_failed ? <Notice tone="error">{t("failedMsgs", { n: o.messages_failed })}</Notice> : null}
      <Panel title={t("hubs")}>
        {o.hubs.length ? (
          <div className="overflow-x-auto">
            <Table>
              <THead><TR><TH>{t("hubName")}</TH><TH>{t("weatherCol")}</TH><TH className="text-right">{t("housesCol")}</TH><TH className="text-right">{t("groupsCol")}</TH>
                <TH className="text-right">{t("paidKg")}</TH><TH className="text-right">{t("readyKg")}</TH><TH /></TR></THead>
              <TBody>
                {o.hubs.map((h: any) => (
                  <TR key={h.id}>
                    <TD><div className="font-semibold">{h.name}</div><div className="text-small text-muted-foreground">{h.place_name}</div>
                      {h.digipin ? <div className="text-small text-muted-foreground">DIGIPIN <span className="num font-semibold">{h.digipin}</span></div> : null}</TD>
                    <TD><WeatherChip day={h.weather} /></TD>
                    <TD className="text-right num">{h.houses}</TD>
                    <TD className="text-right num">{h.ready_groups} / {h.groups}</TD>
                    <TD className="text-right num">{kg(h.waiting_kg)}</TD>
                    <TD className={cn("text-right num", h.ready_kg >= h.min_kg && "font-bold text-success")}>{kg(h.ready_kg)} <span className="text-small text-muted-foreground">/ {kg(h.min_kg)}</span></TD>
                    <TD className="whitespace-nowrap text-right">
                      <Link className={buttonVariants({ variant: "ghost", size: "sm" })} to={`/admin/map?hub=${h.id}`}>{t("showMap")}</Link>
                      <Link className={buttonVariants({ variant: "outline", size: "sm" })} to={`/admin/hubs/${h.id}/desk`}>{t("openDesk")}</Link>
                    </TD>
                  </TR>
                ))}
              </TBody>
            </Table>
          </div>
        ) : <p className="text-muted-foreground">{t("noHubs")}</p>}
      </Panel>
      <Panel title={t("moneyBook")} action={<span className={cn("rounded px-2 py-0.5 text-small font-semibold", m.ok ? "bg-success-soft text-success" : "bg-danger-soft text-destructive")}>
        {m.ok ? t("balanced") : t("unbalanced")}</span>}>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Stat label={t("held")} value={inr(m.held_rs)} />
          <Stat label={t("released")} value={inr(m.released_rs)} />
          <Stat label={t("refunded")} value={inr(m.refunded_rs)} />
          <Stat label={t("stillHeld")} value={inr(m.still_held_rs)} />
        </div>
      </Panel>
    </div>
  );
}
