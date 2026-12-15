/**
 * Microphone and read-aloud, in the person's own language.
 *
 * Why v2 failed: the browser's built-in speech recognition sends audio to Google's servers. Chrome without those
 * servers (Brave, Chromium, offline, blocked networks) answers "network", which is the error people saw. And
 * read-aloud used whatever voice the computer had: an English voice reading Kannada text skips every letter and
 * reads only the digits.
 *
 * Now: with SARVAM_API_KEY on the server, the microphone records a short WAV clip and the server transcribes it
 * (Kannada, Hindi, English), and read-aloud plays audio the server makes in the same language. Without the key, the
 * browser's own engines are used, but only with a voice that speaks the chosen language; otherwise the screen says
 * plainly what is missing instead of reading digits in English.
 */
import { api, post } from "@/lib/api";
import type { Config } from "@/lib/auth";
import { SPEECH_CODE, type Lang } from "@/lib/i18n";

export type VoiceProblem = "insecure" | "denied" | "network" | "no-speech" | "unsupported" | "server" | "no-voice";

export class VoiceError extends Error {
  code: VoiceProblem;
  constructor(code: VoiceProblem) {
    super(code);
    this.code = code;
  }
}

const SR: any = typeof window !== "undefined" ? (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition : null;

export function sttMode(config: Config | null): "server" | "browser" | "none" {
  const canRecord = typeof navigator !== "undefined" && !!navigator.mediaDevices?.getUserMedia;
  if (config?.speech?.server_stt && canRecord) return "server";
  if (SR) return "browser";
  return "none";
}

// ------------------------------------------------------------------------------------------- recording (server mode)
class Recorder {
  private ctx: AudioContext | null = null;
  private stream: MediaStream | null = null;
  private node: ScriptProcessorNode | null = null;
  private chunks: Float32Array[] = [];
  private rate = 48000;

  async start() {
    if (!window.isSecureContext) throw new VoiceError("insecure");
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true,
        noiseSuppression: true } });
    } catch (e: any) {
      throw new VoiceError(e?.name === "NotAllowedError" || e?.name === "SecurityError" ? "denied" : "unsupported");
    }
    const AC = (window as any).AudioContext || (window as any).webkitAudioContext;
    this.ctx = new AC();
    this.rate = this.ctx!.sampleRate;
    const src = this.ctx!.createMediaStreamSource(this.stream);
    this.node = this.ctx!.createScriptProcessor(4096, 1, 1);
    this.node.onaudioprocess = (ev) => this.chunks.push(new Float32Array(ev.inputBuffer.getChannelData(0)));
    src.connect(this.node);
    this.node.connect(this.ctx!.destination);
  }

  async stop(): Promise<Blob> {
    this.node?.disconnect();
    this.stream?.getTracks().forEach((t) => t.stop());
    await this.ctx?.close().catch(() => {});
    const total = this.chunks.reduce((n, c) => n + c.length, 0);
    const all = new Float32Array(total);
    let off = 0;
    for (const c of this.chunks) {
      all.set(c, off);
      off += c.length;
    }
    return wav16k(all, this.rate);
  }
}

function wav16k(input: Float32Array, rate: number): Blob {
  const target = 16000;
  const ratio = rate / target;
  const n = Math.floor(input.length / ratio);
  const out = new Int16Array(n);
  for (let i = 0; i < n; i++) {
    const s = input[Math.floor(i * ratio)] ?? 0;
    out[i] = Math.max(-1, Math.min(1, s)) * 0x7fff;
  }
  const buf = new ArrayBuffer(44 + out.length * 2);
  const v = new DataView(buf);
  const w = (o: number, s: string) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  w(0, "RIFF");
  v.setUint32(4, 36 + out.length * 2, true);
  w(8, "WAVE");
  w(12, "fmt ");
  v.setUint32(16, 16, true);
  v.setUint16(20, 1, true);
  v.setUint16(22, 1, true);
  v.setUint32(24, target, true);
  v.setUint32(28, target * 2, true);
  v.setUint16(32, 2, true);
  v.setUint16(34, 16, true);
  w(36, "data");
  v.setUint32(40, out.length * 2, true);
  new Int16Array(buf, 44).set(out);
  return new Blob([buf], { type: "audio/wav" });
}

