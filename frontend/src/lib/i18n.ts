/**
 * Every word on every screen in three languages. A dictionary entry is [English, ಕನ್ನಡ, हिंदी]: TypeScript refuses
 * to build if a language is missing, so no screen can fall back to English by accident.
 *
 *   const W = dict({ hello: ["Hello {name}", "ನಮಸ್ಕಾರ {name}", "नमस्ते {name}"] });
 *   const t = useT(W);  t("hello", { name })
 */
import { createContext, useCallback, useContext } from "react";

export type Lang = "en" | "kn" | "hi";
export const LANGS: Lang[] = ["kn", "hi", "en"];
export const LANG_NAMES: Record<Lang, string> = { kn: "ಕನ್ನಡ", hi: "हिंदी", en: "English" };
export const SPEECH_CODE: Record<Lang, string> = { kn: "kn-IN", hi: "hi-IN", en: "en-IN" };
const IDX: Record<Lang, number> = { en: 0, kn: 1, hi: 2 };

export type T3 = readonly [string, string, string];
export type Dict = Record<string, T3>;

export function dict<D extends Dict>(d: D): D {
  return d;
}

export const LangContext = createContext<{ lang: Lang; setLang: (l: Lang) => void }>({ lang: "en", setLang: () => {} });

export function useLang() {
  return useContext(LangContext);
}

export function pick(entry: T3 | undefined, lang: Lang, vars?: Record<string, string | number>): string {
  if (!entry) return "";
  let s = entry[IDX[lang]] || entry[0];
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.split(`{${k}}`).join(String(v));
  return s;
}

export function useT<D extends Dict>(d: D) {
  const { lang } = useLang();
  // "1 houses": a word list may give a "<key>_one" form, used when the count {n} is exactly 1
  return useCallback((key: keyof D, vars?: Record<string, string | number>) =>
    pick((vars?.n === 1 || vars?.n === "1") && d[`${String(key)}_one`] ? d[`${String(key)}_one`] : d[key], lang, vars), [d, lang]);
}

/** Pick from a server value that carries all three languages: {en, kn, hi}. */
export function tri(v: Record<string, string> | undefined | null, lang: Lang): string {
  if (!v) return "";
  return v[lang] || v.en || "";
}

