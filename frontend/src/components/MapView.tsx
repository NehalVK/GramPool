/**
 * One map component for every screen.
 * - With GOOGLE_MAPS_API_KEY on the server: Google Maps (JavaScript API).
 * - Without a key: OpenStreetMap tiles through Leaflet (bundled with the site, no CDN), with road routes from OSRM.
 * - If the tiles cannot load (no internet): a plan view drawn here, with the same houses, groups, route and truck.
 */
import { useEffect, useMemo, useRef, useState } from "react";
import { useAuth } from "@/lib/auth";
import { dict, useT } from "@/lib/i18n";
import { cn } from "@/lib/utils";

export type MapMarker = {
  id: string; lat: number; lng: number; kind: "house" | "hub" | "truck" | "home" | "pin"; color?: string; title?: string;
  pulse?: boolean;
};
export type MapCircle = { id: string; lat: number; lng: number; radius: number; color: string; title?: string };
export type MapLine = { id: string; path: [number, number][]; color?: string; dashed?: boolean };

const W = dict({
  plan: ["Plan view (map tiles need internet)", "ಯೋಜನಾ ನೋಟ (ನಕ್ಷೆಗೆ ಇಂಟರ್ನೆಟ್ ಬೇಕು)", "योजना दृश्य (नक्शे के लिए इंटरनेट चाहिए)"],
  openGoogle: ["Open in Google Maps", "Google Maps ನಲ್ಲಿ ತೆರೆಯಿರಿ", "Google Maps में खोलें"],
  pickHint: ["Tap the map to move the pin", "ಪಿನ್ ಸರಿಸಲು ನಕ್ಷೆಯನ್ನು ಒತ್ತಿ", "पिन हटाने के लिए नक्शे पर टैप करें"],
});

const loaders: Record<string, Promise<any> | undefined> = {};

