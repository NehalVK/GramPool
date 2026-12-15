/** Indian digit grouping: 114000 -> ₹1,14,000. Paise shown only when present. */
export function inr(v: number | null | undefined, opts: { paise?: boolean; sign?: boolean } = {}): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  const neg = v < 0;
  const abs = Math.abs(v);
  const whole = opts.paise ? Math.floor(abs + 1e-9) : Math.round(abs);
  const frac = opts.paise ? Math.round((abs - whole) * 100) : 0;
  const s = String(whole);
  let out = s;
  if (s.length > 3) {
    let head = s.slice(0, -3);
    const tail = s.slice(-3);
    const parts: string[] = [];
    while (head.length > 2) {
      parts.unshift(head.slice(-2));
      head = head.slice(0, -2);
    }
    if (head) parts.unshift(head);
    out = parts.join(",") + "," + tail;
  }
  const f = frac ? "." + String(frac).padStart(2, "0") : "";
  return (neg ? "−" : opts.sign ? "+" : "") + "₹" + out + f;
}

export function kg(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  const r = Math.abs(v - Math.round(v)) < 0.05 ? Math.round(v).toLocaleString("en-IN") : v.toLocaleString("en-IN", { maximumFractionDigits: 1 });
  return `${r} kg`;
}

export function qty(v: number): string {
  return v === 0.5 ? "½" : Number.isInteger(v) ? String(v) : v.toFixed(1);
}

let LANG = "en";
/** Dates follow the language the person chose (set by the language switch). */
export function setFormatLang(l: string) {
  LANG = l;
}
const LOCALE: Record<string, string> = { en: "en-IN", kn: "kn-IN", hi: "hi-IN" };

/** "Tue, 15 Dec, 9:07 AM" / "ಮಂಗಳ, 15 ಡಿಸೆಂ, ಬೆಳಿಗ್ಗೆ 9:07" / "मंगल, 15 दिस॰, सुबह 9:07", in India time. */
export function when(iso?: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  const day = d.toLocaleDateString(LOCALE[LANG] ?? "en-IN", { weekday: "short", day: "numeric", month: "short", timeZone: "Asia/Kolkata" });
  return `${day}, ${clockText(iso, LANG)}`;
}

export function timeOnly(iso?: string | null): string {
  return clockText(iso, LANG);
}

/** A clock with seconds, for "sent at" lines that change while you watch. */
export function clockSeconds(d: Date): string {
  return d.toLocaleTimeString(LOCALE[LANG] ?? "en-IN", { hour: "numeric", minute: "2-digit", second: "2-digit", timeZone: "Asia/Kolkata" });
}

export function short(hash?: string | null, n = 10): string {
  return hash ? `${hash.slice(0, n)}…` : "—";
}

export function pct(v: number | null | undefined, digits = 1): string {
  return v === null || v === undefined ? "—" : `${v.toFixed(digits)}%`;
}

export function titleCase(s: string): string {
  return s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

/** Records kept in capitals (RBI's branch list: "NELAMANGALA", "BANGALORE RURAL") shown in normal case. */
export function plainCase(s: string): string {
  return s && s === s.toUpperCase() ? s.toLowerCase().replace(/(^|[\s-])\p{L}/gu, (c) => c.toUpperCase()) : s;
}

/** A trip time: 45 -> "45 min", 368 -> "6 h 8 min" (Kannada and Hindi too). */
export function duration(min: number | null | undefined, lang: string = "en"): string {
  if (min === null || min === undefined || Number.isNaN(min)) return "—";
  const m = Math.max(0, Math.round(min));
  const [h, mn] = { kn: ["ಗಂ", "ನಿಮಿಷ"], hi: ["घंटे", "मिनट"] }[lang] ?? ["h", "min"];
  if (m < 60) return `${m} ${mn}`;
  return m % 60 ? `${Math.floor(m / 60)} ${h} ${m % 60} ${mn}` : `${m / 60} ${h}`;
}

/** A time of day the way it is said, in India time: "11:40 AM", "ಬೆಳಿಗ್ಗೆ 11:40", "सुबह 11:40" (not "11:40 AM ಕ್ಕೆ"). */
const DAYPART: Record<string, [number, string][]> = {
  kn: [[5, "ಬೆಳಿಗ್ಗೆ"], [12, "ಮಧ್ಯಾಹ್ನ"], [16, "ಸಂಜೆ"], [19, "ರಾತ್ರಿ"]],
  hi: [[5, "सुबह"], [12, "दोपहर"], [16, "शाम"], [19, "रात"]],
};
export function clockText(iso: string | null | undefined, lang: string = "en"): string {
  if (!iso) return "—";
  const t = new Date(iso).getTime();
  if (Number.isNaN(t)) return "—";
  const ist = new Date(t + 330 * 60000);
  const h = ist.getUTCHours();
  const hm = `${h % 12 || 12}:${String(ist.getUTCMinutes()).padStart(2, "0")}`;
  const parts = DAYPART[lang];
  if (!parts) return `${hm} ${h < 12 ? "AM" : "PM"}`;
  let word = parts[parts.length - 1][1];          // before 5 am: night
  for (const [from, w] of parts) if (h >= from) word = w;
  return `${word} ${hm}`;
}
