/** The signed-in account, the site's settings and the chosen language, for every screen. */
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { ApiError, get, patch, post, session, setApiLang, whenSignedOut } from "@/lib/api";
import { setFormatLang } from "@/lib/format";
import { C, LangContext, pick, type Lang } from "@/lib/i18n";

export type Role = "buyer" | "helper" | "seller" | "hub" | "admin";
export const HOME: Record<Role, string> = { buyer: "/buyer", helper: "/helper", seller: "/seller", hub: "/hub", admin: "/admin" };
export type Me = {
  id: string; phone: string; role: Role; name: string; language: Lang; notify_sms: boolean; hub_id: string | null;
  needs: string[]; seller?: { id: string; name: string; state: string } | null; hub?: { id: string; name: string; place_name: string } | null;
};
export type Config = {
  dev_otp: boolean; maps_key: string; demo_tools: boolean; speech: { server_stt: boolean; server_tts: boolean };
  payments: { mode: string }; sms: string; version: string; turnstile_site_key?: string; external_apis?: boolean;
};

type Auth = {
  me: Me | null; ready: boolean; config: Config | null; signedIn: (me: Me) => void; signOut: (everywhere?: boolean) => Promise<void>;
  refresh: () => Promise<Me | null>;
  /** Signed in on this phone, but the site cannot be reached just now (no internet, or the server is down). */
  unreachable: boolean;
};

const AuthContext = createContext<Auth>({} as Auth);
const LANG_KEY = "gp.lang";

