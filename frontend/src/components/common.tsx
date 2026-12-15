/** Pieces every screen uses: the truck loader, the language switch, read-aloud, the microphone, notices. */
import { ChevronDown, Languages, Loader2, Mic, Square, Volume2, VolumeX, WifiOff } from "lucide-react";
import { cloneElement, isValidElement, useEffect, useId, useRef, useState, type ReactElement, type ReactNode } from "react";
import { toast } from "sonner";
import { useAuth } from "@/lib/auth";
import { C, dict, LANG_NAMES, LANGS, useLang, useT, type Lang } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { listen, speak, stopSpeaking, sttMode, VoiceError, type VoiceProblem } from "@/lib/voice";

const V = dict({
  insecure: ["The microphone works only on a secure site (https) or on this computer (localhost).",
    "ಮೈಕ್ ಸುರಕ್ಷಿತ ಸೈಟ್ (https) ಅಥವಾ localhost ನಲ್ಲಿ ಮಾತ್ರ ಕೆಲಸ ಮಾಡುತ್ತದೆ.", "माइक केवल सुरक्षित साइट (https) या localhost पर चलता है."],
  denied: ["Allow the microphone for this site in your browser settings, then try again.",
    "ಬ್ರೌಸರ್ ಸೆಟ್ಟಿಂಗ್‌ನಲ್ಲಿ ಈ ಸೈಟ್‌ಗೆ ಮೈಕ್ ಅನುಮತಿಸಿ, ನಂತರ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.", "ब्राउज़र सेटिंग में इस साइट के लिए माइक की अनुमति दें, फिर कोशिश करें."],
  network: ["This browser's speech service cannot be reached. Use Chrome or Edge with internet, or type instead.",
    "ಈ ಬ್ರೌಸರ್‌ನ ಧ್ವನಿ ಸೇವೆ ಸಿಗುತ್ತಿಲ್ಲ. ಇಂಟರ್ನೆಟ್ ಇರುವ Chrome ಅಥವಾ Edge ಬಳಸಿ, ಅಥವಾ ಟೈಪ್ ಮಾಡಿ.",
    "इस ब्राउज़र की आवाज़ सेवा नहीं मिल रही. इंटरनेट के साथ Chrome या Edge इस्तेमाल करें, या टाइप करें."],
  "no-speech": ["We did not hear anything. Tap the microphone and speak clearly.", "ಏನೂ ಕೇಳಿಸಲಿಲ್ಲ. ಮೈಕ್ ಒತ್ತಿ ಸ್ಪಷ್ಟವಾಗಿ ಮಾತನಾಡಿ.",
    "कुछ सुनाई नहीं दिया. माइक दबाकर साफ़ बोलें."],
  unsupported: ["Speaking is not available in this browser. Please type instead.", "ಈ ಬ್ರೌಸರ್‌ನಲ್ಲಿ ಮಾತನಾಡುವ ಸೌಲಭ್ಯ ಇಲ್ಲ. ದಯವಿಟ್ಟು ಟೈಪ್ ಮಾಡಿ.",
    "इस ब्राउज़र में बोलने की सुविधा नहीं है. कृपया टाइप करें."],
  server: ["The speech service did not answer. Please type instead.", "ಧ್ವನಿ ಸೇವೆ ಉತ್ತರಿಸಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಟೈಪ್ ಮಾಡಿ.",
    "आवाज़ सेवा ने जवाब नहीं दिया. कृपया टाइप करें."],
  "no-voice": ["This phone has no {lang} voice, so it cannot read aloud in {lang}. Add one in your phone's text-to-speech settings.",
    "ಈ ಫೋನ್‌ನಲ್ಲಿ {lang} ಧ್ವನಿ ಇಲ್ಲ, ಹಾಗಾಗಿ {lang} ನಲ್ಲಿ ಓದಲಾಗದು. ಫೋನ್‌ನ ಪಠ್ಯ-ಧ್ವನಿ ಸೆಟ್ಟಿಂಗ್‌ನಲ್ಲಿ ಸೇರಿಸಿ.",
    "इस फ़ोन में {lang} आवाज़ नहीं है, इसलिए {lang} में पढ़ नहीं सकते. फ़ोन की टेक्स्ट-टू-स्पीच सेटिंग में जोड़ें."],
  stopListening: ["Stop", "ನಿಲ್ಲಿಸಿ", "रोकें"],
});

export function useVoiceMessage() {
  const t = useT(V);
  const { lang } = useLang();
  return (code: VoiceProblem) => t(code, { lang: LANG_NAMES[lang] });
}