function loadGoogle(key: string): Promise<any> {
  if ((window as any).google?.maps) return Promise.resolve((window as any).google);
  loaders.google ??= new Promise((resolve, reject) => {
    (window as any).__gpMaps = () => resolve((window as any).google);
    const s = document.createElement("script");
    s.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(key)}&v=weekly&callback=__gpMaps`;
    s.async = true;
    s.onerror = () => {
      loaders.google = undefined;
      reject(new Error("google"));
    };
    document.head.appendChild(s);
    setTimeout(() => reject(new Error("timeout")), 12000);
  });
  return loaders.google;
}

function loadLeaflet(): Promise<any> {
  loaders.leaflet ??= Promise.all([import("leaflet"), import("leaflet/dist/leaflet.css")])
    .then(([m]) => (m as any).default ?? m)
    .catch((e) => {
      loaders.leaflet = undefined;
      throw e;
    });
  return loaders.leaflet;
}

// Removing a Leaflet map in the middle of a zoom animation throws about 250 ms later (Leaflet's own timer reads the
// panes it has just removed), so a map that is still zooming is removed when the zoom ends.
function dropLeaflet(m: any) {
  const drop = () => {
    try {
      m.off();
      m.remove();
    } catch {
      /* already removed */
    }
  };
  if (m._animatingZoom) m.once("zoomend", drop);
  else drop();
}

const TRUCK_SVG = (c = "#0b5cad") =>
  `<svg xmlns="http://www.w3.org/2000/svg" width="36" height="24" viewBox="0 0 64 36"><rect x="2" y="6" width="36" height="20" rx="2" fill="#ffcb05" stroke="#14213d" stroke-width="3"/><path d="M38 12h12l8 8v6H38z" fill="${c}" stroke="#14213d" stroke-width="3"/><circle cx="13" cy="28" r="5" fill="#14213d"/><circle cx="48" cy="28" r="5" fill="#14213d"/></svg>`;

export function MapView({ markers = [], circles = [], lines = [], height = 420, onPick, fitKey, className, focus }: {
  markers?: MapMarker[]; circles?: MapCircle[]; lines?: MapLine[]; height?: number | string;
  onPick?: (p: { lat: number; lng: number }) => void; fitKey?: string; className?: string; focus?: { lat: number; lng: number; zoom?: number };
}) {
  const { config } = useAuth();
  const t = useT(W);
  const el = useRef<HTMLDivElement>(null);
  const [mode, setMode] = useState<"loading" | "google" | "leaflet" | "plan">("loading");
  const lib = useRef<any>(null);
  const map = useRef<any>(null);
  const layers = useRef<any[]>([]);
  const fitted = useRef<string | undefined>(undefined);
  const pickRef = useRef(onPick);
  pickRef.current = onPick;

  useEffect(() => {
    let dead = false;
    const key = config?.maps_key;
    const go = async () => {
      if (key) {
        try {
          const g = await loadGoogle(key);
          if (!dead) {
            lib.current = g;
            setMode("google");
          }
          return;
        } catch {
          /* fall back to OpenStreetMap */
        }
      }
      try {
        const L = await loadLeaflet();
        if (!dead) {
          lib.current = L;
          setMode("leaflet");
        }
      } catch {
        if (!dead) setMode("plan");
      }
    };
    go();
    return () => {
      dead = true;
    };
  }, [config?.maps_key]);

  const all = useMemo(() => [...markers.map((m) => [m.lat, m.lng]), ...circles.map((c) => [c.lat, c.lng]),
    ...lines.flatMap((l) => l.path)] as [number, number][], [markers, circles, lines]);

  // create the map once the library is ready
  useEffect(() => {
    if (!el.current || (mode !== "google" && mode !== "leaflet") || map.current) return;
    const c = focus ?? (all[0] ? { lat: all[0][0], lng: all[0][1] } : { lat: 22.5, lng: 79 });
    if (mode === "google") {
      const g = lib.current;
      map.current = new g.maps.Map(el.current, { center: c, zoom: focus?.zoom ?? (all.length ? 13 : 5), mapTypeControl: false,
        streetViewControl: false, fullscreenControl: true, clickableIcons: false, gestureHandling: "greedy" });
      map.current.addListener("click", (e: any) => pickRef.current?.({ lat: e.latLng.lat(), lng: e.latLng.lng() }));
    } else {
      const L = lib.current;
      map.current = L.map(el.current, { zoomControl: true }).setView([c.lat, c.lng], focus?.zoom ?? (all.length ? 13 : 5));
      const tiles = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      }).addTo(map.current);
      // No internet for tiles: switch to the plan view instead of showing an empty grey box
      let loaded = 0, failed = 0;
      tiles.on("tileload", () => { loaded += 1; });
      tiles.on("tileerror", () => {
        failed += 1;
        if (failed >= 4 && loaded === 0) giveUp();
      });
      const giveUp = () => {
        const m = map.current;
        if (!m) return;
        map.current = null;
        layers.current = [];
        dropLeaflet(m);
        setMode("plan");
      };
      window.setTimeout(() => { if (loaded === 0 && map.current && !navigator.onLine) giveUp(); }, 4000);
      map.current.on("click", (e: any) => pickRef.current?.({ lat: e.latlng.lat, lng: e.latlng.lng }));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode]);

  // leaving the page: let go of a Leaflet map (Google maps go with their element)
  useEffect(() => () => {
    const m = map.current;
    map.current = null;
    if (m && typeof m.remove === "function" && m._container) dropLeaflet(m);
  }, []);

  // draw (simple and robust: clear and redraw; data sets here are small)
  useEffect(() => {
    if (!map.current) return;
    for (const l of layers.current) (mode === "google" ? l.setMap(null) : l.remove());
    layers.current = [];
    if (mode === "google") {
      const g = lib.current;
      for (const c of circles)
        layers.current.push(new g.maps.Circle({ map: map.current, center: { lat: c.lat, lng: c.lng }, radius: c.radius,
          strokeColor: c.color, strokeWeight: 2, fillColor: c.color, fillOpacity: 0.12, clickable: false }));
      for (const l of lines)
        layers.current.push(new g.maps.Polyline({ map: map.current, path: l.path.map(([a, b]) => ({ lat: a, lng: b })),
          strokeColor: l.color ?? "#0b5cad", strokeOpacity: l.dashed ? 0 : 0.85, strokeWeight: 4,
          icons: l.dashed ? [{ icon: { path: "M 0,-1 0,1", strokeOpacity: 0.85, scale: 3 }, offset: "0", repeat: "14px" }] : undefined }));
      for (const m of markers) {
        const icon = m.kind === "truck"
          ? { url: "data:image/svg+xml;charset=UTF-8," + encodeURIComponent(TRUCK_SVG()), anchor: new g.maps.Point(18, 12) }
          : { path: g.maps.SymbolPath.CIRCLE, scale: m.kind === "house" ? 5 : 9, fillColor: m.color ?? "#0b5cad",
              fillOpacity: 1, strokeColor: m.kind === "hub" ? "#14213d" : "#ffffff", strokeWeight: m.kind === "hub" ? 3 : 1.5 };
        layers.current.push(new g.maps.Marker({ map: map.current, position: { lat: m.lat, lng: m.lng }, icon, title: m.title,
          zIndex: m.kind === "truck" ? 1000 : m.kind === "hub" ? 900 : m.pulse ? 800 : 1 }));
      }
    } else if (mode === "leaflet") {
      const L = lib.current;
      for (const c of circles)
        layers.current.push(L.circle([c.lat, c.lng], { radius: c.radius, color: c.color, weight: 2, fillOpacity: 0.12 })
          .bindTooltip(c.title ?? "").addTo(map.current));
      for (const l of lines)
        layers.current.push(L.polyline(l.path, { color: l.color ?? "#0b5cad", weight: 4, opacity: 0.85,
          dashArray: l.dashed ? "8 8" : undefined }).addTo(map.current));
      for (const m of markers) {
        const layer = m.kind === "truck"
          ? L.marker([m.lat, m.lng], { icon: L.divIcon({ html: TRUCK_SVG(), className: "gp-truck", iconSize: [36, 24], iconAnchor: [18, 12] }),
              zIndexOffset: 1000 })
          : L.circleMarker([m.lat, m.lng], { radius: m.kind === "house" ? 5 : 9, color: m.kind === "hub" ? "#14213d" : "#fff",
              weight: m.kind === "hub" ? 3 : 1.5, fillColor: m.color ?? "#0b5cad", fillOpacity: 1, className: m.pulse ? "gp-pulse" : "" });
        if (m.title) layer.bindTooltip(m.title);
        layers.current.push(layer.addTo(map.current));
      }
    }
    if (fitted.current !== fitKey && all.length) {
      fitted.current = fitKey;
      if (mode === "google") {
        const g = lib.current;
        const b = new g.maps.LatLngBounds();
        all.forEach(([a, c]) => b.extend({ lat: a, lng: c }));
        if (all.length > 1) map.current.fitBounds(b, 40);
        else map.current.setCenter({ lat: all[0][0], lng: all[0][1] });
      } else if (mode === "leaflet") {
        if (all.length > 1) map.current.fitBounds(all, { padding: [30, 30], maxZoom: 16 });
        else map.current.setView(all[0], 15);
      }
    }
  }, [mode, markers, circles, lines, all, fitKey]);

  useEffect(() => {
    if (!focus || !map.current) return;
    if (mode === "google") map.current.panTo({ lat: focus.lat, lng: focus.lng });
    if (mode === "leaflet") map.current.panTo([focus.lat, focus.lng]);
  }, [focus?.lat, focus?.lng, mode]);

  const h = typeof height === "number" ? `${height}px` : height;
  const firstPoint = markers.find((m) => m.kind === "truck") ?? markers[0];
  return (
    <div className={cn("relative overflow-hidden rounded-md border bg-surface", className)} style={{ height: h }}>
      {mode === "plan" ? (
        <PlanView markers={markers} circles={circles} lines={lines} />
      ) : (
        <div ref={el} className="h-full w-full" />
      )}
      {mode === "plan" ? (
        <div className="absolute inset-x-2 bottom-2 flex flex-wrap items-center justify-between gap-2 text-small">
          <span className="rounded bg-white/90 px-2 py-1 text-muted-foreground">{t("plan")}</span>
          {firstPoint ? (
            <a className="rounded bg-white/90 px-2 py-1 font-semibold text-primary underline" target="_blank" rel="noreferrer"
               href={`https://www.google.com/maps/search/?api=1&query=${firstPoint.lat},${firstPoint.lng}`}>{t("openGoogle")}</a>
          ) : null}
        </div>
      ) : null}
      {onPick && mode !== "plan" ? (
        <div className="pointer-events-none absolute left-2 top-2 rounded bg-white/90 px-2 py-1 text-small">{t("pickHint")}</div>
      ) : null}
    </div>
  );
}

