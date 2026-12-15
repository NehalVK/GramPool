/** After the first sign-in: the person's name, and for a buyer, where to deliver (live location or a place search). */
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Field, LangSwitch, Notice, Spinner, BrandMark } from "@/components/common";
import { LocationPicker, type PlaceValue } from "@/components/LocationPicker";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/misc";
import { post } from "@/lib/api";
import { explain, HOME, useAuth, type Me } from "@/lib/auth";
import { C, dict, useLang, useT } from "@/lib/i18n";

const W = dict({
  title: ["A few details", "ಕೆಲವು ವಿವರಗಳು", "कुछ जानकारी"],
  name: ["Your name", "ನಿಮ್ಮ ಹೆಸರು", "आपका नाम"],
  where: ["Where should we deliver?", "ಎಲ್ಲಿಗೆ ತಲುಪಿಸಬೇಕು?", "कहाँ डिलीवरी करें?"],
  whereHint: ["Allow location so we can find the houses near you and deliver to your door.",
    "ನಿಮ್ಮ ಹತ್ತಿರದ ಮನೆಗಳನ್ನು ಕಂಡು ನಿಮ್ಮ ಬಾಗಿಲಿಗೆ ತಲುಪಿಸಲು ಸ್ಥಳ ಅನುಮತಿಸಿ.", "पास के घर ढूँढकर आपके दरवाज़े तक पहुँचाने के लिए लोकेशन की अनुमति दें."],
  ownHome: ["Your own home (optional)", "ನಿಮ್ಮ ಸ್ವಂತ ಮನೆ (ಐಚ್ಛಿಕ)", "आपका अपना घर (वैकल्पिक)"],
  ownHint: ["Add it if you also order for yourself. You can add the people you help next.",
    "ನಿಮಗೂ ಆರ್ಡರ್ ಮಾಡುವುದಾದರೆ ಸೇರಿಸಿ. ನೀವು ಸಹಾಯ ಮಾಡುವವರನ್ನು ಮುಂದೆ ಸೇರಿಸಬಹುದು.",
    "अगर अपने लिए भी ऑर्डर करते हैं तो जोड़ें. जिनकी मदद करते हैं उन्हें आगे जोड़ सकते हैं."],
  business: ["Business name", "ವ್ಯಾಪಾರದ ಹೆಸರು", "व्यवसाय का नाम"],
  kind: ["What kind of seller are you?", "ನೀವು ಯಾವ ರೀತಿಯ ಮಾರಾಟಗಾರರು?", "आप किस तरह के विक्रेता हैं?"],
  k_brand: ["Brand owner or maker", "ಬ್ರ್ಯಾಂಡ್ ಮಾಲೀಕರು ಅಥವಾ ತಯಾರಕರು", "ब्रांड मालिक या निर्माता"],
  k_mill: ["Mill", "ಗಿರಣಿ", "मिल"],
  k_fpo: ["Farmer producer organisation (FPO)", "ರೈತ ಉತ್ಪಾದಕ ಸಂಸ್ಥೆ (FPO)", "किसान उत्पादक संगठन (FPO)"],
  k_shg: ["Self-help group", "ಸ್ವಸಹಾಯ ಗುಂಪು", "स्वयं सहायता समूह"],
  k_distributor: ["Distributor or wholesaler", "ವಿತರಕರು ಅಥವಾ ಸಗಟು ವ್ಯಾಪಾರಿ", "वितरक या थोक विक्रेता"],
  k_farmer: ["Farmer or grower (fruits, vegetables)", "ರೈತರು (ಹಣ್ಣು, ತರಕಾರಿ)", "किसान (फल, सब्ज़ी)"],
  k_online: ["Online seller", "ಆನ್‌ಲೈನ್ ಮಾರಾಟಗಾರ", "ऑनलाइन विक्रेता"],
  start: ["Start", "ಪ್ರಾರಂಭಿಸಿ", "शुरू करें"],
  needPlace: ["Choose where to deliver first", "ಮೊದಲು ಡೆಲಿವರಿ ಸ್ಥಳ ಆರಿಸಿ", "पहले डिलीवरी की जगह चुनें"],
});

const KINDS = ["brand", "mill", "fpo", "shg", "distributor", "farmer", "online"] as const;

export default function Setup() {
  const t = useT(W);
  const tc = useT(C);
  const { lang } = useLang();
  const { me, refresh, signOut } = useAuth();
  const nav = useNavigate();
  const [name, setName] = useState(me?.name ?? "");
  const [place, setPlace] = useState<PlaceValue | null>(null);
  const [business, setBusiness] = useState("");
  const [kind, setKind] = useState<(typeof KINDS)[number]>("brand");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  if (!me) return null;

  const submit = async () => {
    setErr("");
    if (me.role === "buyer" && !place) return setErr(t("needPlace"));
    setBusy(true);
    try {
      await post<Me>("/api/me/profile", { name: name.trim(), language: lang, place: place ?? undefined,
        business_name: me.role === "seller" ? business.trim() : undefined, seller_kind: me.role === "seller" ? kind : undefined });
      const m = await refresh();
      if (m && !m.needs.length) nav(HOME[m.role], { replace: true });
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
          <div className="flex items-center gap-2 text-h3 font-bold"><BrandMark />{tc("appName")}</div>
          <LangSwitch compact />
        </div>
      </header>
      <main className="mx-auto max-w-xl space-y-5 px-4 py-6">
        <h1 className="text-h1 font-bold">{t("title")}</h1>
        <form className="space-y-5 rounded-md border bg-white p-5" onSubmit={(e) => { e.preventDefault(); submit(); }}>
          <Field label={t("name")} htmlFor="name">
            <Input id="name" value={name} onChange={(e) => setName(e.target.value)} maxLength={80} autoFocus className="h-12 text-body-lg" />
          </Field>
          {me.role === "seller" ? (
            <>
              <Field label={t("business")} htmlFor="biz">
                <Input id="biz" value={business} onChange={(e) => setBusiness(e.target.value)} maxLength={100} className="h-12 text-body-lg" />
              </Field>
              <fieldset className="space-y-2">
                <legend className="mb-1 font-semibold">{t("kind")}</legend>
                <div className="grid gap-2 sm:grid-cols-2">
                  {KINDS.map((k) => (
                    <label key={k} className="flex cursor-pointer items-center gap-2 rounded-md border p-2.5 has-[:checked]:border-primary has-[:checked]:bg-primary-soft">
                      <input type="radio" name="kind" checked={kind === k} onChange={() => setKind(k)} className="h-4 w-4 accent-[#0b5cad]" />
                      {t(`k_${k}` as keyof typeof W)}
                    </label>
                  ))}
                </div>
              </fieldset>
            </>
          ) : null}
          {me.role === "buyer" || me.role === "helper" ? (
            <div className="space-y-2">
              <h2 className="text-h3 font-bold">{me.role === "buyer" ? t("where") : t("ownHome")}</h2>
              <p className="text-muted-foreground">{me.role === "buyer" ? t("whereHint") : t("ownHint")}</p>
              <LocationPicker value={place} onChange={setPlace} />
            </div>
          ) : null}
          {err ? <Notice tone="error">{err}</Notice> : null}
          <Button type="submit" size="xl" className="w-full"
                  disabled={busy || !name.trim() || (me.role === "seller" && business.trim().length < 2)}>
            {busy ? <Spinner className="text-white" /> : null} {t("start")}
          </Button>
          <Button type="button" variant="ghost" className="w-full" onClick={() => signOut().then(() => nav("/", { replace: true }))}>
            {tc("signOut")}
          </Button>
        </form>
      </main>
    </div>
  );
}