/** A small truck drives left to right along a road while the site loads. */
export function TruckLoader({ label, className }: { label?: string; className?: string }) {
  return (
    <div className={cn("flex flex-col items-center gap-3", className)} role="status" aria-live="polite">
      <div className="truck-road relative h-12 w-64 overflow-hidden" aria-hidden>
        <svg className="truck-drive absolute bottom-2 h-9 w-16" viewBox="0 0 64 36">
          <rect x="2" y="6" width="36" height="20" rx="2" fill="#ffcb05" stroke="#14213d" strokeWidth="2.5" />
          <path d="M38 12h12l8 8v6H38z" fill="#0b5cad" stroke="#14213d" strokeWidth="2.5" strokeLinejoin="round" />
          <rect x="42" y="14" width="7" height="5" rx="1" fill="#e7f0fa" />
          <circle cx="13" cy="28" r="4.5" fill="#14213d" />
          <circle cx="13" cy="28" r="1.6" fill="#fff" />
          <circle cx="48" cy="28" r="4.5" fill="#14213d" />
          <circle cx="48" cy="28" r="1.6" fill="#fff" />
          <path d="M8 12h22M8 17h16" stroke="#14213d" strokeWidth="2" strokeLinecap="round" opacity=".55" />
        </svg>
        <div className="absolute inset-x-0 bottom-1 h-0.5 bg-ink/25" />
        <div className="road-dashes absolute inset-x-0 bottom-1 h-0.5" />
      </div>
      {label ? <p className="text-body text-muted-foreground">{label}</p> : null}
    </div>
  );
}

/** Signed in, but the site cannot be reached: say so plainly (never drop the person back on the sign-in page). */
export function Unreachable() {
  const t = useT(C);
  const { refresh } = useAuth();
  const [busy, setBusy] = useState(false);
  return (
    <div className="grid min-h-dvh place-items-center bg-white p-6">
      <div className="max-w-sm text-center" role="alert">
        <div className="mb-4 text-h2 font-bold text-ink">{t("appName")}</div>
        <WifiOff className="mx-auto mb-3 h-10 w-10 text-muted-foreground" aria-hidden />
        <h1 className="text-h3 font-bold">{t("offTitle")}</h1>
        <p className="mt-2 text-muted-foreground">{t("offBody")}</p>
        <button type="button" disabled={busy}
                className="mt-5 inline-flex min-h-12 items-center justify-center gap-2 rounded-md bg-primary px-6 font-semibold text-white disabled:opacity-60"
                onClick={async () => { setBusy(true); await refresh(); setBusy(false); }}>
          {busy ? <Loader2 className="h-5 w-5 animate-spin" aria-hidden /> : null}{t("retry")}
        </button>
      </div>
    </div>
  );
}

export function FullPageLoader() {
  const t = useT(C);
  return (
    <div className="grid min-h-dvh place-items-center bg-white">
      <div className="text-center">
        <div className="mb-5 text-h1 font-bold text-ink">GramPool</div>
        <TruckLoader label={t("loading")} />
      </div>
    </div>
  );
}

export function LangSwitch({ compact = false, className }: { compact?: boolean; className?: string }) {
  const { lang, setLang } = useLang();
  return (
    <div className={cn("inline-flex rounded-md border border-input bg-white p-0.5", className)} role="group" aria-label="Language / ಭಾಷೆ / भाषा">
      {LANGS.map((l) => (
        <button
          key={l}
          lang={l}
          onClick={() => setLang(l)}
          aria-pressed={lang === l}
          className={cn(
            "rounded px-2.5 font-semibold transition-colors",
            compact ? "h-8 text-small" : "h-10 text-body",
            lang === l ? "bg-ink text-white" : "text-foreground hover:bg-surface",
          )}
        >
          {LANG_NAMES[l]}
        </button>
      ))}
    </div>
  );
}

/** The language choice for a narrow header: one button with the language in its own script. It opens the phone's own
 *  list, so each choice is a big tap. */
export function LangMenu({ className }: { className?: string }) {
  const { lang, setLang } = useLang();
  return (
    <label className={cn("relative inline-flex h-10 shrink-0 items-center gap-1.5 rounded-md border border-input bg-white pl-2 pr-7",
      "font-semibold focus-within:ring-2 focus-within:ring-ring", className)}>
      <Languages className="h-4 w-4 shrink-0 text-primary" aria-hidden />
      <span lang={lang} aria-hidden>{LANG_NAMES[lang]}</span>
      <ChevronDown className="pointer-events-none absolute right-1.5 h-4 w-4 text-muted-foreground" aria-hidden />
      <select value={lang} onChange={(e) => setLang(e.target.value as Lang)} aria-label="Language / ಭಾಷೆ / भाषा"
              className="absolute inset-0 h-full w-full cursor-pointer appearance-none opacity-0">
        {LANGS.map((l) => <option key={l} value={l} lang={l}>{LANG_NAMES[l]}</option>)}
      </select>
    </label>
  );
}