/** Drawn without tiles: a flat projection of every point, so the picture is always there. */
function PlanView({ markers, circles, lines }: { markers: MapMarker[]; circles: MapCircle[]; lines: MapLine[] }) {
  const pts = [...markers.map((m) => [m.lat, m.lng]), ...circles.map((c) => [c.lat, c.lng]), ...lines.flatMap((l) => l.path)];
  if (!pts.length) return <div className="grid h-full place-items-center text-muted-foreground">—</div>;
  const lat0 = pts.reduce((s, p) => s + p[0], 0) / pts.length;
  const kx = Math.cos((lat0 * Math.PI) / 180);
  const xs = pts.map((p) => p[1] * kx), ys = pts.map((p) => p[0]);
  let minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
  const pad = Math.max(maxX - minX, maxY - minY, 0.004) * 0.12;
  // extra room at the bottom: the "plan view" and "open in Google Maps" labels sit there
  minX -= pad; maxX += pad; minY -= pad * 2.6; maxY += pad;
  const span = Math.max(maxX - minX, maxY - minY);
  const X = (lng: number) => ((lng * kx - minX) / span) * 1000;
  const Y = (lat: number) => ((maxY - lat) / span) * 1000;
  const mPerUnit = (span * 111320) / 1000;
  // group names above their circles; a name that would sit on another one moves up a line
  const placed: { x: number; y: number }[] = [];
  const labelAt = new Map<string, { x: number; y: number }>();
  for (const c of circles) {
    if (!c.title) continue;
    const x = X(c.lng);
    let y = Y(c.lat) - Math.max(16, c.radius / mPerUnit) - 6;
    while (placed.some((q) => Math.abs(q.x - x) < 70 && Math.abs(q.y - y) < 24)) y -= 26;
    placed.push({ x, y });
    labelAt.set(c.id, { x, y });
  }
  return (
    <svg viewBox={`0 0 1000 ${Math.max(400, ((maxY - minY) / span) * 1000)}`} className="h-full w-full bg-[#f6f8fb]" preserveAspectRatio="xMidYMid meet">
      {circles.map((c) => (
        <g key={c.id}>
          <circle cx={X(c.lng)} cy={Y(c.lat)} r={Math.max(14, c.radius / mPerUnit)} fill={c.color} fillOpacity={0.12}
                  stroke={c.color} strokeWidth={2.5} style={{ transition: "all .6s ease" }} />
          {c.title && labelAt.has(c.id) ? (
            <text x={labelAt.get(c.id)!.x} y={labelAt.get(c.id)!.y} textAnchor="middle" fontSize="22" fontWeight="700" fill="#14213d"
                  paintOrder="stroke" stroke="#ffffff" strokeWidth={5}>
              {c.title.split(" · ")[0]}
              <title>{c.title}</title>
            </text>
          ) : null}
        </g>
      ))}
      {lines.map((l) => (
        <polyline key={l.id} points={l.path.map(([a, b]) => `${X(b)},${Y(a)}`).join(" ")} fill="none" stroke={l.color ?? "#0b5cad"}
                  strokeWidth={4} strokeDasharray={l.dashed === false ? undefined : "10 6"} strokeLinejoin="round" opacity={0.8} />
      ))}
      {markers.filter((m) => m.kind !== "truck").map((m) => (
        <g key={m.id}>
          {m.pulse ? <circle cx={X(m.lng)} cy={Y(m.lat)} r={10} className="plan-pulse" fill="none" stroke={m.color ?? "#0b5cad"} strokeWidth={3} /> : null}
          <circle cx={X(m.lng)} cy={Y(m.lat)} r={m.kind === "house" ? 7 : 13} fill={m.color ?? "#0b5cad"}
                  stroke={m.kind === "hub" ? "#14213d" : "#fff"} strokeWidth={m.kind === "hub" ? 5 : 2} style={{ transition: "fill .6s ease" }}>
            {m.title ? <title>{m.title}</title> : null}
          </circle>
        </g>
      ))}
      {markers.filter((m) => m.kind === "truck").map((m) => (
        <g key={m.id} transform={`translate(${X(m.lng) - 27},${Y(m.lat) - 18}) scale(0.85)`} style={{ transition: "transform 1s linear" }}
           dangerouslySetInnerHTML={{ __html: TRUCK_SVG().replace('width="36" height="24"', 'width="64" height="42"') }} />
      ))}
    </svg>
  );
}
