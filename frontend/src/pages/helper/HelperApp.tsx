/** The helper's app: the people they help, each with their own delivery address, cart and orders. */
import { HandHeart, Home, MapPin, Package, Phone, Plus, ShoppingBasket, ShoppingCart, UserRound, Users } from "lucide-react";
import { useCallback, useState } from "react";
import { Link, Navigate, Route, Routes, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { Field, LangSwitch, Notice, Spinner } from "@/components/common";
import { LocationPicker, type PlaceValue } from "@/components/LocationPicker";
import { PhoneShell } from "@/components/Shell";
import { EmptyState } from "@/components/kit";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/misc";
import { del, get, patch, post } from "@/lib/api";
import { explain, useAuth } from "@/lib/auth";
import { C, dict, LANG_NAMES, LANGS, useLang, useT, type Lang } from "@/lib/i18n";
import { useLive, usePoll } from "@/lib/live";
import { cn } from "@/lib/utils";
import { PlaceBoard } from "@/pages/buyer/BuyerApp";
import { AisleGrid, CartView, cartCount, GroupCard, HouseholdProvider, OrdersView, OrderView, ProductView, ShopView, stateLabel,
  showTruck, TruckCard, useHH } from "@/pages/shop/views";
import { S } from "@/pages/shop/words";

const W = dict({
  people: ["People I help", "ನಾನು ಸಹಾಯ ಮಾಡುವವರು", "जिनकी मैं मदद करता/करती हूँ"],
  peopleTab: ["People", "ಜನರು", "लोग"],
  addPerson: ["Add a person", "ವ್ಯಕ್ತಿಯನ್ನು ಸೇರಿಸಿ", "व्यक्ति जोड़ें"],
  noPeople: ["No one added yet", "ಇನ್ನೂ ಯಾರನ್ನೂ ಸೇರಿಸಿಲ್ಲ", "अभी कोई नहीं जोड़ा"],
  noPeopleHint: ["Add an elder or a neighbour: their name, phone number and where the bag should go.",
    "ಹಿರಿಯರು ಅಥವಾ ನೆರೆಯವರನ್ನು ಸೇರಿಸಿ: ಹೆಸರು, ಫೋನ್ ಸಂಖ್ಯೆ ಮತ್ತು ಚೀಲ ಎಲ್ಲಿಗೆ ಹೋಗಬೇಕು.",
    "किसी बुज़ुर्ग या पड़ोसी को जोड़ें: नाम, फ़ोन नंबर और थैला कहाँ जाना है."],
  myself: ["Myself", "ನಾನೇ", "मैं खुद"],
  shoppingFor: ["Shopping for {name}", "{name} ಅವರಿಗಾಗಿ ಖರೀದಿ", "{name} के लिए खरीदारी"],
  personName: ["Their name", "ಅವರ ಹೆಸರು", "उनका नाम"],
  personPhone: ["Their mobile number (any phone)", "ಅವರ ಮೊಬೈಲ್ ಸಂಖ್ಯೆ (ಯಾವುದೇ ಫೋನ್)", "उनका मोबाइल नंबर (कोई भी फ़ोन)"],
  personPhoneHint: ["They get an SMS and a phone call in their language when the bag is on the way and when it is delivered.",
    "ಚೀಲ ಬರುವಾಗ ಮತ್ತು ತಲುಪಿದಾಗ ಅವರಿಗೆ ಅವರ ಭಾಷೆಯಲ್ಲಿ SMS ಮತ್ತು ಫೋನ್ ಕರೆ ಬರುತ್ತದೆ.", "थैला आने और पहुँचने पर उन्हें उनकी भाषा में SMS और फ़ोन कॉल मिलेगी."],
  personLang: ["Their language for messages", "ಸಂದೇಶಗಳಿಗೆ ಅವರ ಭಾಷೆ", "संदेशों के लिए उनकी भाषा"],
  howTell: ["How should we tell them?", "ಅವರಿಗೆ ಹೇಗೆ ತಿಳಿಸಬೇಕು?", "उन्हें कैसे बताएँ?"],
  smsCall: ["SMS and a phone call", "SMS ಮತ್ತು ಫೋನ್ ಕರೆ", "SMS और फ़ोन कॉल"],
  smsOnly: ["SMS only", "SMS ಮಾತ್ರ", "केवल SMS"],
  whereDeliver: ["Where should their bag go?", "ಅವರ ಚೀಲ ಎಲ್ಲಿಗೆ ಹೋಗಬೇಕು?", "उनका थैला कहाँ जाए?"],
  whereHint: ["Stand at their house and use this phone's location, or search for their village.",
    "ಅವರ ಮನೆಯ ಬಳಿ ನಿಂತು ಈ ಫೋನ್‌ನ ಸ್ಥಳ ಬಳಸಿ, ಅಥವಾ ಅವರ ಊರು ಹುಡುಕಿ.", "उनके घर पर खड़े होकर इस फ़ोन की लोकेशन लें, या उनका गाँव खोजें."],
  savePerson: ["Save this person", "ಈ ವ್ಯಕ್ತಿಯನ್ನು ಉಳಿಸಿ", "इस व्यक्ति को सहेजें"],
  changeAddress: ["Change delivery address", "ಡೆಲಿವರಿ ವಿಳಾಸ ಬದಲಿಸಿ", "डिलीवरी का पता बदलें"],
  removePerson: ["Remove {name}", "{name} ಅವರನ್ನು ತೆಗೆಯಿರಿ", "{name} को हटाएँ"],
  inCart: ["{n} in cart", "ಬುಟ್ಟಿಯಲ್ಲಿ {n}", "टोकरी में {n}"],
  name: ["Your name", "ನಿಮ್ಮ ಹೆಸರು", "आपका नाम"],
  addMyself: ["Add my own home too", "ನನ್ನ ಮನೆಯನ್ನೂ ಸೇರಿಸಿ", "मेरा अपना घर भी जोड़ें"],
  needPlace: ["Choose where the bag should go", "ಚೀಲ ಎಲ್ಲಿಗೆ ಹೋಗಬೇಕು ಎಂದು ಆರಿಸಿ", "थैला कहाँ जाए, चुनें"],
});

export default function HelperApp() {
  return (
    <Routes>
      <Route index element={<People />} />
      <Route path="add" element={<AddPerson />} />
      <Route path="account" element={<HelperAccount />} />
      <Route path="p/:hid/*" element={<PersonArea />} />
      <Route path="*" element={<Navigate to="/helper" replace />} />
    </Routes>
  );
}

function rootNav(t: (k: keyof typeof W) => string, ts: (k: keyof typeof S) => string) {
  return [
    { to: "/helper", label: t("peopleTab"), icon: Users, end: true },
    { to: "/helper/add", label: t("addPerson"), icon: Plus },
    { to: "/helper/account", label: ts("account"), icon: UserRound },
  ];
}

function People() {
  const t = useT(W);
  const ts = useT(S);
  const { lang } = useLang();
  const [list, setList] = useState<any[] | null>(null);
  const load = useCallback(() => get("/api/households").then((r) => setList(r.households)).catch(() => {}), []);
  usePoll(load, 30000, [lang]);
  useLive(() => load());
  return (
    <PhoneShell nav={rootNav(t, ts)}>
      <div className="space-y-4">
        <div className="flex items-center justify-between gap-2">
          <h1 className="text-h2 font-bold">{t("people")}</h1>
          <Button asChild><Link to="/helper/add"><Plus className="h-5 w-5" />{t("addPerson")}</Link></Button>
        </div>
        {!list ? <Spinner /> : null}
        {list && !list.length ? <EmptyState title={t("noPeople")}>{t("noPeopleHint")}</EmptyState> : null}
        <div className="grid gap-2">
          {(list ?? []).map((p) => (
            <Link key={p.id} to={`/helper/p/${p.id}`} className="flex items-center gap-3 rounded-md border p-3 hover:border-primary hover:bg-primary-soft">
              <span className={cn("grid h-12 w-12 shrink-0 place-items-center rounded-full", p.kind === "self" ? "bg-board" : "bg-primary-soft text-primary")}>
                {p.kind === "self" ? <Home className="h-6 w-6" /> : <HandHeart className="h-6 w-6" />}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block font-bold">{p.kind === "self" ? `${t("myself")} · ${p.name}` : p.name}</span>
                <span className="flex items-center gap-1 truncate text-small text-muted-foreground"><MapPin className="h-3.5 w-3.5" />{p.place_name}</span>
                {p.active_order ? <span className="block text-small font-semibold text-primary">{stateLabel(ts, p.active_order.state)}</span> : null}
              </span>
              {p.cart_count ? <span className="rounded-full bg-primary px-2 py-0.5 text-small font-bold text-white">{t("inCart", { n: p.cart_count })}</span> : null}
            </Link>
          ))}
        </div>
      </div>
    </PhoneShell>
  );
}

function AddPerson() {
  const t = useT(W);
  const ts = useT(S);
  const tc = useT(C);
  const { lang } = useLang();
  const nav = useNavigate();
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [plang, setPlang] = useState<Lang>(lang);
  const [notify, setNotify] = useState<"sms_call" | "sms">("sms_call");
  const [place, setPlace] = useState<PlaceValue | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const submit = async () => {
    if (!place) return setErr(t("needPlace"));
    setBusy(true);
    setErr("");
    try {
      const r = await post("/api/households", { ...place, name, phone, language: plang, notify });
      nav(`/helper/p/${r.id}`, { replace: true });
    } catch (e) {
      setErr(explain(e, lang));
    } finally {
      setBusy(false);
    }
  };
  return (
    <PhoneShell nav={rootNav(t, ts)}>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); submit(); }}>
        <h1 className="text-h2 font-bold">{t("addPerson")}</h1>
        <Field label={t("personName")}><Input value={name} onChange={(e) => setName(e.target.value)} maxLength={80} className="h-12" /></Field>
        <Field label={t("personPhone")} hint={t("personPhoneHint")}>
          <div className="flex">
            <span className="grid place-items-center rounded-l-md border border-r-0 bg-surface px-3 font-semibold">+91</span>
            <Input aria-label={t("personPhone")} value={phone} onChange={(e) => setPhone(e.target.value.replace(/[^\d ]/g, ""))} inputMode="numeric" maxLength={14}
                   className="h-12 rounded-l-none num" />
          </div>
        </Field>
        <Field label={t("personLang")}>
          <div className="flex gap-2">
            {LANGS.map((l) => (
              <button type="button" key={l} onClick={() => setPlang(l)} lang={l} aria-pressed={plang === l}
                      className={cn("min-h-11 flex-1 rounded-md border px-2 py-1.5 font-semibold leading-snug", plang === l && "border-ink bg-ink text-white")}>{LANG_NAMES[l]}</button>
            ))}
          </div>
        </Field>
        <Field label={t("howTell")}>
          <div className="flex gap-2">
            {(["sms_call", "sms"] as const).map((n) => (
              <button type="button" key={n} onClick={() => setNotify(n)} aria-pressed={notify === n}
                      className={cn("min-h-11 flex-1 rounded-md border px-2 py-1.5 font-semibold leading-snug", notify === n && "border-ink bg-ink text-white")}>
                {n === "sms_call" ? t("smsCall") : t("smsOnly")}
              </button>
            ))}
          </div>
        </Field>
        <div className="space-y-2">
          <h2 className="text-h3 font-bold">{t("whereDeliver")}</h2>
          <p className="text-muted-foreground">{t("whereHint")}</p>
          <LocationPicker value={place} onChange={setPlace} forOther />
        </div>
        {err ? <Notice tone="error">{err}</Notice> : null}
        <Button type="submit" size="xl" className="w-full" disabled={busy || !name.trim() || phone.replace(/\D/g, "").length < 10}>
          {busy ? <Spinner className="text-white" /> : null}{t("savePerson")}
        </Button>
        <Button type="button" variant="ghost" className="w-full" onClick={() => nav("/helper")}>{tc("cancel")}</Button>
      </form>
    </PhoneShell>
  );
}