function storedLang(): Lang {
  try {
    const v = localStorage.getItem(LANG_KEY);
    if (v === "kn" || v === "hi" || v === "en") return v;
  } catch {
    /* ignore */
  }
  const nav = (navigator.language || "").toLowerCase();
  return nav.startsWith("kn") ? "kn" : nav.startsWith("hi") ? "hi" : "en";
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [ready, setReady] = useState(false);
  const [config, setConfig] = useState<Config | null>(null);
  const [unreachable, setUnreachable] = useState(false);
  const [lang, setLangState] = useState<Lang>(storedLang);

  /** Use a language; remember it only when the person (or their account) chose it, so a first visit still starts
   *  with the language question on the front page. */
  const applyLang = useCallback((l: Lang, remember = true) => {
    setLangState(l);
    setApiLang(l);
    setFormatLang(l);
    document.documentElement.lang = l;
    if (!remember) return;
    try {
      localStorage.setItem(LANG_KEY, l);
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => {
    applyLang(lang, false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const refresh = useCallback(async () => {
    if (!session.likely()) {
      setMe(null);
      return null;
    }
    try {
      const m = await get<Me>("/api/me");
      session.mark(true);
      setMe(m);
      setUnreachable(false);
      if (m.language && m.language !== lang) applyLang(m.language);
      return m;
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) {
        setMe(null);
        setUnreachable(false);
      } else if (session.likely()) {
        setUnreachable(true);                 // keep the person signed in; say why nothing opens, and try again
      }
      return null;
    }
  }, [applyLang, lang]);

  // while the site cannot be reached, try again when the phone comes back online, and every 15 seconds
  useEffect(() => {
    if (!unreachable) return;
    const again = () => { void refresh(); };
    window.addEventListener("online", again);
    const id = setInterval(again, 15000);
    return () => {
      window.removeEventListener("online", again);
      clearInterval(id);
    };
  }, [unreachable, refresh]);

  useEffect(() => {
    whenSignedOut(() => setMe(null));
    Promise.all([get<Config>("/api/config").then(setConfig).catch(() => setConfig(null)), refresh()]).finally(() =>
      setReady(true),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const setLang = useCallback(
    (l: Lang) => {
      applyLang(l);
      if (session.likely()) patch("/api/me", { language: l }).then(setMe).catch(() => {});
    },
    [applyLang],
  );

  const value = useMemo<Auth>(
    () => ({
      me, ready, config,
      signedIn: (m) => {
        session.mark(true);
        setMe(m);
        if (m.language) applyLang(m.language);         // show the account's language straight away, not after a reload
      },
      signOut: async (everywhere = false) => {
        try {
          await post(everywhere ? "/api/auth/sign-out-everywhere" : "/api/auth/sign-out");
        } catch {
          /* already gone */
        }
        session.mark(false);
        setMe(null);
      },
      refresh,
      unreachable,
    }),
    [me, ready, config, refresh, applyLang, unreachable],
  );

  return (
    <LangContext.Provider value={{ lang, setLang }}>
      <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
    </LangContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}

/** Server refusals in the person's language. Unknown messages are shown as the server wrote them. */
const KNOWN: [RegExp, readonly [string, string, string]][] = [
  [/^offline$/, C.offline],
  [/^Enter a 10-digit mobile number/, ["Enter a 10-digit mobile number", "10 ಅಂಕಿಯ ಮೊಬೈಲ್ ಸಂಖ್ಯೆ ಹಾಕಿ", "10 अंकों का मोबाइल नंबर डालें"]],
  [/^Wrong code\. (\d+)/, ["Wrong code. {n} tries left.", "ತಪ್ಪು ಕೋಡ್. ಇನ್ನೂ {n} ಪ್ರಯತ್ನ ಉಳಿದಿದೆ.", "गलत कोड. {n} कोशिश बाकी."]],
  [/^This code has expired/, ["This code has expired. Ask for a new one.", "ಈ ಕೋಡ್ ಅವಧಿ ಮುಗಿದಿದೆ. ಹೊಸದನ್ನು ಕೇಳಿ.", "कोड की समय-सीमा खत्म. नया कोड मँगाएँ."]],
  [/^Too many wrong codes/, ["Too many wrong codes. Ask for a new one.", "ತುಂಬಾ ತಪ್ಪು ಕೋಡ್‌ಗಳು. ಹೊಸದನ್ನು ಕೇಳಿ.", "बहुत ज़्यादा गलत कोड. नया कोड मँगाएँ."]],
  [/^Too many codes/, ["Too many codes for this number. Please wait 15 minutes.", "ಈ ಸಂಖ್ಯೆಗೆ ತುಂಬಾ ಕೋಡ್‌ಗಳು. 15 ನಿಮಿಷ ಕಾಯಿರಿ.", "इस नंबर पर बहुत कोड गए. 15 मिनट रुकें."]],
  [/^This number is registered as (.+)\.$/, ["This number is registered as {x}. Choose that, or use another number.",
    "ಈ ಸಂಖ್ಯೆ {x} ಆಗಿ ನೋಂದಾಯಿಸಲಾಗಿದೆ. ಅದನ್ನು ಆರಿಸಿ ಅಥವಾ ಬೇರೆ ಸಂಖ್ಯೆ ಬಳಸಿ.", "यह नंबर {x} के रूप में दर्ज है. वही चुनें या दूसरा नंबर डालें."]],
  [/^This number has not been added as/, ["This number has not been added for this role. Ask your GramPool admin to add it.",
    "ಈ ಪಾತ್ರಕ್ಕೆ ಈ ಸಂಖ್ಯೆ ಸೇರಿಸಿಲ್ಲ. ನಿಮ್ಮ GramPool ನಿರ್ವಾಹಕರನ್ನು ಕೇಳಿ.", "इस भूमिका के लिए यह नंबर जोड़ा नहीं गया है. अपने GramPool एडमिन से कहें."]],
  [/^GramPool delivers in India only/, ["GramPool delivers in India only.", "GramPool ಭಾರತದಲ್ಲಿ ಮಾತ್ರ ತಲುಪಿಸುತ್ತದೆ.", "GramPool केवल भारत में डिलीवरी करता है."]],
  [/^GramPool does not deliver to this address yet/, ["GramPool does not deliver here yet. We will tell you when a hub opens nearby.",
    "GramPool ಇನ್ನೂ ಇಲ್ಲಿಗೆ ತಲುಪಿಸುವುದಿಲ್ಲ. ಹತ್ತಿರ ಹಬ್ ತೆರೆದಾಗ ತಿಳಿಸುತ್ತೇವೆ.", "GramPool अभी यहाँ डिलीवरी नहीं करता. पास में हब खुलने पर बताएँगे."]],
  [/cart is empty/i, ["Your cart is empty", "ನಿಮ್ಮ ಬುಟ್ಟಿ ಖಾಲಿ ಇದೆ", "आपकी टोकरी खाली है"]],
  [/^This product cannot be ordered yet/, ["This product cannot be ordered yet: no seller's price is below the village price.",
    "ಇದನ್ನು ಇನ್ನೂ ಆರ್ಡರ್ ಮಾಡಲಾಗದು: ಯಾವ ಮಾರಾಟಗಾರರ ಬೆಲೆಯೂ ಊರ ಬೆಲೆಗಿಂತ ಕಡಿಮೆ ಇಲ್ಲ.", "अभी ऑर्डर नहीं हो सकता: किसी विक्रेता की कीमत गाँव से कम नहीं है."]],
  [/^Some products/, ["Some products cannot be ordered right now. Remove them and try again.",
    "ಕೆಲವು ಸಾಮಾನುಗಳನ್ನು ಈಗ ಆರ್ಡರ್ ಮಾಡಲಾಗದು. ತೆಗೆದು ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.", "कुछ सामान अभी ऑर्डर नहीं हो सकते. उन्हें हटाकर फिर कोशिश करें."]],
  [/^A truck is already confirmed/, ["A truck is already confirmed for this order: it can no longer be withdrawn.",
    "ಈ ಆರ್ಡರ್‌ಗೆ ಲಾರಿ ಖಚಿತವಾಗಿದೆ: ಈಗ ಹಿಂಪಡೆಯಲಾಗದು.", "इस ऑर्डर के लिए ट्रक पक्का हो चुका है: अब वापस नहीं ले सकते."]],
  [/^Choose between 1 and 99/, ["Choose between 1 and 99", "1 ರಿಂದ 99 ರ ಒಳಗೆ ಆರಿಸಿ", "1 से 99 के बीच चुनें"]],
  [/^Please sign in again/, ["Please sign in again", "ದಯವಿಟ್ಟು ಮತ್ತೆ ಒಳಗೆ ಬನ್ನಿ", "कृपया फिर से साइन इन करें"]],
  [/^Give the name/, ["Give the name of the person this delivery is for", "ಯಾರಿಗೆ ಡೆಲಿವರಿ ಎಂದು ಹೆಸರು ಕೊಡಿ", "जिसके लिए डिलीवरी है उसका नाम दें"]],
  [/^Share your location/, ["Share your location or choose your place so we know where to deliver",
    "ಎಲ್ಲಿಗೆ ತಲುಪಿಸಬೇಕು ಎಂದು ತಿಳಿಯಲು ನಿಮ್ಮ ಸ್ಥಳ ಹಂಚಿಕೊಳ್ಳಿ ಅಥವಾ ಆರಿಸಿ", "डिलीवरी की जगह के लिए अपनी लोकेशन दें या जगह चुनें"]],
  [/^This bag is not out for delivery/, ["This bag is not out for delivery yet", "ಈ ಚೀಲ ಇನ್ನೂ ಡೆಲಿವರಿಗೆ ಹೊರಟಿಲ್ಲ", "यह थैला अभी डिलीवरी के लिए नहीं निकला"]],
  [/^Problems must be reported within 2 days/, ["Problems must be reported within 2 days of delivery",
    "ತೊಂದರೆಯನ್ನು ಡೆಲಿವರಿಯ 2 ದಿನಗಳ ಒಳಗೆ ತಿಳಿಸಬೇಕು", "समस्या डिलीवरी के 2 दिन के भीतर बतानी होती है"]],
  [/^A truck is already planned for/, ["A truck is already planned for this address. Change it after delivery.",
    "ಈ ವಿಳಾಸಕ್ಕೆ ಈಗಾಗಲೇ ಲಾರಿ ನಿಗದಿಯಾಗಿದೆ. ಡೆಲಿವರಿ ನಂತರ ಬದಲಿಸಿ.", "इस पते के लिए ट्रक तय है. डिलीवरी के बाद बदलें."]],
  [/^This payment link has been used/, ["This payment link has been used or has expired", "ಈ ಪಾವತಿ ಲಿಂಕ್ ಬಳಸಲಾಗಿದೆ ಅಥವಾ ಅವಧಿ ಮುಗಿದಿದೆ",
    "यह भुगतान लिंक इस्तेमाल हो चुका है या खत्म हो गया है"]],
  [/^Something went wrong on our side/, C.error],
  // hub work
  [/^Your account is not linked to a hub yet/, ["Your account is not linked to a hub yet. Ask your GramPool admin.",
    "ನಿಮ್ಮ ಖಾತೆ ಇನ್ನೂ ಯಾವುದೇ ಹಬ್‌ಗೆ ಜೋಡಣೆಯಾಗಿಲ್ಲ. ನಿಮ್ಮ GramPool ನಿರ್ವಾಹಕರನ್ನು ಕೇಳಿ.", "आपका खाता अभी किसी हब से नहीं जुड़ा है. अपने GramPool एडमिन से कहें."]],
  [/^Weight is ([\d,]+) g but ([\d,]+) g was expected/, ["The scale shows {x} g but {y} g was expected. Check the bag, or pack it anyway.",
    "ತಕ್ಕಡಿ {x} ಗ್ರಾಂ ತೋರಿಸುತ್ತದೆ, ಆದರೆ {y} ಗ್ರಾಂ ಇರಬೇಕಿತ್ತು. ಚೀಲ ಪರಿಶೀಲಿಸಿ, ಅಥವಾ ಹಾಗೆಯೇ ಪ್ಯಾಕ್ ಮಾಡಿ.",
    "तराज़ू {x} ग्राम दिखा रहा है, पर {y} ग्राम होना चाहिए था. थैला जाँचें, या फिर भी पैक करें."]],
  [/^Wrong code\. Ask the household/, ["Wrong code. Ask the household for the 4-digit code from their SMS or app.",
    "ತಪ್ಪು ಕೋಡ್. ಮನೆಯವರ SMS ಅಥವಾ ಆ್ಯಪ್‌ನಲ್ಲಿರುವ 4 ಅಂಕಿಯ ಕೋಡ್ ಕೇಳಿ.", "गलत कोड. घर वालों से उनके SMS या ऐप वाला 4 अंकों का कोड पूछें."]],
  [/^Seal the bag before loading it/, ["Seal the bag before loading it", "ಲೋಡ್ ಮಾಡುವ ಮೊದಲು ಚೀಲ ಸೀಲ್ ಮಾಡಿ", "लोड करने से पहले थैला सील करें"]],
  [/^Load every bag first/, ["Load every bag first", "ಮೊದಲು ಎಲ್ಲಾ ಚೀಲಗಳನ್ನು ಲೋಡ್ ಮಾಡಿ", "पहले हर थैला लोड करें"]],
  [/^Goods for this truck have not all arrived yet/, ["Goods for this truck have not all arrived yet", "ಈ ಲಾರಿಯ ಎಲ್ಲಾ ಸರಕು ಇನ್ನೂ ಬಂದಿಲ್ಲ",
    "इस ट्रक का सारा माल अभी नहीं आया"]],
  [/^Enter the seal number/, ["Enter the seal number", "ಸೀಲ್ ಸಂಖ್ಯೆ ಹಾಕಿ", "सील नंबर डालें"]],
  [/^Enter the weight in grams/, ["Enter the weight in grams", "ತೂಕವನ್ನು ಗ್ರಾಂನಲ್ಲಿ ಹಾಕಿ", "वज़न ग्राम में डालें"]],
  [/^Already checked in/, ["Already checked in", "ಈಗಾಗಲೇ ಪರಿಶೀಲಿಸಲಾಗಿದೆ", "पहले ही जाँच हो चुकी है"]],
  [/^This bag is already on the truck/, ["This bag is already on the truck", "ಈ ಚೀಲ ಈಗಾಗಲೇ ಲಾರಿಯಲ್ಲಿದೆ", "यह थैला पहले से ट्रक पर है"]],
  [/^That truck is not free/, ["That truck is not free", "ಆ ಲಾರಿ ಖಾಲಿ ಇಲ್ಲ", "वह ट्रक खाली नहीं है"]],
  [/^No group has reached the delivery threshold/, ["No group has reached the delivery amount yet", "ಯಾವ ಗುಂಪೂ ಇನ್ನೂ ಡೆಲಿವರಿ ಮೊತ್ತ ತಲುಪಿಲ್ಲ",
    "अभी कोई समूह डिलीवरी की रकम तक नहीं पहुँचा"]],
  [/^Add a truck for this hub first/, ["Add a truck for this hub first", "ಮೊದಲು ಈ ಹಬ್‌ಗೆ ಒಂದು ಲಾರಿ ಸೇರಿಸಿ", "पहले इस हब के लिए एक ट्रक जोड़ें"]],
  [/^Ready groups have ([\d,.]+) kg paid; a truck needs ([\d,.]+) kg/, ["Ready groups have {x} kg paid; a truck needs {y} kg.",
    "ಸಿದ್ಧ ಗುಂಪುಗಳಲ್ಲಿ {x} ಕೆಜಿ ಪಾವತಿಯಾಗಿದೆ; ಲಾರಿಗೆ {y} ಕೆಜಿ ಬೇಕು.", "तैयार समूहों में {x} किलो का भुगतान हुआ है; ट्रक को {y} किलो चाहिए."]],
  [/^Nothing free to return/, ["Nothing free to send back", "ವಾಪಸ್ ಕಳುಹಿಸಲು ಉಳಿದ ದಾಸ್ತಾನು ಇಲ್ಲ", "वापस भेजने के लिए कुछ बचा नहीं"]],
  [/^Give whole numbers/, ["Give whole numbers", "ಪೂರ್ಣ ಸಂಖ್ಯೆಗಳನ್ನು ಕೊಡಿ", "पूरे अंक दें"]],
  [/^Counts for .+ (add up to more|must add up)/, ["The counts add up to more than were sent", "ಎಣಿಕೆ ಕಳುಹಿಸಿದ್ದಕ್ಕಿಂತ ಹೆಚ್ಚಾಗಿದೆ",
    "गिनती भेजे गए माल से ज़्यादा है"]],
  // sellers
  [/^Your account must be approved before you send stock/, ["Your account must be approved before you send stock",
    "ದಾಸ್ತಾನು ಕಳುಹಿಸುವ ಮೊದಲು ನಿಮ್ಮ ಖಾತೆ ಅನುಮೋದನೆ ಆಗಬೇಕು", "स्टॉक भेजने से पहले आपका खाता स्वीकृत होना चाहिए"]],
  [/^Only live listings set to/, ["Only live products set to “stock at the hub” can be sent", "“ಹಬ್‌ನಲ್ಲಿ ದಾಸ್ತಾನು” ಎಂದಿರುವ ಲೈವ್ ಉತ್ಪನ್ನಗಳನ್ನು ಮಾತ್ರ ಕಳುಹಿಸಬಹುದು",
    "केवल “हब पर स्टॉक” वाले लाइव उत्पाद भेजे जा सकते हैं"]],
  [/^Choose a hub/, ["Choose a hub", "ಹಬ್ ಆರಿಸಿ", "हब चुनें"]],
  [/^Too high: households would pay more than the village shop\. Your Tier-1 price can be at most (₹[\d,.]+?)\.?$/,
    ["Too high: households would pay more than at the village shop. Your Tier 1 price can be at most {x}.",
      "ತುಂಬಾ ಹೆಚ್ಚು: ಮನೆಗಳು ಊರ ಅಂಗಡಿಗಿಂತ ಹೆಚ್ಚು ಕೊಡಬೇಕಾಗುತ್ತದೆ. ನಿಮ್ಮ ಹಂತ 1 ಬೆಲೆ ಹೆಚ್ಚೆಂದರೆ {x}.",
      "बहुत ज़्यादा: घरों को गाँव की दुकान से ज़्यादा देना पड़ेगा. आपकी स्तर 1 कीमत ज़्यादा से ज़्यादा {x} हो सकती है."]],
  [/^Prices for bigger trucks must be/, ["Prices for bigger trucks must be the same as Tier 1 or lower", "ದೊಡ್ಡ ಲಾರಿಯ ಬೆಲೆ ಹಂತ 1 ರಷ್ಟೇ ಅಥವಾ ಕಡಿಮೆ ಇರಬೇಕು",
    "बड़े ट्रक की कीमत स्तर 1 जितनी या कम होनी चाहिए"]],
  [/^Fruits and vegetables are bought fresh/, ["Fruits and vegetables are bought fresh for each truck: they cannot be stocked at the hub",
    "ಹಣ್ಣು ತರಕಾರಿಗಳನ್ನು ಪ್ರತಿ ಲಾರಿಗೆ ತಾಜಾ ಖರೀದಿಸಲಾಗುತ್ತದೆ: ಹಬ್‌ನಲ್ಲಿ ದಾಸ್ತಾನು ಇಡಲಾಗದು", "फल-सब्ज़ी हर ट्रक के लिए ताज़ा खरीदी जाती हैं: हब पर स्टॉक नहीं रखी जा सकतीं"]],
  [/^GSTIN should be 15 characters/, ["GSTIN has 15 characters, like 29ABCDE1234F1ZW", "GSTIN ನಲ್ಲಿ 15 ಅಕ್ಷರಗಳಿರುತ್ತವೆ, ಉದಾ: 29ABCDE1234F1ZW",
    "GSTIN में 15 अक्षर होते हैं, जैसे 29ABCDE1234F1ZW"]],
  [/^This GSTIN's last character does not match/, ["This GSTIN's last character does not match the rest. Please check it for a typo.",
    "ಈ GSTIN ನ ಕೊನೆಯ ಅಕ್ಷರ ಉಳಿದದ್ದಕ್ಕೆ ಹೊಂದುತ್ತಿಲ್ಲ. ತಪ್ಪಿದೆಯೇ ಎಂದು ಪರಿಶೀಲಿಸಿ.", "इस GSTIN का आखिरी अक्षर बाकी से मेल नहीं खाता. टाइपिंग की गलती जाँचें."]],
  [/^A GSTIN starts with a state code/, ["A GSTIN starts with a state code from 01 to 38 (29 is Karnataka)",
    "GSTIN 01 ರಿಂದ 38 ರ ರಾಜ್ಯ ಕೋಡ್‌ನಿಂದ ಶುರುವಾಗುತ್ತದೆ (ಕರ್ನಾಟಕ 29)", "GSTIN 01 से 38 के राज्य कोड से शुरू होता है (कर्नाटक 29)"]],
  [/^This IFSC is not in RBI's list/, ["This IFSC is not in RBI's list of bank branches. Please check it.",
    "ಈ IFSC ಆರ್‌ಬಿಐ ಬ್ಯಾಂಕ್ ಶಾಖೆಗಳ ಪಟ್ಟಿಯಲ್ಲಿ ಇಲ್ಲ. ದಯವಿಟ್ಟು ಪರಿಶೀಲಿಸಿ.", "यह IFSC आरबीआई की बैंक शाखाओं की सूची में नहीं है. कृपया जाँचें."]],
  [/^Please complete the check above the button/, ["Please complete the check above the button, then send the code again.",
    "ಬಟನ್ ಮೇಲಿನ ಪರಿಶೀಲನೆ ಪೂರ್ಣಗೊಳಿಸಿ, ನಂತರ ಮತ್ತೆ ಕೋಡ್ ಕಳುಹಿಸಿ.", "बटन के ऊपर वाली जाँच पूरी करें, फिर कोड दोबारा भेजें."]],
  [/^Too many requests/, ["Too many requests. Please wait a moment and try again.", "ತುಂಬಾ ವಿನಂತಿಗಳು. ಸ್ವಲ್ಪ ಕಾದು ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
    "बहुत ज़्यादा अनुरोध. थोड़ा रुककर फिर कोशिश करें."]],
  [/^Too many sign-in attempts from this network/, ["Too many sign-in attempts from this network. Please wait 15 minutes.",
    "ಈ ನೆಟ್‌ವರ್ಕ್‌ನಿಂದ ತುಂಬಾ ಪ್ರಯತ್ನಗಳು. 15 ನಿಮಿಷ ಕಾಯಿರಿ.", "इस नेटवर्क से बहुत ज़्यादा कोशिशें. 15 मिनट रुकें."]],
  [/^This request did not come from the GramPool app/, ["Please reload the page and try again.", "ಪುಟವನ್ನು ಮರುಲೋಡ್ ಮಾಡಿ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
    "पेज दोबारा खोलकर फिर कोशिश करें."]],
  [/^This request is too large/, ["This is too large to send. Try a shorter recording or a smaller file.",
    "ಕಳುಹಿಸಲು ಇದು ತುಂಬಾ ದೊಡ್ಡದು. ಚಿಕ್ಕ ರೆಕಾರ್ಡಿಂಗ್ ಪ್ರಯತ್ನಿಸಿ.", "भेजने के लिए यह बहुत बड़ा है. छोटी रिकॉर्डिंग आज़माएँ."]],
  [/^IFSC should be 11 characters/, ["IFSC has 11 characters, like SBIN0001234", "IFSC ನಲ್ಲಿ 11 ಅಕ್ಷರಗಳಿರುತ್ತವೆ, ಉದಾ: SBIN0001234",
    "IFSC में 11 अक्षर होते हैं, जैसे SBIN0001234"]],
  [/^PAN should be 10 characters/, ["PAN has 10 characters, like ABCDE1234F", "ಪ್ಯಾನ್‌ನಲ್ಲಿ 10 ಅಕ್ಷರಗಳಿರುತ್ತವೆ, ಉದಾ: ABCDE1234F",
    "पैन में 10 अक्षर होते हैं, जैसे ABCDE1234F"]],
  [/^A bank account number has 9 to 18 digits/, ["A bank account number has 9 to 18 digits", "ಬ್ಯಾಂಕ್ ಖಾತೆ ಸಂಖ್ಯೆಯಲ್ಲಿ 9 ರಿಂದ 18 ಅಂಕಿಗಳಿರುತ್ತವೆ",
    "बैंक खाता नंबर में 9 से 18 अंक होते हैं"]],
  [/^The FSSAI licence or registration number has 14 digits/, ["The FSSAI number has 14 digits", "FSSAI ಸಂಖ್ಯೆಯಲ್ಲಿ 14 ಅಂಕಿಗಳಿರುತ್ತವೆ",
    "FSSAI नंबर में 14 अंक होते हैं"]],
  [/^The village price cannot be above the MRP/, ["The village price cannot be above the MRP", "ಊರ ಬೆಲೆ ಎಂಆರ್‌ಪಿಗಿಂತ ಹೆಚ್ಚಿರಬಾರದು",
    "गाँव की कीमत एमआरपी से ज़्यादा नहीं हो सकती"]],
  [/^Describe the pack/, ["Describe the pack, like 1 kg packet", "ಪ್ಯಾಕ್ ವಿವರಿಸಿ, ಉದಾ: 1 ಕೆಜಿ ಪ್ಯಾಕೆಟ್", "पैक बताएँ, जैसे 1 किलो पैकेट"]],
  [/^Choose the kind of product/, ["Choose the kind of product", "ಉತ್ಪನ್ನದ ಪ್ರಕಾರ ಆರಿಸಿ", "उत्पाद का प्रकार चुनें"]],
  [/^Choose a product from the list/, ["Choose a product from the list", "ಪಟ್ಟಿಯಿಂದ ಉತ್ಪನ್ನ ಆರಿಸಿ", "सूची से उत्पाद चुनें"]],
  [/^Give your Tier-1 price/, ["Give your Tier 1 price per pack, delivered to the hub", "ಹಬ್‌ಗೆ ತಲುಪಿಸಿದ ಪ್ರತಿ ಪ್ಯಾಕ್ ಹಂತ 1 ಬೆಲೆ ಕೊಡಿ",
    "हब तक पहुँचाकर प्रति पैक स्तर 1 कीमत दें"]],
  [/^Choose at least one way to deliver/, ["Choose at least one way to deliver: made to order, or stock at the hub",
    "ಕನಿಷ್ಠ ಒಂದು ತಲುಪಿಸುವ ವಿಧಾನ ಆರಿಸಿ: ಆರ್ಡರ್ ಪ್ರಕಾರ, ಅಥವಾ ಹಬ್‌ನಲ್ಲಿ ದಾಸ್ತಾನು", "कम से कम एक तरीका चुनें: ऑर्डर पर, या हब पर स्टॉक"]],
  [/^Give your business name/, ["Give your business name", "ನಿಮ್ಮ ವ್ಯಾಪಾರದ ಹೆಸರು ಕೊಡಿ", "अपने व्यवसाय का नाम दें"]],
  [/^Add your business name first/, ["Add your business name first", "ಮೊದಲು ನಿಮ್ಮ ವ್ಯಾಪಾರದ ಹೆಸರು ಸೇರಿಸಿ", "पहले अपने व्यवसाय का नाम जोड़ें"]],
];

export function explain(e: unknown, lang: Lang): string {
  const msg = e instanceof ApiError ? e.message : e instanceof Error ? e.message : String(e ?? "");
  for (const [re, t] of KNOWN) {
    const m = msg.match(re);
    if (m) {
      let x = m[1] ?? "";
      if (/^(Buyer|Helper|Seller|Hub supervisor|Admin)$/.test(x)) {
        const role = { Buyer: "role_buyer", Helper: "role_helper", Seller: "role_seller", "Hub supervisor": "role_hub",
          Admin: "role_admin" }[x] as keyof typeof C;
        x = pick(C[role], lang);
      }
      return pick(t, lang, { n: x, x, y: m[2] ?? "" });
    }
  }
  return msg || pick(C.error, lang);
}
