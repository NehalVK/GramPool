/** The front page: language first, then who you are, then your phone number and the code we send. Nothing else. */
import { ArrowLeft, HandHeart, ShieldCheck, ShoppingBasket, Store, Warehouse, type LucideIcon } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { BrandMark, LangSwitch, Notice, Spinner, TruckLoader } from "@/components/common";
import { Turnstile } from "@/components/Turnstile";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/misc";
import { patch, post } from "@/lib/api";
import { explain, HOME, useAuth, type Me, type Role } from "@/lib/auth";
import { C, dict, LANG_NAMES, LANGS, useLang, useT, type Lang } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const W = dict({
  chooseLang: ["Choose your language", "ನಿಮ್ಮ ಭಾಷೆ ಆರಿಸಿ", "अपनी भाषा चुनें"],
  who: ["Who are you?", "ನೀವು ಯಾರು?", "आप कौन हैं?"],
  buyerD: ["I buy for my home", "ನನ್ನ ಮನೆಗೆ ಖರೀದಿಸುತ್ತೇನೆ", "मैं अपने घर के लिए खरीदता/खरीदती हूँ"],
  helperD: ["I order for elders or neighbours", "ಹಿರಿಯರು ಅಥವಾ ನೆರೆಹೊರೆಯವರಿಗೆ ಆರ್ಡರ್ ಮಾಡುತ್ತೇನೆ",
    "मैं बुज़ुर्गों या पड़ोसियों के लिए ऑर्डर करता/करती हूँ"],
  sellerD: ["I sell products to villages", "ಹಳ್ಳಿಗಳಿಗೆ ಸಾಮಾನು ಮಾರುತ್ತೇನೆ", "मैं गाँवों को सामान बेचता/बेचती हूँ"],
  hubD: ["I run a GramPool hub and its truck", "GramPool ಹಬ್ ಮತ್ತು ಲಾರಿ ನಡೆಸುತ್ತೇನೆ", "मैं GramPool हब और उसका ट्रक चलाता/चलाती हूँ"],
  adminD: ["I manage GramPool", "GramPool ನಿರ್ವಹಿಸುತ್ತೇನೆ", "मैं GramPool संभालता/संभालती हूँ"],
  phone: ["Your mobile number", "ನಿಮ್ಮ ಮೊಬೈಲ್ ಸಂಖ್ಯೆ", "आपका मोबाइल नंबर"],
  phoneHint: ["We send a 6-digit code to this number. No password needed.", "ಈ ಸಂಖ್ಯೆಗೆ 6 ಅಂಕಿಯ ಕೋಡ್ ಕಳುಹಿಸುತ್ತೇವೆ. ಪಾಸ್‌ವರ್ಡ್ ಬೇಕಿಲ್ಲ.",
    "इस नंबर पर 6 अंकों का कोड भेजेंगे. पासवर्ड की ज़रूरत नहीं."],
  send: ["Send code", "ಕೋಡ್ ಕಳುಹಿಸಿ", "कोड भेजें"],
  code: ["Enter the code", "ಕೋಡ್ ಹಾಕಿ", "कोड डालें"],
  codeSent: ["We sent a code to {phone}", "{phone} ಗೆ ಕೋಡ್ ಕಳುಹಿಸಿದ್ದೇವೆ", "{phone} पर कोड भेजा है"],
  devCode: ["Test mode: your code is {code}", "ಪರೀಕ್ಷಾ ವಿಧಾನ: ನಿಮ್ಮ ಕೋಡ್ {code}", "टेस्ट मोड: आपका कोड {code} है"],
  verify: ["Sign in", "ಒಳಗೆ ಬನ್ನಿ", "साइन इन करें"],
  resend: ["Send a new code", "ಹೊಸ ಕೋಡ್ ಕಳುಹಿಸಿ", "नया कोड भेजें"],
  resendIn: ["New code in {s} s", "{s} ಸೆಕೆಂಡ್‌ನಲ್ಲಿ ಹೊಸ ಕೋಡ್", "{s} सेकंड में नया कोड"],
  changeNumber: ["Change number", "ಸಂಖ್ಯೆ ಬದಲಿಸಿ", "नंबर बदलें"],
  signingAs: ["Signing in as {role}", "{role} ಆಗಿ ಒಳಗೆ ಬರುತ್ತಿದ್ದೀರಿ", "{role} के रूप में साइन इन"],
  staffNote: ["Admins and hub supervisors can sign in only with a number their GramPool admin has added.",
    "ನಿರ್ವಾಹಕರು ಮತ್ತು ಹಬ್ ಮೇಲ್ವಿಚಾರಕರು GramPool ನಿರ್ವಾಹಕರು ಸೇರಿಸಿದ ಸಂಖ್ಯೆಯಿಂದ ಮಾತ್ರ ಒಳಗೆ ಬರಬಹುದು.",
    "एडमिन और हब सुपरवाइज़र केवल उसी नंबर से साइन इन कर सकते हैं जिसे GramPool एडमिन ने जोड़ा हो."],
  welcome: ["Welcome", "ಸುಸ್ವಾಗತ", "स्वागत है"],
});

