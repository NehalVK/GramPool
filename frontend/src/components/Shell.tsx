/** App frames: a phone-first frame with bottom tabs (buyer, helper) and a console frame (seller, hub, admin). */
import { Bell, LogOut, type LucideIcon } from "lucide-react";
import { useCallback, useState, type ReactNode, type ComponentType } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { LangMenu, LangSwitch } from "@/components/common";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { get, post } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { C, useT } from "@/lib/i18n";
import { useLive, usePoll } from "@/lib/live";
import { when } from "@/lib/format";
import { cn } from "@/lib/utils";

export type NavItem = { to: string; label: string; icon: LucideIcon; end?: boolean; badge?: number };

function Inbox() {
  const t = useT(C);
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<{ items: any[]; unread: number }>({ items: [], unread: 0 });
  const load = useCallback(() => get("/api/me/inbox").then(setData).catch(() => {}), []);
  usePoll(load, 30000);
  useLive(() => load());
  return (
    <>
      <button onClick={() => { setOpen(true); post("/api/me/inbox/read").then(load).catch(() => {}); }}
              className="relative grid h-10 w-10 shrink-0 place-items-center rounded-md hover:bg-surface"
              aria-label={data.unread ? `${t("notifications")} ${data.unread}` : t("notifications")}>
        <Bell className="h-5 w-5" />
        {data.unread ? (
          <span className="absolute -right-0.5 -top-0.5 grid h-5 min-w-5 place-items-center rounded-full bg-destructive px-1 text-[12px] font-bold text-white">
            {data.unread}
          </span>
        ) : null}
      </button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-md">
          <DialogTitle>{t("notifications")}</DialogTitle>
          <div className="max-h-[60vh] space-y-2 overflow-y-auto">
            {data.items.length ? data.items.map((n) => (
              <div key={n.id} className={cn("rounded-md border p-3", !n.read && "border-primary bg-primary-soft")}>
                <p>{n.body}</p>
                <p className="mt-1 text-small text-muted-foreground">{when(n.at)}</p>
              </div>
            )) : <p className="text-muted-foreground">{t("noMessages")}</p>}
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}

export function PhoneShell({ nav, children, title, sub }: { nav: NavItem[]; children: ReactNode; title?: ReactNode; sub?: ReactNode }) {
  const t = useT(C);
  return (
    <div className="hh min-h-dvh bg-white pb-24">
      <header className="sticky top-0 z-30 border-b bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-3xl items-center gap-2 px-3 py-2">
          <div className="min-w-0 flex-1">
            <div className="truncate text-h3 font-bold leading-tight">{title ?? t("appName")}</div>
            {sub ? <div className="truncate text-small text-muted-foreground">{sub}</div> : null}
          </div>
          <LangSwitch compact className="hidden sm:inline-flex" />
          <LangMenu className="sm:hidden" />
          <Inbox />
        </div>
      </header>
      <main className="mx-auto max-w-3xl px-3 py-4">{children}</main>
      <nav className="fixed inset-x-0 bottom-0 z-30 border-t bg-white" aria-label="Main">
        <div className="mx-auto grid max-w-3xl" style={{ gridTemplateColumns: `repeat(${nav.length}, minmax(0, 1fr))` }}>
          {nav.map(({ to, label, icon: Icon, end, badge }) => (
            <NavLink key={to} to={to} end={end}
                     className={({ isActive }) => cn("relative flex flex-col items-center gap-0.5 py-2 text-[0.8125rem] font-semibold",
                       isActive ? "text-primary" : "text-muted-foreground")}>
              {({ isActive }) => (
                <>
                  <span className={cn("grid h-8 w-12 place-items-center rounded-full", isActive && "bg-primary-soft")}>
                    <Icon className="h-6 w-6" />
                  </span>
                  <span className="max-w-full truncate px-1">{label}</span>
                  {badge ? (
                    <span className="absolute right-[calc(50%-1.6rem)] top-1 grid h-5 min-w-5 place-items-center rounded-full bg-destructive px-1 text-[12px] font-bold text-white">
                      {badge}
                    </span>
                  ) : null}
                </>
              )}
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  );
}

export function ConsoleShell({ nav, children, title, sub }: { nav: NavItem[]; children: ReactNode; title: ReactNode; sub?: ReactNode }) {
  const t = useT(C);
  const { me, signOut } = useAuth();
  const go = useNavigate();
  return (
    <div className="min-h-dvh bg-surface">
      <header className="sticky top-0 z-30 border-b bg-white">
        <div className="flex items-center gap-2 px-3 py-2.5 sm:gap-3 sm:px-4">
          <div className="min-w-0 flex-1">
            <div className="truncate text-body-lg font-bold leading-tight sm:text-h3">{title}</div>
            {sub ? <div className="truncate text-small text-muted-foreground">{sub}</div> : null}
          </div>
          <span className="hidden text-small text-muted-foreground sm:inline">{me?.name}</span>
          <LangSwitch compact className="hidden sm:inline-flex" />
          <LangMenu className="sm:hidden" />
          <Inbox />
          <button className="grid h-10 w-10 shrink-0 place-items-center rounded-md hover:bg-surface" aria-label={t("signOut")}
                  onClick={() => signOut().then(() => go("/", { replace: true }))}>
            <LogOut className="h-5 w-5" />
          </button>
        </div>
        <nav className="flex gap-1 overflow-x-auto border-t px-2 py-1.5 lg:hidden" aria-label="Sections">
          {nav.map(({ to, label, icon: Icon, end, badge }) => (
            <NavLink key={to} to={to} end={end}
                     className={({ isActive }) => cn("relative flex min-h-10 shrink-0 items-center gap-1.5 rounded-md px-3 py-2 text-small font-semibold",
                       isActive ? "bg-ink text-white" : "text-foreground hover:bg-surface")}>
              <Icon className="h-4 w-4" />
              {label}
              {badge ? <span className="rounded-full bg-destructive px-1.5 text-[12px] text-white">{badge}</span> : null}
            </NavLink>
          ))}
        </nav>
      </header>
      <div className="flex">
        <aside className="sticky top-[57px] hidden h-[calc(100dvh-57px)] w-60 shrink-0 overflow-y-auto border-r bg-white p-2 lg:block">
          {nav.map(({ to, label, icon: Icon, end, badge }) => (
            <NavLink key={to} to={to} end={end}
                     className={({ isActive }) => cn("mb-0.5 flex items-center gap-2.5 rounded-md px-3 py-2 font-semibold",
                       isActive ? "bg-ink text-white" : "text-foreground hover:bg-surface")}>
              <Icon className="h-5 w-5" />
              <span className="flex-1">{label}</span>
              {badge ? <span className="rounded-full bg-destructive px-1.5 text-[12px] text-white">{badge}</span> : null}
            </NavLink>
          ))}
        </aside>
        <main className="min-w-0 flex-1 p-4 lg:p-6">{children}</main>
      </div>
    </div>
  );
}

export function PageTitle({ children, action, sub }: { children: ReactNode; action?: ReactNode; sub?: ReactNode }) {
  return (
    <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-h2 font-bold">{children}</h1>
        {sub ? <p className="mt-0.5 text-muted-foreground">{sub}</p> : null}
      </div>
      {action}
    </div>
  );
}

export function Panel({ title, children, className, action }: { title?: ReactNode; children: ReactNode; className?: string; action?: ReactNode }) {
  return (
    <section className={cn("rounded-md border bg-white p-4", className)}>
      {title ? (
        <div className="mb-3 flex items-center justify-between gap-2">
          <h2 className="text-body-lg font-bold">{title}</h2>
          {action}
        </div>
      ) : null}
      {children}
    </section>
  );
}

export function Stat({ label, value, tone, icon: Icon, hint }: {
  label: string; value: ReactNode; tone?: "ok" | "warn" | "bad"; icon?: ComponentType<{ className?: string }>; hint?: ReactNode;
}) {
  return (
    <div className="flex items-start gap-3 rounded-md border bg-white p-3">
      {Icon ? (
        <span className={cn("grid h-9 w-9 shrink-0 place-items-center rounded-md bg-primary-soft text-primary",
          tone === "ok" && "bg-success-soft text-success", tone === "warn" && "bg-warning-soft text-[#7a3d06]",
          tone === "bad" && "bg-danger-soft text-destructive")}>
          <Icon className="h-5 w-5" />
        </span>
      ) : null}
      <div className="min-w-0">
        <div className="text-small text-muted-foreground">{label}</div>
        <div className={cn("mt-0.5 text-h2 font-bold num", tone === "ok" && "text-success", tone === "warn" && "text-warning",
          tone === "bad" && "text-destructive")}>{value}</div>
        {hint ? <div className="text-small text-muted-foreground">{hint}</div> : null}
      </div>
    </div>
  );
}
