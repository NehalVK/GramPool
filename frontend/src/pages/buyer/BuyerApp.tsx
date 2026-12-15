/** The buyer's own app: home (place, group, truck), shop, cart, orders, account. Only their own household. */
import { Home, MapPin, Package, ShoppingBasket, ShoppingCart, UserRound } from "lucide-react";
import { spaced } from "@/lib/digipin";
import { useCallback, useEffect, useState } from "react";
import { Link, Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Field, FullPageLoader, LangSwitch, Notice, SpeakButton, Spinner } from "@/components/common";
import { LocationPicker, type PlaceValue } from "@/components/LocationPicker";
import { PhoneShell } from "@/components/Shell";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { Input, Switch } from "@/components/ui/misc";
import { del, get, patch } from "@/lib/api";
import { explain, useAuth } from "@/lib/auth";
import { inr } from "@/lib/format";
import { C, dict, useLang, useT } from "@/lib/i18n";
import { useLive, usePoll } from "@/lib/live";
import { AisleGrid, CartView, cartCount, GroupCard, HouseholdProvider, ItemRow, OrdersView, OrderView, ProductView, ShopView,
  stateLabel, showTruck, TruckCard, useHH } from "@/pages/shop/views";
import { S } from "@/pages/shop/words";

const W = dict({
  hello: ["Namaskara, {name}", "ನಮಸ್ಕಾರ, {name}", "नमस्ते, {name}"],
  sayHome: ["Delivering to {place}. {group}", "{place} ಗೆ ತಲುಪಿಸುತ್ತೇವೆ. {group}", "{place} पर डिलीवरी. {group}"],
  activeOrder: ["Your order: {state}", "ನಿಮ್ಮ ಆರ್ಡರ್: {state}", "आपका ऑर्डर: {state}"],
  open: ["Open", "ತೆರೆಯಿರಿ", "खोलें"],
  name: ["Your name", "ನಿಮ್ಮ ಹೆಸರು", "आपका नाम"],
  phone: ["Mobile number", "ಮೊಬೈಲ್ ಸಂಖ್ಯೆ", "मोबाइल नंबर"],
  place: ["Delivery place", "ಡೆಲಿವರಿ ಸ್ಥಳ", "डिलीवरी की जगह"],
  changePlace: ["Change delivery place", "ಡೆಲಿವರಿ ಸ್ಥಳ ಬದಲಿಸಿ", "डिलीवरी की जगह बदलें"],
  sms: ["Also send me SMS", "ನನಗೆ SMS ಕೂಡ ಕಳುಹಿಸಿ", "मुझे SMS भी भेजें"],
  missedCall: ["Phone me when my bag is on the way", "ಚೀಲ ಬರುವಾಗ ನನಗೆ ಫೋನ್ ಮಾಡಿ", "थैला आते समय मुझे फ़ोन करें"],
  deleteAccount: ["Delete my account", "ನನ್ನ ಖಾತೆ ಅಳಿಸಿ", "मेरा खाता हटाएँ"],
  deleteSure: ["Delete your account? Your name, number and address are removed. This cannot be undone.",
    "ನಿಮ್ಮ ಖಾತೆ ಅಳಿಸಬೇಕೆ? ಹೆಸರು, ಸಂಖ್ಯೆ, ವಿಳಾಸ ತೆಗೆಯಲಾಗುತ್ತದೆ. ಮತ್ತೆ ಪಡೆಯಲಾಗದು.",
    "खाता हटाएँ? आपका नाम, नंबर और पता हट जाएगा. यह वापस नहीं होगा."],
  landmark: ["Landmark", "ಹೆಗ್ಗುರುತು", "पहचान"],
});

function useHome() {
  const { lang } = useLang();
  const [hid, setHid] = useState<string | null>(null);
  const [err, setErr] = useState("");
  const load = useCallback(() => {
    setErr("");
    get<{ households: any[] }>("/api/households")
      .then((r) => setHid(r.households.find((h) => h.kind === "self")?.id ?? null))
      .catch((e) => setErr(explain(e, lang)));
  }, [lang]);
  useEffect(() => { load(); }, [load]);
  return { hid, err, retry: load };
}