const ROLES: { role: Role; icon: LucideIcon; d: keyof typeof W }[] = [
  { role: "buyer", icon: ShoppingBasket, d: "buyerD" },
  { role: "helper", icon: HandHeart, d: "helperD" },
  { role: "seller", icon: Store, d: "sellerD" },
  { role: "hub", icon: Warehouse, d: "hubD" },
  { role: "admin", icon: ShieldCheck, d: "adminD" },
];

export default function SignIn() {
  const t = useT(W);
  const tc = useT(C);
  const { lang, setLang } = useLang();
  const { signedIn, config } = useAuth();
  const siteKey = config?.turnstile_site_key ?? "";
  const [human, setHuman] = useState("");
  const [humanKey, setHumanKey] = useState(0);
  const nav = useNavigate();
  const [step, setStep] = useState<"lang" | "role" | "phone" | "code">(() => {
    try {
      return localStorage.getItem("gp.lang") ? "role" : "lang";
    } catch {
      return "lang";
    }
  });
  const [role, setRole] = useState<Role | null>(null);
  const [phone, setPhone] = useState("");
  const [shownPhone, setShownPhone] = useState("");
  const [code, setCode] = useState("");
  const [devCode, setDevCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [wait, setWait] = useState(0);
  const codeRef = useRef<HTMLInputElement>(null);
  // Was the language picked on this page (the language question, or the buttons at the top)? Then it is the person's
  // choice now and goes onto their account. A language this phone only remembered gives way to the account's.
  const pickedLang = useRef(step === "lang");
  const firstLang = useRef(lang);

  useEffect(() => {
    if (wait <= 0) return;
    const id = setTimeout(() => setWait((w) => w - 1), 1000);
    return () => clearTimeout(id);
  }, [wait]);

  useEffect(() => {
    if (step === "code") codeRef.current?.focus();
  }, [step]);

  const sendCode = async () => {
    if (!role) return;
    setBusy(true);
    setErr("");
    try {
      const r = await post<{ phone: string; dev_code?: string }>("/api/auth/code", { phone, role, lang, turnstile: human });
      setShownPhone(r.phone);
      setDevCode(r.dev_code ?? "");
      setCode("");
      setStep("code");
      setWait(30);
    } catch (e) {
      setErr(explain(e, lang));
    } finally {
      setBusy(false);
      if (siteKey) setHumanKey((k) => k + 1);          // a check token works once
    }
  };

  const verify = async () => {
    if (!role) return;
    setBusy(true);
    setErr("");
    try {
      const r = await post<{ user: Me }>("/api/auth/verify", { phone, role, code, lang });
      let user = r.user;
      if ((pickedLang.current || lang !== firstLang.current) && user.language !== lang) {
        user = await patch<Me>("/api/me", { language: lang }).catch(() => user);
      }
      signedIn(user);
      nav(user.needs.length ? "/setup" : HOME[user.role], { replace: true });
    } catch (e) {
      setErr(explain(e, lang));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-dvh bg-surface">
      <header className="border-b bg-white">
        <div className="mx-auto flex max-w-xl items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-2 text-h3 font-bold text-ink"><BrandMark />{tc("appName")}</div>
          {step !== "lang" ? <LangSwitch compact /> : null}
        </div>
      </header>
      <main className="mx-auto max-w-xl px-4 py-6">
        <TruckLoader className="mb-4 opacity-90" />
        <p className="mb-6 text-center text-body-lg text-muted-foreground">{tc("tagline")}</p>

        <section className="rounded-md border bg-white p-5 shadow-sm" aria-live="polite">
          {step === "lang" ? (
            <>
              <h1 className="mb-4 text-center text-h2 font-bold">
                {LANGS.map((l) => (
                  <span key={l} lang={l} className="block">{(W.chooseLang as readonly string[])[{ en: 0, kn: 1, hi: 2 }[l]]}</span>
                ))}
              </h1>
              <div className="grid gap-3">
                {LANGS.map((l: Lang) => (
                  <button key={l} lang={l} onClick={() => { setLang(l); setStep("role"); }}
                          className={cn("h-16 rounded-md border-2 text-h2 font-bold transition-colors hover:border-primary hover:bg-primary-soft",
                            lang === l ? "border-primary" : "border-input")}>
                    {LANG_NAMES[l]}
                  </button>
                ))}
              </div>
            </>
          ) : null}

          {step === "role" ? (
            <>
              <h1 className="mb-4 text-h2 font-bold">{t("who")}</h1>
              <div className="grid gap-2.5">
                {ROLES.map(({ role: r, icon: Icon, d }) => (
                  <button key={r} onClick={() => { setRole(r); setErr(""); setStep("phone"); }}
                          className="flex items-center gap-4 rounded-md border-2 border-input p-3.5 text-left transition-colors hover:border-primary hover:bg-primary-soft">
                    <span className="grid h-12 w-12 shrink-0 place-items-center rounded-md bg-primary-soft text-primary">
                      <Icon className="h-6 w-6" />
                    </span>
                    <span>
                      <span className="block text-body-lg font-bold">{tc(`role_${r}` as keyof typeof C)}</span>
                      <span className="block text-muted-foreground">{t(d)}</span>
                    </span>
                  </button>
                ))}
              </div>
            </>
          ) : null}

          {step === "phone" && role ? (
            <form onSubmit={(e) => { e.preventDefault(); sendCode(); }} className="space-y-4">
              <button type="button" className="inline-flex min-h-10 items-center gap-1 font-semibold text-primary" onClick={() => setStep("role")}>
                <ArrowLeft className="h-4 w-4" /> {tc("back")}
              </button>
              <h1 className="text-h2 font-bold">{t("signingAs", { role: tc(`role_${role}` as keyof typeof C) })}</h1>
              <label htmlFor="phone" className="block text-body-lg font-semibold">{t("phone")}</label>
              <div className="flex items-stretch">
                <span className="grid place-items-center rounded-l-md border border-r-0 border-input bg-surface px-3 text-body-lg font-semibold">+91</span>
                <Input id="phone" value={phone} autoFocus inputMode="numeric" autoComplete="tel-national" maxLength={14}
                       onChange={(e) => setPhone(e.target.value.replace(/[^\d ]/g, ""))}
                       className="h-14 rounded-l-none text-h3 tracking-wider num" placeholder="98765 43210" />
              </div>
              <p className="text-small text-muted-foreground">{t("phoneHint")}</p>
              {role === "admin" || role === "hub" ? <Notice tone="info">{t("staffNote")}</Notice> : null}
              {siteKey ? <Turnstile siteKey={siteKey} onToken={setHuman} resetKey={humanKey} lang={lang} /> : null}
              {err ? <Notice tone="error">{err}</Notice> : null}
              <Button type="submit" size="xl" className="w-full" disabled={busy || phone.replace(/\D/g, "").length < 10 || (!!siteKey && !human)}>
                {busy ? <Spinner className="text-white" /> : null} {t("send")}
              </Button>
            </form>
          ) : null}

          {step === "code" && role ? (
            <form onSubmit={(e) => { e.preventDefault(); verify(); }} className="space-y-4">
              <button type="button" className="inline-flex min-h-10 items-center gap-1 font-semibold text-primary" onClick={() => setStep("phone")}>
                <ArrowLeft className="h-4 w-4" /> {t("changeNumber")}
              </button>
              <h1 className="text-h2 font-bold">{t("code")}</h1>
              <p className="text-muted-foreground">{t("codeSent", { phone: shownPhone })}</p>
              {devCode ? <Notice tone="warn"><b>{t("devCode", { code: devCode })}</b></Notice> : null}
              <Input id="code" ref={codeRef} value={code} inputMode="numeric" autoComplete="one-time-code" maxLength={6}
                     onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))} aria-label={t("code")}
                     className="h-16 text-center text-[2rem] font-bold tracking-[0.5em] num" placeholder="••••••" />
              {err ? <Notice tone="error">{err}</Notice> : null}
              <Button type="submit" size="xl" className="w-full" disabled={busy || code.length !== 6}>
                {busy ? <Spinner className="text-white" /> : null} {t("verify")}
              </Button>
              {siteKey && wait <= 0 ? <Turnstile siteKey={siteKey} onToken={setHuman} resetKey={humanKey} lang={lang} /> : null}
              <Button type="button" variant="quiet" className="w-full" disabled={wait > 0 || busy || (!!siteKey && !human)} onClick={sendCode}>
                {wait > 0 ? t("resendIn", { s: wait }) : t("resend")}
              </Button>
            </form>
          ) : null}
        </section>
      </main>
    </div>
  );
}
