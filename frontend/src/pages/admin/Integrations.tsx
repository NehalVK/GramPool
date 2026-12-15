/** Every outside service GramPool uses: what it does, whether it needs a key, how it has been doing since the server
 *  started, and a live "Test now" that calls it from the server. */
import { CheckCircle2, CircleDashed, CircleSlash, ExternalLink, KeyRound, PlugZap, RefreshCw, TriangleAlert, XCircle } from "lucide-react";
import { useCallback, useRef, useState } from "react";
import { toast } from "sonner";
import { Notice, Spinner } from "@/components/common";
import { PageTitle, Panel } from "@/components/Shell";
import { Button } from "@/components/ui/button";
import { get, post } from "@/lib/api";
import { explain } from "@/lib/auth";
import { dict, useLang, useT } from "@/lib/i18n";
import { usePoll } from "@/lib/live";
import { cn } from "@/lib/utils";

const W = dict({
  title: ["Integrations", "ಸಂಪರ್ಕಿತ ಸೇವೆಗಳು", "जुड़ी सेवाएँ"],
  sub: ["Free outside services. If one is slow or down, GramPool carries on without it.",
    "ಉಚಿತ ಹೊರಗಿನ ಸೇವೆಗಳು. ಯಾವುದಾದರೂ ನಿಧಾನ ಅಥವಾ ಸ್ಥಗಿತವಾದರೆ GramPool ಅದಿಲ್ಲದೆ ಮುಂದುವರಿಯುತ್ತದೆ.",
    "मुफ़्त बाहरी सेवाएँ. कोई धीमी या बंद हो तो GramPool उसके बिना चलता रहता है."],
  off: ["Outside services are switched off on this server (GRAMPOOL_EXTERNAL_APIS=0).", "ಈ ಸರ್ವರ್‌ನಲ್ಲಿ ಹೊರಗಿನ ಸೇವೆಗಳು ಆಫ್ ಆಗಿವೆ (GRAMPOOL_EXTERNAL_APIS=0).",
    "इस सर्वर पर बाहरी सेवाएँ बंद हैं (GRAMPOOL_EXTERNAL_APIS=0)."],
  testAll: ["Test all", "ಎಲ್ಲವನ್ನೂ ಪರೀಕ್ಷಿಸಿ", "सब जाँचें"],
  test: ["Test now", "ಈಗ ಪರೀಕ್ಷಿಸಿ", "अभी जाँचें"],
  keyless: ["Free, no key", "ಉಚಿತ, ಕೀ ಬೇಡ", "मुफ़्त, कुंजी नहीं चाहिए"],
  needsKey: ["Needs a key: {env}", "ಕೀ ಬೇಕು: {env}", "कुंजी चाहिए: {env}"],
  settings: ["Settings: {env}", "ಸೆಟ್ಟಿಂಗ್: {env}", "सेटिंग: {env}"],
  st_ok: ["Working", "ಕೆಲಸ ಮಾಡುತ್ತಿದೆ", "चल रही है"],
  st_waiting: ["Ready, not used yet", "ಸಿದ್ಧ, ಇನ್ನೂ ಬಳಸಿಲ್ಲ", "तैयार, अभी इस्तेमाल नहीं हुई"],
  st_error: ["Last call failed", "ಕೊನೆಯ ಕರೆ ವಿಫಲ", "आखिरी कॉल विफल"],
  st_down: ["Paused after repeated failures", "ಪದೇ ಪದೇ ವಿಫಲವಾದ ಕಾರಣ ತಡೆಹಿಡಿಯಲಾಗಿದೆ", "बार-बार विफल होने से रोकी गई"],
  st_off: ["Not set up", "ಹೊಂದಿಸಿಲ್ಲ", "सेट नहीं है"],
  st_disabled: ["Switched off", "ಆಫ್", "बंद"],
  stats: ["{c} calls · {f} failed{ms}", "{c} ಕರೆಗಳು · {f} ವಿಫಲ{ms}", "{c} कॉल · {f} विफल{ms}"],
  stats1: ["1 call · {f} failed{ms}", "1 ಕರೆ · {f} ವಿಫಲ{ms}", "1 कॉल · {f} विफल{ms}"],
  lastOk: ["last success {t}", "ಕೊನೆಯ ಯಶಸ್ಸು {t}", "आखिरी सफलता {t}"],
  passed: ["Test passed", "ಪರೀಕ್ಷೆ ಯಶಸ್ವಿ", "जाँच सफल"],
  failed: ["Test failed", "ಪರೀಕ್ಷೆ ವಿಫಲ", "जाँच विफल"],
  docs: ["Docs", "ದಾಖಲೆ", "दस्तावेज़"],
  ua: ["Calls identify themselves as: {ua}", "ಕರೆಗಳ ಗುರುತು: {ua}", "कॉल की पहचान: {ua}"],
  // what each service does in GramPool
  open_meteo: ["Weather warnings for delivery days: rain, storms, heat (hub, admin, buyer's truck card, rain allowance in arrival times)",
    "ಡೆಲಿವರಿ ದಿನಗಳ ಹವಾಮಾನ ಎಚ್ಚರಿಕೆ: ಮಳೆ, ಗುಡುಗು, ಬಿಸಿಲು (ಹಬ್, ನಿರ್ವಾಹಕ, ಖರೀದಿದಾರರ ಲಾರಿ ಕಾರ್ಡ್, ಆಗಮನ ಸಮಯದಲ್ಲಿ ಮಳೆ ಅವಕಾಶ)",
    "डिलीवरी के दिनों के मौसम की चेतावनी: बारिश, तूफ़ान, गर्मी (हब, एडमिन, खरीदार का ट्रक कार्ड, पहुँचने के समय में बारिश की छूट)"],
  osrm: ["Real road distances and driving times for each truck load; road routes on the maps",
    "ಪ್ರತಿ ಲಾರಿಗೆ ನಿಜವಾದ ರಸ್ತೆ ದೂರ ಮತ್ತು ಚಾಲನಾ ಸಮಯ; ನಕ್ಷೆಯಲ್ಲಿ ರಸ್ತೆ ಮಾರ್ಗ", "हर ट्रक के लिए असली सड़क दूरी और ड्राइव का समय; नक्शे पर सड़क मार्ग"],
  nominatim: ["Place names from live location, anywhere in India; place search", "ಲೈವ್ ಸ್ಥಳದಿಂದ ಊರಿನ ಹೆಸರು, ಭಾರತದಲ್ಲೆಲ್ಲಾ; ಸ್ಥಳ ಹುಡುಕಾಟ",
    "लाइव लोकेशन से जगह का नाम, पूरे भारत में; जगह खोज"],
  india_post: ["PIN code check: post office, block, district and state", "ಪಿನ್ ಕೋಡ್ ಪರಿಶೀಲನೆ: ಅಂಚೆ ಕಚೇರಿ, ಬ್ಲಾಕ್, ಜಿಲ್ಲೆ, ರಾಜ್ಯ",
    "पिन कोड जाँच: डाकघर, ब्लॉक, ज़िला और राज्य"],
  digipin: ["India Post's DIGIPIN address code for every house and bag label (worked out offline)",
    "ಪ್ರತಿ ಮನೆ ಮತ್ತು ಚೀಲದ ಲೇಬಲ್‌ಗೆ ಅಂಚೆ ಇಲಾಖೆಯ DIGIPIN ವಿಳಾಸ ಕೋಡ್ (ಆಫ್‌ಲೈನ್)", "हर घर और थैले के लेबल के लिए डाक विभाग का DIGIPIN पता कोड (ऑफ़लाइन)"],
  razorpay_ifsc: ["Seller bank check: bank and branch for an IFSC, from RBI's list", "ಮಾರಾಟಗಾರರ ಬ್ಯಾಂಕ್ ಪರಿಶೀಲನೆ: IFSC ಗೆ ಬ್ಯಾಂಕ್ ಮತ್ತು ಶಾಖೆ, ಆರ್‌ಬಿಐ ಪಟ್ಟಿಯಿಂದ",
    "विक्रेता बैंक जाँच: IFSC के लिए बैंक और शाखा, आरबीआई सूची से"],
  open_food_facts: ["Barcode lookup for sellers: product name, brand and pack size", "ಮಾರಾಟಗಾರರಿಗೆ ಬಾರ್‌ಕೋಡ್ ಹುಡುಕಾಟ: ಉತ್ಪನ್ನದ ಹೆಸರು, ಬ್ರ್ಯಾಂಡ್, ಪ್ಯಾಕ್",
    "विक्रेताओं के लिए बारकोड खोज: उत्पाद का नाम, ब्रांड और पैक"],
  mymemory: ["English for problem reports written in Kannada or Hindi (when Sarvam is not set up)",
    "ಕನ್ನಡ ಅಥವಾ ಹಿಂದಿಯಲ್ಲಿ ಬರೆದ ದೂರುಗಳಿಗೆ ಇಂಗ್ಲಿಷ್ (Sarvam ಇಲ್ಲದಿದ್ದಾಗ)", "कन्नड़ या हिंदी में लिखी शिकायतों का अंग्रेज़ी (जब Sarvam न हो)"],
  osm_tiles: ["Map pictures for every map (OpenStreetMap through Leaflet)", "ಎಲ್ಲಾ ನಕ್ಷೆಗಳ ಚಿತ್ರಗಳು (Leaflet ಮೂಲಕ OpenStreetMap)",
    "हर नक्शे की तस्वीरें (Leaflet से OpenStreetMap)"],
  sarvam_speech: ["Speak instead of typing, and read-aloud, in Kannada, Hindi and English; translation", "ಟೈಪ್ ಬದಲು ಮಾತನಾಡಿ, ಓದಿ ಹೇಳುವುದು, ಕನ್ನಡ ಹಿಂದಿ ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ; ಅನುವಾದ",
    "टाइप की जगह बोलें, और पढ़कर सुनाना, कन्नड़, हिंदी और अंग्रेज़ी में; अनुवाद"],
  twilio: ["SMS and spoken phone calls in the person's language for keypad phones; sign-in codes",
    "ಕೀಪ್ಯಾಡ್ ಫೋನ್‌ಗಳಿಗೆ ವ್ಯಕ್ತಿಯ ಭಾಷೆಯಲ್ಲಿ SMS ಮತ್ತು ಮಾತನಾಡುವ ಕರೆ; ಸೈನ್-ಇನ್ ಕೋಡ್", "कीपैड फ़ोन के लिए व्यक्ति की भाषा में SMS और बोलती कॉल; साइन-इन कोड"],
  gemini: ["Helps the recovery agent read free-text problem reports (a rule always confirms its answer)",
    "ದೂರುಗಳನ್ನು ಓದಲು ರಿಕವರಿ ಏಜೆಂಟ್‌ಗೆ ಸಹಾಯ (ನಿಯಮ ಯಾವಾಗಲೂ ಉತ್ತರ ದೃಢೀಕರಿಸುತ್ತದೆ)", "रिकवरी एजेंट को शिकायतें पढ़ने में मदद (नियम हमेशा जवाब की पुष्टि करता है)"],
  turnstile: ["Bot check before a sign-in code is sent (stops SMS fraud)", "ಸೈನ್-ಇನ್ ಕೋಡ್ ಕಳುಹಿಸುವ ಮೊದಲು ಬಾಟ್ ಪರಿಶೀಲನೆ (SMS ವಂಚನೆ ತಡೆ)",
    "साइन-इन कोड भेजने से पहले बॉट जाँच (SMS धोखाधड़ी रोकती है)"],
  google_maps: ["Optional: Google maps and place names instead of OpenStreetMap", "ಐಚ್ಛಿಕ: OpenStreetMap ಬದಲು Google ನಕ್ಷೆ ಮತ್ತು ಸ್ಥಳದ ಹೆಸರು",
    "वैकल्पिक: OpenStreetMap की जगह Google नक्शे और जगह के नाम"],
});