export default function BuyerApp() {
  const tc = useT(C);
  const { hid, err, retry } = useHome();
  if (err) {
    return (
      <div className="mx-auto grid min-h-dvh max-w-md place-items-center p-4">
        <div className="space-y-3 text-center"><Notice tone="warn">{err}</Notice><Button onClick={retry}>{tc("retry")}</Button></div>
      </div>
    );
  }
  if (!hid) return <FullPageLoader />;
  return (
    <HouseholdProvider hid={hid} base="/buyer" helper={false}>
      <BuyerFrame />
    </HouseholdProvider>
  );
}

function BuyerFrame() {
  const t = useT(S);
  const { cart, hh } = useHH();
  const nav = [
    { to: "/buyer", label: t("home"), icon: Home, end: true },
    { to: "/buyer/shop", label: t("shop"), icon: ShoppingBasket },
    { to: "/buyer/cart", label: t("cart"), icon: ShoppingCart, badge: cartCount(cart) },
    { to: "/buyer/orders", label: t("orders"), icon: Package },
    { to: "/buyer/account", label: t("account"), icon: UserRound },
  ];
  return (
    <PhoneShell nav={nav} sub={<span className="inline-flex items-center gap-1"><MapPin className="h-3.5 w-3.5" />{hh.place_name}</span>}>
      <Routes>
        <Route index element={<BuyerHome />} />
        <Route path="shop" element={<ShopView />} />
        <Route path="shop/item/:id" element={<ProductView />} />
        <Route path="cart" element={<CartView />} />
        <Route path="orders" element={<OrdersView />} />
        <Route path="orders/:oid" element={<OrderView />} />
        <Route path="account" element={<Account />} />
        <Route path="*" element={<Navigate to="/buyer" replace />} />
      </Routes>
    </PhoneShell>
  );
}

export function PlaceBoard({ place, sub, code }: { place: string; sub?: string; code?: string }) {
  const t = useT(S);
  return (
    <div className="board px-4 py-3">
      <div className="flex items-center gap-1.5 text-small font-semibold"><MapPin className="h-4 w-4" />{t("deliverTo")}</div>
      <div className="text-h2 font-bold leading-tight">{place}</div>
      {sub ? <div className="text-small font-medium">{sub}</div> : null}
      {code ? <div className="mt-1 text-small font-semibold">DIGIPIN <span className="num tracking-wider">{spaced(code)}</span></div> : null}
    </div>
  );
}

function BuyerHome() {
  const t = useT(W);
  const ts = useT(S);
  const { me } = useAuth();
  const { lang } = useLang();
  const { hh } = useHH();
  const [data, setData] = useState<any>(null);
  const load = useCallback(() => get(`/api/households/${hh.id}/home`).then(setData).catch(() => {}), [hh.id]);
  usePoll(load, 30000, [hh.id, lang]);
  useLive(() => load());
  const groupText = data?.group?.in_group
    ? (data.group.ready ? ts("groupReadyText", { n: data.group.houses, v: inr(data.group.value_rs) })
      : ts("groupGrowing", { n: data.group.houses, v: inr(data.group.value_rs), th: inr(data.group.threshold_rs), miss: inr(data.group.missing_rs) }))
    : "";
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <h1 className="text-h2 font-bold">{t("hello", { name: me?.name ?? "" })}</h1>
        <SpeakButton text={() => t("sayHome", { place: hh.place_name, group: groupText })} />
      </div>
      <PlaceBoard place={hh.place_name} sub={hh.landmark || hh.address_line || undefined} code={hh.digipin} />
      {!hh.served ? <Notice tone="warn">{ts("notServed")}</Notice> : null}
      {!data ? <Spinner /> : data.group?.in_group || !(data.orders ?? []).length ? <GroupCard group={data.group} /> : null}
      {(data?.orders ?? []).map((o: any) => (
        <div key={o.id} className="space-y-2">
          <Link to={`/buyer/orders/${o.id}`} className="flex items-center justify-between rounded-md border border-primary bg-primary-soft p-3">
            <span className="font-semibold">{t("activeOrder", { state: stateLabel(ts, o.state) })}</span>
            <span className="text-primary">{t("open")} →</span>
          </Link>
          {o.can.wait_choice ? <Notice tone="warn">{ts("waitAsk")}</Notice> : null}
          {showTruck(o) ? <TruckCard tracking={o.tracking} /> : null}
        </div>
      ))}
      {data?.asks?.length ? <Notice tone="warn">{ts("caseAsk")}</Notice> : null}
      {data?.usual?.length ? (
        <section>
          <h2 className="mb-1 text-body-lg font-bold">{ts("orderAgain")}</h2>
          <div className="divide-y">{data.usual.map((it: any) => <ItemRow key={it.id} it={it} compact />)}</div>
        </section>
      ) : null}
      <section>
        <h2 className="mb-2 text-body-lg font-bold">{ts("aisles")}</h2>
        <AisleGrid />
      </section>
    </div>
  );
}