/** One listening session. Call stop() to finish early; it also ends by itself after `maxMs`. */
export function listen(lang: Lang, config: Config | null, maxMs = 7000) {
  const mode = sttMode(config);
  let stopFn: () => void = () => {};
  const result = new Promise<string>((resolve, reject) => {
    if (mode === "none") return reject(new VoiceError("unsupported"));
    if (!window.isSecureContext) return reject(new VoiceError("insecure"));
    if (mode === "server") {
      const rec = new Recorder();
      let done = false;
      const finish = async () => {
        if (done) return;
        done = true;
        try {
          const blob = await rec.stop();
          if (blob.size < 8000) return reject(new VoiceError("no-speech"));
          const form = new FormData();
          form.append("file", blob, "speech.wav");
          form.append("lang", lang);
          const r = await api<{ transcript: string }>("/api/speech/stt", { method: "POST", form });
          if (!r.transcript?.trim()) return reject(new VoiceError("no-speech"));
          resolve(r.transcript.trim());
        } catch (e) {
          reject(e instanceof VoiceError ? e : new VoiceError("server"));
        }
      };
      stopFn = finish;
      rec.start().then(() => setTimeout(finish, maxMs)).catch((e) => {
        done = true;
        reject(e);
      });
      return;
    }
    const r = new SR();
    r.lang = SPEECH_CODE[lang];
    r.interimResults = false;
    r.maxAlternatives = 3;
    r.continuous = false;
    let heard = "";
    r.onresult = (ev: any) => {
      heard = Array.from(ev.results).map((x: any) => x[0]?.transcript ?? "").join(" ").trim();
    };
    r.onerror = (ev: any) => {
      const map: Record<string, VoiceProblem> = { network: "network", "not-allowed": "denied", "service-not-allowed": "denied",
        "no-speech": "no-speech", "audio-capture": "denied", "language-not-supported": "unsupported" };
      reject(new VoiceError(map[ev.error] ?? "network"));
    };
    r.onend = () => (heard ? resolve(heard) : reject(new VoiceError("no-speech")));
    stopFn = () => r.stop();
    try {
      r.start();
    } catch {
      reject(new VoiceError("unsupported"));
    }
    setTimeout(() => {
      try {
        r.stop();
      } catch {
        /* already stopped */
      }
    }, maxMs + 1000);
  });
  return { result, stop: () => stopFn(), mode };
}

// ------------------------------------------------------------------------------------------- read aloud
let current: HTMLAudioElement | null = null;

export function stopSpeaking() {
  current?.pause();
  current = null;
  if (typeof speechSynthesis !== "undefined") speechSynthesis.cancel();
}

function voices(): Promise<SpeechSynthesisVoice[]> {
  return new Promise((resolve) => {
    if (typeof speechSynthesis === "undefined") return resolve([]);
    const now = speechSynthesis.getVoices();
    if (now.length) return resolve(now);
    const t = setTimeout(() => resolve(speechSynthesis.getVoices()), 1500);
    speechSynthesis.onvoiceschanged = () => {
      clearTimeout(t);
      resolve(speechSynthesis.getVoices());
    };
  });
}

export async function voiceFor(lang: Lang): Promise<SpeechSynthesisVoice | null> {
  const all = await voices();
  const want = SPEECH_CODE[lang].toLowerCase();
  return (
    all.find((v) => v.lang.toLowerCase().replace("_", "-") === want) ??
    all.find((v) => v.lang.toLowerCase().startsWith(lang)) ??
    null
  );
}

/** Speak `text` in `lang`. Never falls back to another language's voice. */
export async function speak(text: string, lang: Lang, config: Config | null, onEnd?: () => void): Promise<"ok" | VoiceProblem> {
  stopSpeaking();
  const clean = text.replace(/\s+/g, " ").trim();
  if (!clean) return "ok";
  if (config?.speech?.server_tts) {
    try {
      const r = await post<{ audio: string; mime: string }>("/api/speech/tts", { text: clean.slice(0, 2400), lang });
      const a = new Audio(`data:${r.mime || "audio/wav"};base64,${r.audio}`);
      current = a;
      a.onended = () => onEnd?.();
      await a.play();
      return "ok";
    } catch {
      /* fall through to the device's own voice */
    }
  }
  if (typeof speechSynthesis === "undefined") return "unsupported";
  const v = await voiceFor(lang);
  if (!v) return "no-voice";
  const u = new SpeechSynthesisUtterance(clean);
  u.voice = v;
  u.lang = v.lang;
  u.rate = 0.92;
  u.onend = () => onEnd?.();
  speechSynthesis.speak(u);
  return "ok";
}