function PersonArea() {
  const { hid } = useParams();
  if (!hid) return <Navigate to="/helper" replace />;
  return (
    <HouseholdProvider hid={hid} base={`/helper/p/${hid}`} helper>
      <PersonFrame />
    </HouseholdProvider>
  );
}

function PersonFrame() {
  const t = useT(W);
  const ts = useT(S);
  const { hh, cart, base } = useHH();
  const nav = [
    { to: "/helper", label: t("peopleTab"), icon: Users, end: true },
    { to: base, label: ts("home"), icon: Home, end: true },
    { to: `${base}/shop`, label: ts("shop"), icon: ShoppingBasket },
    { to: `${base}/cart`, label: ts("cart"), icon: ShoppingCart, badge: cartCount(cart) },
    { to: `${base}/orders`, label: ts("orders"), icon: Package },
  ];
  return (
    <PhoneShell nav={nav} title={t("shoppingFor", { name: hh.name })}
                sub={<span className="inline-flex items-center gap-1"><MapPin className="h-3.5 w-3.5" />{hh.place_name}</span>}>
      <Routes>
        <Route index element={<PersonHome />} />
        <Route path="shop" element={<ShopView />} />
        <Route path="shop/item/:id" element={<ProductView />} />
        <Route path="cart" element={<CartView />} />
        <Route path="orders" element={<OrdersView />} />
        <Route path="orders/:oid" element={<OrderView />} />
        <Route path="*" element={<Navigate to={base} replace />} />
      </Routes>
    </PhoneShell>
  );
}

