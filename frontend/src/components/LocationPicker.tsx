/** Choose a delivery place: live location (with permission), or a place search, then house and landmark details. */
import { Check, Crosshair, Hash, MapPin, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { Field, Notice, Spinner } from "@/components/common";
import { MapView } from "@/components/MapView";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/misc";
import { get } from "@/lib/api";
import { explain } from "@/lib/auth";
import { digipin, spaced } from "@/lib/digipin";
import { GeoError, locate, placeFor, searchPlaces, type Found, type Place } from "@/lib/geo";
import { dict, useLang, useT } from "@/lib/i18n";

export type PlaceValue = {
  lat: number; lng: number; accuracy?: number; place_name: string; address_line: string; landmark: string; pincode: string;
};

const W = dict({
  useMine: ["Use my current location", "ನನ್ನ ಈಗಿನ ಸ್ಥಳ ಬಳಸಿ", "मेरी अभी की जगह इस्तेमाल करें"],
  useHere: ["Use this phone's location (stand at their house)", "ಈ ಫೋನ್‌ನ ಸ್ಥಳ ಬಳಸಿ (ಅವರ ಮನೆಯ ಬಳಿ ನಿಂತು)",
    "इस फ़ोन की जगह इस्तेमाल करें (उनके घर पर खड़े होकर)"],
  locating: ["Finding where you are…", "ನೀವು ಎಲ್ಲಿದ್ದೀರಿ ಎಂದು ಹುಡುಕುತ್ತಿದೆ…", "आप कहाँ हैं, ढूँढ रहे हैं…"],
  denied: ["Location permission was refused. Allow location for this site in your browser, or search for your place below.",
    "ಸ್ಥಳದ ಅನುಮತಿ ನಿರಾಕರಿಸಲಾಗಿದೆ. ಬ್ರೌಸರ್‌ನಲ್ಲಿ ಈ ಸೈಟ್‌ಗೆ ಸ್ಥಳ ಅನುಮತಿಸಿ, ಅಥವಾ ಕೆಳಗೆ ನಿಮ್ಮ ಊರನ್ನು ಹುಡುಕಿ.",
    "लोकेशन की अनुमति नहीं मिली. ब्राउज़र में इस साइट को लोकेशन की अनुमति दें, या नीचे अपनी जगह खोजें."],
  insecure: ["Live location works only on a secure site (https) or on this computer (localhost). Search for your place below.",
    "ಲೈವ್ ಸ್ಥಳ ಸುರಕ್ಷಿತ ಸೈಟ್ (https) ಅಥವಾ localhost ನಲ್ಲಿ ಮಾತ್ರ. ಕೆಳಗೆ ನಿಮ್ಮ ಊರನ್ನು ಹುಡುಕಿ.",
    "लाइव लोकेशन केवल सुरक्षित साइट (https) या localhost पर चलती है. नीचे अपनी जगह खोजें."],
  failed: ["Could not find your location. Turn on location (GPS) and try again, or search below.",
    "ನಿಮ್ಮ ಸ್ಥಳ ಸಿಗಲಿಲ್ಲ. ಸ್ಥಳ (GPS) ಆನ್ ಮಾಡಿ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ, ಅಥವಾ ಕೆಳಗೆ ಹುಡುಕಿ.",
    "आपकी लोकेशन नहीं मिली. लोकेशन (GPS) चालू करके फिर कोशिश करें, या नीचे खोजें."],
  or: ["or", "ಅಥವಾ", "या"],
  searchLabel: ["Search a village, town, area or DIGIPIN", "ಊರು, ಪಟ್ಟಣ, ಪ್ರದೇಶ ಅಥವಾ DIGIPIN ಹುಡುಕಿ", "गाँव, कस्बा, इलाका या DIGIPIN खोजें"],
  digipin: ["DIGIPIN (India Post address code)", "DIGIPIN (ಅಂಚೆ ಇಲಾಖೆಯ ವಿಳಾಸ ಕೋಡ್)", "DIGIPIN (डाक विभाग का पता कोड)"],
  digipinHint: ["Exact to about 4 metres. A delivery person can find this door even without a street name.",
    "ಸುಮಾರು 4 ಮೀಟರ್ ನಿಖರ. ಬೀದಿ ಹೆಸರಿಲ್ಲದಿದ್ದರೂ ಡೆಲಿವರಿ ಮಾಡುವವರು ಈ ಬಾಗಿಲು ಹುಡುಕಬಹುದು.",
    "लगभग 4 मीटर तक सटीक. गली का नाम न हो तब भी डिलीवरी वाला यह दरवाज़ा ढूँढ सकता है."],
  pinFound: ["{po} post office · {block} · {district}, {state}", "{po} ಅಂಚೆ ಕಚೇರಿ · {block} · {district}, {state}",
    "{po} डाकघर · {block} · {district}, {state}"],
  pinUnknown: ["India Post has no record of this PIN code. Please check it.", "ಈ ಪಿನ್ ಕೋಡ್ ಅಂಚೆ ಇಲಾಖೆಯ ದಾಖಲೆಯಲ್ಲಿ ಇಲ್ಲ. ಪರಿಶೀಲಿಸಿ.",
    "डाक विभाग के रिकॉर्ड में यह पिन कोड नहीं है. कृपया जाँचें."],
  noResults: ["No places found. Check the spelling, or use your live location.", "ಯಾವ ಸ್ಥಳವೂ ಸಿಗಲಿಲ್ಲ. ಕಾಗುಣಿತ ನೋಡಿ, ಅಥವಾ ಲೈವ್ ಸ್ಥಳ ಬಳಸಿ.",
    "कोई जगह नहीं मिली. वर्तनी देखें, या लाइव लोकेशन इस्तेमाल करें."],
  placeName: ["Name of the place", "ಸ್ಥಳದ ಹೆಸರು", "जगह का नाम"],
  placeHint: ["Correct it if the name is not right", "ಹೆಸರು ಸರಿಯಿಲ್ಲದಿದ್ದರೆ ತಿದ್ದಿ", "नाम सही न हो तो ठीक करें"],
  house: ["House number and street", "ಮನೆ ಸಂಖ್ಯೆ ಮತ್ತು ಬೀದಿ", "मकान नंबर और गली"],
  landmark: ["Landmark (near the temple, the school…)", "ಹೆಗ್ಗುರುತು (ದೇವಸ್ಥಾನ, ಶಾಲೆಯ ಬಳಿ…)", "पहचान (मंदिर, स्कूल के पास…)"],
  pincode: ["PIN code", "ಪಿನ್ ಕೋಡ್", "पिन कोड"],
  served: ["GramPool delivers here", "GramPool ಇಲ್ಲಿಗೆ ತಲುಪಿಸುತ್ತದೆ", "GramPool यहाँ डिलीवरी करता है"],
  notServed: ["No GramPool hub near here yet. You can still sign up: we will tell you when one opens.",
    "ಇಲ್ಲಿ ಹತ್ತಿರ ಇನ್ನೂ GramPool ಹಬ್ ಇಲ್ಲ. ನೀವು ಸೇರಬಹುದು: ಹಬ್ ತೆರೆದಾಗ ತಿಳಿಸುತ್ತೇವೆ.",
    "यहाँ पास में अभी GramPool हब नहीं है. आप जुड़ सकते हैं: हब खुलने पर बताएँगे."],
  accuracy: ["Accurate to about {m} m", "ಸುಮಾರು {m} ಮೀ ನಿಖರತೆ", "लगभग {m} मी तक सटीक"],
  chosen: ["Delivery place", "ಡೆಲಿವರಿ ಸ್ಥಳ", "डिलीवरी की जगह"],
  chosenHub: ["Hub location", "ಹಬ್ ಸ್ಥಳ", "हब की जगह"],
  useDevice: ["Use this device's location", "ಈ ಸಾಧನದ ಸ್ಥಳ ಬಳಸಿ", "इस डिवाइस की जगह इस्तेमाल करें"],
});

/** kind="hub" picks a hub's site for the admin: no delivery check and no house details. */
export function LocationPicker({ value, onChange, forOther = false, showMap = true, kind = "home" }: {
  value: PlaceValue | null; onChange: (v: PlaceValue) => void; forOther?: boolean; showMap?: boolean; kind?: "home" | "hub";
}) {
  const t = useT(W);
  const { lang } = useLang();
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string>("");
  const [info, setInfo] = useState<Place | null>(null);
  const [q, setQ] = useState("");
  const [results, setResults] = useState<Found[] | null>(null);
  const [searching, setSearching] = useState(false);
  const [pinInfo, setPinInfo] = useState<any>(null);
  const pin = value?.pincode ?? "";

  // India Post: who delivers to this PIN code (checked as soon as six digits are typed)
  useEffect(() => {
    setPinInfo(null);
    if (!/^[1-9]\d{5}$/.test(pin) || kind !== "home") return;
    let dead = false;
    const id = window.setTimeout(() => {
      get(`/api/geo/pincode/${pin}`).then((r) => { if (!dead) setPinInfo(r); }).catch(() => {});
    }, 350);
    return () => { dead = true; window.clearTimeout(id); };
  }, [pin, kind]);

  const setPoint = async (lat: number, lng: number, accuracy?: number, name?: string) => {
    const base: PlaceValue = { lat, lng, accuracy, place_name: name ?? value?.place_name ?? "", address_line: value?.address_line ?? "",
      landmark: value?.landmark ?? "", pincode: value?.pincode ?? "" };
    onChange(base);
    try {
      const p = await placeFor({ lat, lng });
      setInfo(p);
      onChange({ ...base, place_name: name ?? (p.found ? p.place_name ?? "" : base.place_name || p.coords),
        pincode: base.pincode || p.pincode || "" });
    } catch (e) {
      setProblem(explain(e, lang));
    }
  };

  const useLive = async () => {
    setBusy(true);
    setProblem("");
    try {
      const p = await locate();
      await setPoint(p.lat, p.lng, p.accuracy);
    } catch (e) {
      const code = e instanceof GeoError ? e.code : "unavailable";
      setProblem(code === "denied" ? t("denied") : code === "insecure" ? t("insecure") : t("failed"));
    } finally {
      setBusy(false);
    }
  };

  const doSearch = async () => {
    setSearching(true);
    try {
      setResults(await searchPlaces(q));
    } catch (e) {
      setProblem(explain(e, lang));
      setResults([]);
    } finally {
      setSearching(false);
    }
  };

  return (
    <div className="space-y-4">
      <Button type="button" size="xl" className="w-full" onClick={useLive} disabled={busy}>
        {busy ? <Spinner className="text-white" /> : <Crosshair className="h-5 w-5" />}
        {busy ? t("locating") : forOther ? t("useHere") : kind === "hub" ? t("useDevice") : t("useMine")}
      </Button>
      {problem ? <Notice tone="warn">{problem}</Notice> : null}
      <div className="flex items-center gap-3 text-small text-muted-foreground">
        <div className="h-px flex-1 bg-border" />
        {t("or")}
        <div className="h-px flex-1 bg-border" />
      </div>
      {/* not a <form>: this picker sits inside other forms, and Enter here must search, not submit them */}
      <div className="flex gap-2" role="search">
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("searchLabel")} aria-label={t("searchLabel")}
               onKeyDown={(e) => {
                 if (e.key !== "Enter") return;
                 e.preventDefault();
                 e.stopPropagation();
                 if (q.trim().length >= 3 && !searching) doSearch();
               }} />
        <Button type="button" variant="secondary" size="lg" disabled={q.trim().length < 3 || searching} aria-label={t("searchLabel")}
                onClick={doSearch}>
          {searching ? <Spinner /> : <Search className="h-5 w-5" />}
        </Button>
      </div>
      {results ? (
        results.length ? (
          <ul className="divide-y rounded-md border">
            {results.map((r, i) => (
              <li key={i}>
                <button type="button" className="flex w-full items-start gap-2 px-3 py-2.5 text-left hover:bg-surface"
                        onClick={() => { setResults(null); setPoint(r.lat, r.lng, undefined, r.place_name); }}>
                  <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
                  <span>{r.place_name}</span>
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-small text-muted-foreground">{t("noResults")}</p>
        )
      ) : null}

      {value ? (
        <div className="space-y-3 rounded-md border p-3">
          <div className="flex items-center gap-2 font-semibold">
            <Check className="h-5 w-5 text-success" /> {kind === "hub" ? t("chosenHub") : t("chosen")}
          </div>
          {showMap ? (
            <MapView height={200} fitKey={`${value.lat.toFixed(4)},${value.lng.toFixed(4)}`}
                     markers={[{ id: "pin", lat: value.lat, lng: value.lng, kind: "home", color: "#c0392b", title: value.place_name }]}
                     onPick={(p) => setPoint(p.lat, p.lng)} />
          ) : null}
          {value.accuracy ? <p className="text-small text-muted-foreground">{t("accuracy", { m: value.accuracy })}</p> : null}
          {kind === "home" && digipin(value.lat, value.lng) ? (
            <div className="flex items-start gap-2 rounded bg-surface px-3 py-2">
              <Hash className="mt-1 h-4 w-4 shrink-0 text-primary" aria-hidden />
              <div>
                <div className="text-small font-semibold text-muted-foreground">{t("digipin")}</div>
                <div className="text-body-lg font-bold tracking-wider num" aria-label={digipin(value.lat, value.lng)}>{spaced(digipin(value.lat, value.lng))}</div>
                <div className="text-small text-muted-foreground">{t("digipinHint")}</div>
              </div>
            </div>
          ) : null}
          {info && kind === "home" ? <Notice tone={info.served ? "ok" : "warn"}>{info.served ? t("served") : t("notServed")}</Notice> : null}
          <Field label={t("placeName")} hint={t("placeHint")}>
            <Input value={value.place_name} onChange={(e) => onChange({ ...value, place_name: e.target.value })} maxLength={200} />
          </Field>
          {kind === "home" ? (
          <>
          <Field label={t("house")}>
            <Input value={value.address_line} onChange={(e) => onChange({ ...value, address_line: e.target.value })} maxLength={200} />
          </Field>
          <div className="grid grid-cols-[1fr_8rem] gap-2">
            <Field label={t("landmark")}>
              <Input value={value.landmark} onChange={(e) => onChange({ ...value, landmark: e.target.value })} maxLength={120} />
            </Field>
            <Field label={t("pincode")}>
              <Input value={value.pincode} inputMode="numeric" maxLength={6}
                     onChange={(e) => onChange({ ...value, pincode: e.target.value.replace(/\D/g, "").slice(0, 6) })} />
            </Field>
          </div>
          {pinInfo?.found === true ? (
            <p className="flex items-center gap-1.5 text-small text-success"><Check className="h-4 w-4" />
              {t("pinFound", { po: pinInfo.offices?.[0]?.name ?? "", block: pinInfo.offices?.[0]?.block || "—", district: pinInfo.district, state: pinInfo.state })}</p>
          ) : pinInfo?.found === false && pinInfo.reason === "unknown" ? <Notice tone="warn">{t("pinUnknown")}</Notice> : null}
          </>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