function Account() {
  const t = useT(W);
  const tc = useT(C);
  const { lang } = useLang();
  const { me, refresh, signOut } = useAuth();
  const { hh, reloadHH } = useHH();
  const nav = useNavigate();
  const [name, setName] = useState(me?.name ?? "");
  const [editPlace, setEditPlace] = useState(false);
  const [place, setPlace] = useState<PlaceValue | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<any>) => {
    setBusy(true);
    try {
      await fn();
      await refresh();
      reloadHH();
      toast.success(tc("saved"));
    } catch (e) {
      toast.error(explain(e, lang));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="space-y-5">
      <section className="space-y-3 rounded-md border p-4">
        <Field label={t("name")}>
          <div className="flex gap-2">
            <Input aria-label={t("name")} value={name} onChange={(e) => setName(e.target.value)} maxLength={80} />
            <Button disabled={busy || !name.trim() || name === me?.name} onClick={() => run(() => patch("/api/me", { name }))}>{tc("save")}</Button>
          </div>
        </Field>
        <Field label={t("phone")}><div className="text-body-lg font-semibold num">{me?.phone}</div></Field>
        <Field label={tc("language")}><LangSwitch /></Field>
      </section>
      <section className="space-y-3 rounded-md border p-4">
        <h2 className="font-bold">{t("place")}</h2>
        <PlaceBoard place={hh.place_name} sub={[hh.address_line, hh.landmark].filter(Boolean).join(" · ") || undefined} code={hh.digipin} />
        {editPlace ? (
          <>
            <LocationPicker value={place} onChange={setPlace} />
            <div className="flex gap-2">
              <Button disabled={busy || !place} onClick={() => run(async () => {
                await patch(`/api/households/${hh.id}`, { ...place, name: me?.name ?? hh.name, language: lang, notify: hh.notify ?? "app" });
                setEditPlace(false);
              })}>{tc("save")}</Button>
              <Button variant="ghost" onClick={() => setEditPlace(false)}>{tc("cancel")}</Button>
            </div>
          </>
        ) : <Button variant="secondary" onClick={() => setEditPlace(true)}>{t("changePlace")}</Button>}
      </section>
      <section className="space-y-3 rounded-md border p-4">
        <label className="flex items-center justify-between gap-3">
          <span>{t("sms")}</span>
          <Switch checked={!!me?.notify_sms} onCheckedChange={(v) => run(() => patch("/api/me", { notify_sms: v }))} />
        </label>
        <label className="flex items-center justify-between gap-3">
          <span>{t("missedCall")}</span>
          <Switch checked={hh.notify === "sms_call"} onCheckedChange={(v) => run(() => patch(`/api/households/${hh.id}`, {
            name: hh.name, lat: hh.lat, lng: hh.lng, place_name: hh.place_name, address_line: hh.address_line ?? "",
            landmark: hh.landmark ?? "", language: lang, notify: v ? "sms_call" : "app" }))} />
        </label>
      </section>
      <div className="grid gap-2">
        <Button variant="secondary" size="lg" onClick={() => signOut().then(() => nav("/", { replace: true }))}>{tc("signOut")}</Button>
        <Button variant="outline" onClick={() => signOut(true).then(() => nav("/", { replace: true }))}>{tc("signOutAll")}</Button>
        <Button variant="danger" onClick={() => setConfirmDelete(true)}>{t("deleteAccount")}</Button>
      </div>
      <Dialog open={confirmDelete} onOpenChange={setConfirmDelete}>
        <DialogContent className="max-w-md">
          <DialogTitle>{t("deleteAccount")}</DialogTitle>
          <p>{t("deleteSure")}</p>
          <div className="flex gap-2">
            <Button variant="destructive" onClick={async () => {
              try {
                await del("/api/me");
                await signOut();
                nav("/", { replace: true });
              } catch (e) {
                toast.error(explain(e, lang));
              }
            }}>{t("deleteAccount")}</Button>
            <Button variant="ghost" onClick={() => setConfirmDelete(false)}>{tc("cancel")}</Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

