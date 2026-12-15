/** Live updates over Server-Sent Events. Screens also refresh on a timer, so a dropped stream never loses data. */
import { useEffect, useRef } from "react";
import { post, session } from "@/lib/api";

export type LiveEvent = { topic: string; data: any; ts: number };
const BASE = ((import.meta as any).env?.VITE_API_BASE ?? "").replace(/\/$/, "");

// A screen nobody has touched for a while stops asking the server for news, so a forgotten tab cannot keep the
// hosting and the database awake for days. Any tap, key, scroll or return to the tab resumes it at once.
const IDLE_MS = 20 * 60 * 1000;
let lastActive = Date.now();
const wakers = new Set<() => void>();
export const isIdle = () => Date.now() - lastActive > IDLE_MS;
function markActive() {
  const wasIdle = isIdle();
  lastActive = Date.now();
  if (wasIdle) wakers.forEach((wake) => wake());
}
if (typeof window !== "undefined") {
  for (const ev of ["pointerdown", "pointermove", "keydown", "wheel", "touchstart", "scroll"])
    window.addEventListener(ev, markActive, { passive: true, capture: true });
  document.addEventListener("visibilitychange", () => document.visibilityState === "visible" && markActive());
}

export function useLive(onEvent: (e: LiveEvent) => void, enabled = true) {
  const cb = useRef(onEvent);
  cb.current = onEvent;
  useEffect(() => {
    if (!enabled || !session.likely() || typeof EventSource === "undefined") return;
    let es: EventSource | null = null;
    let stopped = false;
    let opening = false;
    let wait = 2000;
    let timer: ReturnType<typeof setTimeout> | null = null;
    // The stream runs only while the screen is visible: a tab left open in the background costs the server nothing
    // (on serverless hosting an open stream is also what keeps the background work going, so it should follow eyes).
    const visible = () => typeof document === "undefined" || document.visibilityState === "visible";
    const close = () => {
      es?.close();
      es = null;
      if (timer) clearTimeout(timer);
      timer = null;
    };
    const retry = () => {
      if (stopped || !visible() || isIdle()) return;
      if (timer) clearTimeout(timer);
      timer = setTimeout(open, (wait = Math.min(wait * 2, 30000)));
    };
    const open = async () => {
      if (stopped || es || opening || !visible() || isIdle()) return;
      opening = true;
      try {
        const { ticket } = await post<{ ticket: string }>("/api/live/ticket");
        if (stopped || !visible() || es) return;
        const src = new EventSource(`${BASE}/api/live?ticket=${encodeURIComponent(ticket)}`);
        es = src;
        src.onopen = () => {
          wait = 2000;
        };
        src.onmessage = (m) => {
          wait = 2000;
          try {
            cb.current(JSON.parse(m.data));
          } catch {
            /* keep-alive or bad frame */
          }
        };
        src.onerror = () => {
          src.close();
          if (es === src) es = null;
          retry();
        };
      } catch {
        retry();
      } finally {
        opening = false;
      }
    };
    const onVisibility = () => {
      if (visible()) {
        wait = 2000;
        open();
      } else {
        close();
      }
    };
    const onWake = () => {
      wait = 2000;
      open();
    };
    document.addEventListener("visibilitychange", onVisibility);
    wakers.add(onWake);
    open();
    return () => {
      stopped = true;
      close();
      document.removeEventListener("visibilitychange", onVisibility);
      wakers.delete(onWake);
    };
  }, [enabled]);
}

/** Re-run a loader every `ms` and whenever `deps` change; returns nothing (the loader sets state). */
export function usePoll(fn: () => void, ms: number, deps: unknown[] = []) {
  const f = useRef(fn);
  f.current = fn;
  useEffect(() => {
    f.current();
    const id = setInterval(() => document.visibilityState === "visible" && !isIdle() && f.current(), ms);
    const wake = () => f.current();
    wakers.add(wake);
    return () => {
      clearInterval(id);
      wakers.delete(wake);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
}