/** Words used across the whole site. */
export const C = dict({
  appName: ["GramPool", "ಗ್ರಾಮ್‌ಪೂಲ್", "ग्रामपूल"],
  tagline: ["Order together. Pay only when the bag is in your hand.", "ಒಟ್ಟಿಗೆ ಆರ್ಡರ್ ಮಾಡಿ. ಚೀಲ ಕೈ ಸೇರಿದಾಗ ಮಾತ್ರ ಹಣ.",
    "साथ में ऑर्डर करें. थैला हाथ में आने पर ही भुगतान."],
  loading: ["Loading…", "ಲೋಡ್ ಆಗುತ್ತಿದೆ…", "लोड हो रहा है…"],
  save: ["Save", "ಉಳಿಸಿ", "सहेजें"],
  saved: ["Saved", "ಉಳಿಸಲಾಗಿದೆ", "सहेजा गया"],
  cancel: ["Cancel", "ರದ್ದು", "रद्द करें"],
  close: ["Close", "ಮುಚ್ಚಿ", "बंद करें"],
  back: ["Back", "ಹಿಂದೆ", "वापस"],
  next: ["Next", "ಮುಂದೆ", "आगे"],
  done: ["Done", "ಮುಗಿಯಿತು", "हो गया"],
  yes: ["Yes", "ಹೌದು", "हाँ"],
  no: ["No", "ಇಲ್ಲ", "नहीं"],
  edit: ["Change", "ಬದಲಿಸಿ", "बदलें"],
  remove: ["Remove", "ತೆಗೆದುಹಾಕಿ", "हटाएँ"],
  add: ["Add", "ಸೇರಿಸಿ", "जोड़ें"],
  search: ["Search", "ಹುಡುಕಿ", "खोजें"],
  retry: ["Try again", "ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ", "फिर कोशिश करें"],
  scrollBox: ["List that scrolls", "ಸರಿಸಬಹುದಾದ ಪಟ್ಟಿ", "खिसकने वाली सूची"],
  offTitle: ["Can't reach GramPool right now", "ಈಗ GramPool ಸಿಗುತ್ತಿಲ್ಲ", "अभी GramPool से जुड़ नहीं पा रहे"],
  offBody: ["Check the phone's internet. You are still signed in, and GramPool opens by itself as soon as it can connect.",
    "ಫೋನ್‌ನ ಇಂಟರ್ನೆಟ್ ನೋಡಿ. ನೀವು ಇನ್ನೂ ಒಳಗೆ ಇದ್ದೀರಿ; ಸಂಪರ್ಕ ಸಿಕ್ಕ ತಕ್ಷಣ GramPool ತಾನಾಗಿಯೇ ತೆರೆಯುತ್ತದೆ.",
    "फ़ोन का इंटरनेट देखें. आप अब भी साइन इन हैं; जुड़ते ही GramPool अपने-आप खुल जाएगा."],
  signOut: ["Sign out", "ಹೊರಗೆ ಹೋಗಿ", "साइन आउट"],
  signOutAll: ["Sign out on every phone", "ಎಲ್ಲಾ ಫೋನ್‌ಗಳಲ್ಲಿ ಹೊರಗೆ ಹೋಗಿ", "हर फ़ोन से साइन आउट"],
  language: ["Language", "ಭಾಷೆ", "भाषा"],
  readAloud: ["Read aloud", "ಓದಿ ಹೇಳಿ", "पढ़कर सुनाएँ"],
  stop: ["Stop", "ನಿಲ್ಲಿಸಿ", "रोकें"],
  speak: ["Speak", "ಮಾತನಾಡಿ", "बोलें"],
  listening: ["Listening… speak now", "ಕೇಳುತ್ತಿದೆ… ಈಗ ಮಾತನಾಡಿ", "सुन रहे हैं… अब बोलें"],
  rupees: ["rupees", "ರೂಪಾಯಿ", "रुपये"],
  kg: ["kg", "ಕೆಜಿ", "किलो"],
  houses: ["houses", "ಮನೆಗಳು", "घर"],
  now: ["now", "ಈಗ", "अभी"],
  atMost: ["at most", "ಹೆಚ್ಚೆಂದರೆ", "ज़्यादा से ज़्यादा"],
  villageShop: ["village shop", "ಊರ ಅಂಗಡಿ", "गाँव की दुकान"],
  error: ["Something went wrong. Please try again.", "ಏನೋ ತಪ್ಪಾಯಿತು. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.", "कुछ गड़बड़ हुई. फिर कोशिश करें."],
  offline: ["No connection to GramPool. Check the internet and try again.",
    "GramPool ಗೆ ಸಂಪರ್ಕ ಇಲ್ಲ. ಇಂಟರ್ನೆಟ್ ನೋಡಿ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.", "GramPool से जुड़ नहीं पा रहे. इंटरनेट देखकर फिर कोशिश करें."],
  testPayments: ["Test payments: no real money moves", "ಪರೀಕ್ಷಾ ಪಾವತಿ: ನಿಜವಾದ ಹಣ ಹೋಗುವುದಿಲ್ಲ",
    "टेस्ट भुगतान: असली पैसे नहीं जाते"],
  notifications: ["Messages", "ಸಂದೇಶಗಳು", "संदेश"],
  noMessages: ["No messages yet", "ಇನ್ನೂ ಸಂದೇಶಗಳಿಲ್ಲ", "अभी कोई संदेश नहीं"],
  checkBatch: ["Check prices and fairness", "ಬೆಲೆ ಮತ್ತು ನ್ಯಾಯ ಪರಿಶೀಲಿಸಿ", "कीमत और निष्पक्षता जाँचें"],
  role_buyer: ["Buyer", "ಖರೀದಿದಾರ", "खरीदार"],
  role_helper: ["Helper", "ಸಹಾಯಕ", "सहायक"],
  role_seller: ["Seller", "ಮಾರಾಟಗಾರ", "विक्रेता"],
  role_hub: ["Hub supervisor", "ಹಬ್ ಮೇಲ್ವಿಚಾರಕ", "हब सुपरवाइज़र"],
  role_admin: ["Admin", "ನಿರ್ವಾಹಕ", "एडमिन"],
});
