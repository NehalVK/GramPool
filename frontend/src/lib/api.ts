/** Talks to the GramPool API. Every refusal comes back as an ApiError with the server's plain message.
 *
 *  Sign-in lives in an HttpOnly cookie that the server sets and JavaScript can never read (so a script injected into
 *  the page cannot steal the session). Every request carries the app's own header; the server refuses changes made
 *  with the cookie but without that header, which a page on another site cannot add. */
const BASE = ((import.meta as any).env?.VITE_API_BASE ?? "").replace(/\/$/, "");
const HINT_KEY = "gp.session";            // only "1" or nothing: whether to ask the server who is signed in
const OLD_TOKEN_KEY = "gp.token";         // v3 kept the token here; removed on first load

export class ApiError extends Error {
  status: number;
  data: any;
  constructor(status: number, message: string, data?: any) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

export const session = {
  likely: (): boolean => {
    try {
      return localStorage.getItem(HINT_KEY) === "1";
    } catch {
      return true; // private mode: ask the server
    }
  },
  mark: (on: boolean) => {
    try {
      if (on) localStorage.setItem(HINT_KEY, "1");
      else localStorage.removeItem(HINT_KEY);
      localStorage.removeItem(OLD_TOKEN_KEY);
    } catch {
      /* private mode */
    }
  },
};

try {
  if (localStorage.getItem(OLD_TOKEN_KEY)) localStorage.removeItem(OLD_TOKEN_KEY);
} catch {
  /* private mode */
}

let currentLang = "en";
export function setApiLang(l: string) {
  currentLang = l;
}

let onUnauthorised: (() => void) | null = null;
export function whenSignedOut(fn: () => void) {
  onUnauthorised = fn;
}

export async function api<T = any>(path: string, opts: { method?: string; body?: any; form?: FormData } = {}): Promise<T> {
  const headers: Record<string, string> = { "X-GramPool-Client": "web" };
  let body: BodyInit | undefined;
  if (opts.form) body = opts.form;
  else if (opts.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(opts.body);
  }
  const sep = path.includes("?") ? "&" : "?";
  const url = `${BASE}${path}${path.startsWith("/api/") && !path.includes("lang=") ? `${sep}lang=${currentLang}` : ""}`;
  let res: Response;
  try {
    res = await fetch(url, { method: opts.method ?? (body ? "POST" : "GET"), headers, body,
      credentials: BASE ? "include" : "same-origin" });
  } catch {
    throw new ApiError(0, "offline");
  }
  if (res.status === 401 && !path.startsWith("/api/auth/")) {
    if (session.likely()) {
      session.mark(false);
      onUnauthorised?.();
    }
  }
  const text = await res.text();
  let data: any = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { detail: text };
  }
  if (!res.ok) {
    const msg = typeof data?.detail === "string" ? data.detail : `Request failed (${res.status})`;
    throw new ApiError(res.status, msg, data);
  }
  return data as T;
}

export const get = <T = any>(p: string) => api<T>(p);
export const post = <T = any>(p: string, body: any = {}) => api<T>(p, { method: "POST", body });
export const put = <T = any>(p: string, body: any = {}) => api<T>(p, { method: "PUT", body });
export const patch = <T = any>(p: string, body: any = {}) => api<T>(p, { method: "PATCH", body });
export const del = <T = any>(p: string) => api<T>(p, { method: "DELETE" });