function PersonHome() {
  const t = useT(W);
  const ts = useT(S);
  const tc = useT(C);
  const { lang } = useLang();
  const { hh, base, reloadHH } = useHH();
  const nav = useNavigate();
  const [data, setData] = useState<any>(null);
  const [edit, setEdit] = useState(false);
  const [place, setPlace] = useState<PlaceValue | null>(null);
  const load = useCallback(() => get(`/api/households/${hh.id}/home`).then(setData).catch(() => {}), [hh.id]);
  usePoll(load, 30000, [hh.id, lang]);
  useLive(() => load());
  const saveAddress = async () => {
    try {
      await patch(`/api/households/${hh.id}`, { ...place, name: hh.name, phone: hh.phone, language: hh.language ?? "en", notify: hh.notify ?? "sms_call" });
      toast.success(tc("saved"));
      setEdit(false);
      reloadHH();
      load();
    } catch (e) {
      toast.error(explain(e, lang));
    }
  };
  return (
    <div className="space-y-4">
      <PlaceBoard place={hh.place_name} sub={[hh.address_line, hh.landmark].filter(Boolean).join(" · ") || undefined} code={hh.digipin} />
      {hh.kind === "helped" ? <p className="flex items-center gap-1.5 text-muted-foreground"><Phone className="h-4 w-4" />{hh.phone}</p> : null}
      {!hh.served ? <Notice tone="warn">{ts("notServed")}</Notice> : null}
      {!data ? <Spinner /> : data.group?.in_group || !(data.orders ?? []).length ? <GroupCard group={data.group} /> : null}
      {(data?.orders ?? []).map((o: any) => (
        <div key={o.id} className="space-y-2">
          <Link to={`${base}/orders/${o.id}`} className="flex items-center justify-between rounded-md border border-primary bg-primary-soft p-3 font-semibold">
            {stateLabel(ts, o.state)} <span className="text-primary">→</span>
          </Link>
          {showTruck(o) ? <TruckCard tracking={o.tracking} /> : null}
        </div>
      ))}
      <section>
        <h2 className="mb-2 text-body-lg font-bold">{ts("aisles")}</h2>
        <AisleGrid />
      </section>
      <section className="space-y-3 rounded-md border p-4">
        {edit ? (
          <>
            <LocationPicker value={place} onChange={setPlace} forOther={hh.kind === "helped"} />
            <div className="flex gap-2">
              <Button disabled={!place} onClick={saveAddress}>{tc("save")}</Button>
              <Button variant="ghost" onClick={() => setEdit(false)}>{tc("cancel")}</Button>
            </div>
          </>
        ) : <Button variant="secondary" onClick={() => setEdit(true)}>{t("changeAddress")}</Button>}
        {hh.kind === "helped" ? (
          <Button variant="danger" onClick={async () => {
            try {
              await del(`/api/households/${hh.id}`);
              nav("/helper", { replace: true });
            } catch (e) {
              toast.error(explain(e, lang));
            }
          }}>{t("removePerson", { name: hh.name })}</Button>
        ) : null}
      </section>
    </div>
  );
}