/** Read text aloud in the chosen language (never in another language's voice). */
export function SpeakButton({ text, className, label }: { text: string | (() => string); className?: string; label?: string }) {
  const { config } = useAuth();
  const { lang } = useLang();
  const t = useT(C);
  const say = useVoiceMessage();
  const [on, setOn] = useState(false);
  useEffect(() => () => stopSpeaking(), []);
  return (
    <button
      type="button"
      className={cn("inline-flex h-10 items-center gap-1.5 rounded-md px-3 font-semibold text-primary hover:bg-primary-soft", className)}
      onClick={async () => {
        if (on) {
          stopSpeaking();
          setOn(false);
          return;
        }
        setOn(true);
        const res = await speak(typeof text === "function" ? text() : text, lang, config, () => setOn(false));
        if (res !== "ok") {
          setOn(false);
          toast.error(say(res));
        }
      }}
      aria-label={label ?? t("readAloud")}
    >
      {on ? <VolumeX className="h-5 w-5" /> : <Volume2 className="h-5 w-5" />}
      <span>{on ? t("stop") : (label ?? t("readAloud"))}</span>
    </button>
  );
}

/** Tap, speak, and the words come back as text. */
export function MicButton({ onText, className, big = false }: { onText: (s: string) => void; className?: string; big?: boolean }) {
  const { config } = useAuth();
  const { lang } = useLang();
  const t = useT(C);
  const tv = useT(V);
  const say = useVoiceMessage();
  const session = useRef<ReturnType<typeof listen> | null>(null);
  const [state, setState] = useState<"idle" | "listening" | "working">("idle");
  const mode = sttMode(config);
  if (mode === "none") return null;
  return (
    <button
      type="button"
      onClick={async () => {
        if (state === "listening") {
          setState("working");
          session.current?.stop();
          return;
        }
        if (state !== "idle") return;
        setState("listening");
        const s = listen(lang as Lang, config);
        session.current = s;
        try {
          const text = await s.result;
          onText(text);
        } catch (e) {
          toast.error(say(e instanceof VoiceError ? e.code : "server"));
        } finally {
          setState("idle");
          session.current = null;
        }
      }}
      className={cn(
        "inline-flex shrink-0 items-center justify-center gap-2 rounded-md font-semibold transition-colors",
        big ? "h-14 px-5 text-body-lg" : "h-11 w-11",
        state === "listening" ? "listening bg-destructive text-white" : "bg-primary text-white hover:bg-primary-hover",
        className,
      )}
      aria-label={state === "listening" ? tv("stopListening") : t("speak")}
    >
      {state === "working" ? <Loader2 className="h-5 w-5 animate-spin" /> : state === "listening" ? <Square className="h-5 w-5" /> : <Mic className="h-5 w-5" />}
      {big ? <span>{state === "listening" ? t("listening") : t("speak")}</span> : null}
    </button>
  );
}

export function Notice({ tone = "info", children, className }: { tone?: "info" | "warn" | "ok" | "error"; children: ReactNode; className?: string }) {
  const cls = { info: "bg-primary-soft text-ink", warn: "bg-warning-soft text-[#7a3d06]", ok: "bg-success-soft text-[#0b5a43]",
    error: "bg-danger-soft text-[#8a2318]" }[tone];
  return <div className={cn("rounded-md px-4 py-3 text-body", cls, className)}>{children}</div>;
}

export function Spinner({ className }: { className?: string }) {
  return <Loader2 className={cn("h-5 w-5 animate-spin text-muted-foreground", className)} aria-hidden />;
}

/** A label, its control and a hint. The label is tied to the control (and the hint described by it) automatically
 *  when the control is a single input, select, textarea or component; pass htmlFor for anything more complex. */
export function Field({ label, hint, children, htmlFor }: { label: string; hint?: string; children: ReactNode; htmlFor?: string }) {
  const auto = useId();
  let id = htmlFor;
  let control = children;
  const hintId = hint ? `${auto}-hint` : undefined;
  if (!htmlFor && isValidElement(children)) {
    const type = children.type;
    if (typeof type !== "string" || ["input", "select", "textarea"].includes(type)) {
      const props = children.props as { id?: string; "aria-describedby"?: string };
      id = props.id ?? auto;
      control = cloneElement(children as ReactElement<any>, { id, "aria-describedby": props["aria-describedby"] ?? hintId });
    }
  }
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block text-body font-semibold">{label}</label>
      {control}
      {hint ? <p id={hintId} className="text-small text-muted-foreground">{hint}</p> : null}
    </div>
  );
}

export function TestModeBadge({ className }: { className?: string }) {
  const t = useT(C);
  return <span className={cn("inline-flex items-center rounded bg-warning-soft px-2 py-0.5 text-small font-semibold text-[#7a3d06]", className)}>{t("testPayments")}</span>;
}

/** The GramPool mark (navy square, yellow truck), next to the name in headers. */
export function BrandMark({ className }: { className?: string }) {
  return <img src="/favicon.svg" alt="" aria-hidden width={28} height={28} className={cn("h-7 w-7 shrink-0 rounded-[7px]", className)} />;
}