type Svc = {
  id: string; provider: string; keyless: boolean; env: string[]; docs: string; ready: boolean; state: string; offline: boolean;
  calls: number; failures: number; last_ok_at: number | null; last_error_at: number | null; last_error: string; last_ms: number | null;
};

const ICONS: Record<string, any> = { ok: CheckCircle2, waiting: CircleDashed, error: TriangleAlert, down: XCircle, off: CircleSlash, disabled: CircleSlash };
const TONE: Record<string, string> = { ok: "text-success", waiting: "text-primary", error: "text-[#7a3d06]", down: "text-destructive",
  off: "text-muted-foreground", disabled: "text-muted-foreground" };

export function Integrations() {
  const t = useT(W);
  const { lang } = useLang();
  const [d, setD] = useState<any>(null);
  const [tests, setTests] = useState<Record<string, { ok: boolean; detail: string } | "busy">>({});
  // "last success 3 minutes ago" is counted on the server's clock, so a phone with a wrong clock still reads it right
  const skew = useRef(0);
  const load = useCallback(() => get("/api/admin/integrations").then((r) => {
    if (typeof r.now === "number") skew.current = r.now - Date.now() / 1000;
    setD(r);
  }).catch(() => {}), []);
  usePoll(load, 15000);
  const run = async (id: string) => {
    setTests((x) => ({ ...x, [id]: "busy" }));
    try {
      const r = await post(`/api/admin/integrations/${id}/test`);
      setTests((x) => ({ ...x, [id]: r }));
    } catch (e) {
      setTests((x) => ({ ...x, [id]: { ok: false, detail: explain(e, lang) } }));
      toast.error(explain(e, lang));
    } finally {
      load();
    }
  };
  const runAll = async () => {
    for (const s of (d?.services ?? []) as Svc[]) if (s.ready || s.keyless) await run(s.id);
  };
  if (!d) return <Spinner />;
  const ago = (ts: number | null) => {
    if (!ts) return "";
    const m = Math.max(0, Math.round((Date.now() / 1000 + skew.current - ts) / 60));
    return new Intl.RelativeTimeFormat(`${lang}-IN`, { numeric: "auto" }).format(-m, "minute");
  };
  return (
    <div className="space-y-4">
      <PageTitle sub={t("sub")} action={<Button variant="outline" onClick={runAll}><RefreshCw className="h-4 w-4" />{t("testAll")}</Button>}>
        {t("title")}
      </PageTitle>
      {!d.external_apis ? <Notice tone="warn">{t("off")}</Notice> : null}
      <div className="grid gap-3 lg:grid-cols-2">
        {(d.services as Svc[]).map((s) => {
          const Icon = ICONS[s.state] ?? CircleDashed;
          const res = tests[s.id];
          return (
            <Panel key={s.id} className="flex flex-col gap-2">
              <div className="flex items-start gap-3">
                <Icon className={cn("mt-0.5 h-6 w-6 shrink-0", TONE[s.state])} aria-hidden />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-x-2">
                    <h3 className="text-body-lg font-bold">{s.provider}</h3>
                    <span className={cn("text-small font-semibold", TONE[s.state])}>{t(`st_${s.state}` as keyof typeof W)}</span>
                  </div>
                  <p className="text-small">{t(s.id as keyof typeof W)}</p>
                  <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-small text-muted-foreground">
                    <span className="inline-flex items-center gap-1">{s.keyless ? <PlugZap className="h-3.5 w-3.5" /> : <KeyRound className="h-3.5 w-3.5" />}
                      {s.keyless ? t("keyless") : t("needsKey", { env: s.env.join(", ") })}</span>
                    {s.keyless && s.env.length ? <span>{t("settings", { env: s.env.join(", ") })}</span> : null}
                    {!s.offline ? <span className="num">{t(s.calls === 1 ? "stats1" : "stats", { c: s.calls, f: s.failures, ms: s.last_ms != null ? ` · ${s.last_ms} ms` : "" })}</span> : null}
                    {s.last_ok_at ? <span>{t("lastOk", { t: ago(s.last_ok_at) })}</span> : null}
                    <a href={s.docs} target="_blank" rel="noreferrer" className="inline-flex min-h-6 items-center gap-0.5 py-0.5 underline">{t("docs")}<ExternalLink className="h-3 w-3" /></a>
                  </p>
                  {s.last_error && s.state !== "ok" ? <p className="mt-1 break-words text-small text-[#7a3d06]">{s.last_error}</p> : null}
                </div>
                <Button size="sm" variant="outline" disabled={res === "busy" || (!s.ready && !s.keyless)} onClick={() => run(s.id)}>
                  {res === "busy" ? <Spinner /> : null}{t("test")}
                </Button>
              </div>
              {res && res !== "busy" ? (
                <div className={cn("rounded px-3 py-2 text-small", res.ok ? "bg-success-soft text-success" : "bg-danger-soft text-destructive")}>
                  <b>{res.ok ? t("passed") : t("failed")}:</b> {res.detail}
                </div>
              ) : null}
            </Panel>
          );
        })}
      </div>
      <p className="text-small text-muted-foreground">{t("ua", { ua: d.user_agent })}</p>
    </div>
  );
}