function HelperAccount() {
  const t = useT(W);
  const ts = useT(S);
  const tc = useT(C);
  const { lang } = useLang();
  const { me, refresh, signOut } = useAuth();
  const nav = useNavigate();
  const [name, setName] = useState(me?.name ?? "");
  const [addSelf, setAddSelf] = useState(false);
  const [place, setPlace] = useState<PlaceValue | null>(null);
  const save = async (fn: () => Promise<any>) => {
    try {
      await fn();
      await refresh();
      toast.success(tc("saved"));
    } catch (e) {
      toast.error(explain(e, lang));
    }
  };
  return (
    <PhoneShell nav={rootNav(t, ts)}>
      <div className="space-y-4">
        <section className="space-y-3 rounded-md border p-4">
          <Field label={t("name")}>
            <div className="flex gap-2">
              <Input aria-label={t("name")} value={name} onChange={(e) => setName(e.target.value)} maxLength={80} />
              <Button disabled={!name.trim() || name === me?.name} onClick={() => save(() => patch("/api/me", { name }))}>{tc("save")}</Button>
            </div>
          </Field>
          <p className="font-semibold num">{me?.phone}</p>
          <LangSwitch />
        </section>
        <section className="space-y-3 rounded-md border p-4">
          {addSelf ? (
            <>
              <LocationPicker value={place} onChange={setPlace} />
              <Button disabled={!place} onClick={() => save(async () => {
                await post("/api/me/profile", { name: me?.name || name, language: lang, place });
                setAddSelf(false);
              })}>{tc("save")}</Button>
            </>
          ) : <Button variant="secondary" onClick={() => setAddSelf(true)}>{t("addMyself")}</Button>}
        </section>
        <Button variant="secondary" size="lg" className="w-full" onClick={() => signOut().then(() => nav("/", { replace: true }))}>{tc("signOut")}</Button>
      </div>
    </PhoneShell>
  );
}
