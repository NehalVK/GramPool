/** Weather for delivery days (Open-Meteo, fetched by the server's background worker): a card for the hub, a small
 *  chip for the admin's hub list, and a note on the buyer's truck card when rain may slow the truck. */
import { Cloud, CloudDrizzle, CloudFog, CloudLightning, CloudRain, CloudSun, Snowflake, Sun, Thermometer, Wind, type LucideIcon } from "lucide-react";
import { dict, useLang, useT } from "@/lib/i18n";
import { cn } from "@/lib/utils";

export type WxDay = {
  date: string; code: number | null; kind: string; tmax: number | null; tmin: number | null; rain_mm: number | null;
  rain_prob: number | null; wind_kmh: number | null; alerts: { code: string; level: string }[]; stale?: boolean;
};
export type Forecast = { source: string; current: { temp_c: number | null; kind: string }; days: WxDay[]; stale?: boolean };

const W = dict({
  title: ["Weather for deliveries", "ಡೆಲಿವರಿಗೆ ಹವಾಮಾನ", "डिलीवरी के लिए मौसम"],
  today: ["Today", "ಇಂದು", "आज"],
  tomorrow: ["Tomorrow", "ನಾಳೆ", "कल"],
  now: ["Now {t}°", "ಈಗ {t}°", "अभी {t}°"],
  rainChance: ["Rain {p}%", "ಮಳೆ {p}%", "बारिश {p}%"],
  source: ["Weather: Open-Meteo", "ಹವಾಮಾನ: Open-Meteo", "मौसम: Open-Meteo"],
  old: ["(last known: the weather service is not answering)", "(ಕೊನೆಯ ಮಾಹಿತಿ: ಹವಾಮಾನ ಸೇವೆ ಉತ್ತರಿಸುತ್ತಿಲ್ಲ)",
    "(आखिरी जानकारी: मौसम सेवा जवाब नहीं दे रही)"],
  noWeather: ["Weather is not available yet", "ಹವಾಮಾನ ಮಾಹಿತಿ ಇನ್ನೂ ಸಿಗಲಿಲ್ಲ", "मौसम की जानकारी अभी उपलब्ध नहीं"],
  allClear: ["No weather trouble expected for today's truck.", "ಇಂದಿನ ಲಾರಿಗೆ ಹವಾಮಾನ ತೊಂದರೆ ಇಲ್ಲ.", "आज के ट्रक के लिए मौसम की कोई परेशानी नहीं."],
  k_clear: ["Clear", "ಶುಭ್ರ", "साफ़"], k_partly: ["Partly cloudy", "ಭಾಗಶಃ ಮೋಡ", "आंशिक बादल"],
  k_cloudy: ["Cloudy", "ಮೋಡ", "बादल"], k_fog: ["Fog", "ಮಂಜು", "कोहरा"], k_drizzle: ["Drizzle", "ತುಂತುರು ಮಳೆ", "बूंदाबांदी"],
  k_rain: ["Rain", "ಮಳೆ", "बारिश"], k_heavy_rain: ["Heavy rain", "ಭಾರಿ ಮಳೆ", "भारी बारिश"], k_snow: ["Snow", "ಹಿಮ", "बर्फ़"],
  k_storm: ["Thunderstorm", "ಗುಡುಗು ಸಹಿತ ಮಳೆ", "आंधी-तूफ़ान"], k_unknown: ["—", "—", "—"],
  a_storm: ["Thunderstorm likely: keep the truck off open roads in lightning and check bags are sealed.",
    "ಗುಡುಗು ಸಾಧ್ಯತೆ: ಸಿಡಿಲಿನಲ್ಲಿ ಬಯಲು ರಸ್ತೆಯಲ್ಲಿ ನಿಲ್ಲಬೇಡಿ, ಚೀಲಗಳು ಸೀಲ್ ಆಗಿವೆಯೇ ನೋಡಿ.",
    "आंधी-तूफ़ान की संभावना: बिजली चमकने पर खुली सड़क पर न रुकें, थैले सील हैं यह देखें."],
  a_heavy_rain: ["Heavy rain likely: cover every bag, load paper and flour last, expect delays.",
    "ಭಾರಿ ಮಳೆ ಸಾಧ್ಯತೆ: ಎಲ್ಲಾ ಚೀಲ ಮುಚ್ಚಿ, ಹಿಟ್ಟು-ಕಾಗದ ಕೊನೆಗೆ ಲೋಡ್ ಮಾಡಿ, ತಡವಾಗಬಹುದು.",
    "भारी बारिश की संभावना: हर थैला ढकें, आटा और कागज़ आखिर में लोड करें, देर हो सकती है."],
  a_rain: ["Rain likely: keep a tarpaulin over the bags.", "ಮಳೆ ಸಾಧ್ಯತೆ: ಚೀಲಗಳ ಮೇಲೆ ತಾಡಪತ್ರಿ ಹಾಕಿ.",
    "बारिश की संभावना: थैलों पर तिरपाल रखें."],
  a_heat: ["Very hot: keep fruits and vegetables in the shade and deliver them first.",
    "ತುಂಬಾ ಬಿಸಿಲು: ಹಣ್ಣು ತರಕಾರಿ ನೆರಳಿನಲ್ಲಿಡಿ, ಮೊದಲು ತಲುಪಿಸಿ.", "बहुत गर्मी: फल-सब्ज़ी छाँव में रखें और पहले पहुँचाएँ."],
  a_wind: ["Strong wind: tie down the load.", "ಜೋರು ಗಾಳಿ: ಸರಕನ್ನು ಕಟ್ಟಿ.", "तेज़ हवा: माल को बाँधकर रखें."],
  buyerRain: ["Rain is likely on the route today, so your bag may be a little late.",
    "ಇಂದು ದಾರಿಯಲ್ಲಿ ಮಳೆ ಸಾಧ್ಯತೆ, ನಿಮ್ಮ ಚೀಲ ಸ್ವಲ್ಪ ತಡವಾಗಬಹುದು.", "आज रास्ते में बारिश की संभावना है, आपका थैला थोड़ा देर से आ सकता है."],
  buyerAllowance: ["The time shown already includes {p}% extra for the rain.", "ತೋರಿಸಿದ ಸಮಯದಲ್ಲಿ ಮಳೆಗಾಗಿ {p}% ಹೆಚ್ಚು ಸಮಯ ಸೇರಿದೆ.",
    "दिखाए गए समय में बारिश के लिए {p}% ज़्यादा समय जोड़ा गया है."],
  road: ["Times use real road distances.", "ಸಮಯವನ್ನು ನಿಜವಾದ ರಸ್ತೆ ದೂರದಿಂದ ಲೆಕ್ಕಿಸಲಾಗಿದೆ.", "समय असली सड़क की दूरी से निकाला गया है."],
});

const ICON: Record<string, LucideIcon> = { clear: Sun, partly: CloudSun, cloudy: Cloud, fog: CloudFog, drizzle: CloudDrizzle,
  rain: CloudRain, heavy_rain: CloudRain, snow: Snowflake, storm: CloudLightning, unknown: Cloud };

function useDayName() {
  const t = useT(W);
  const { lang } = useLang();
  return (date: string, i: number) => {
    if (i === 0) return t("today");
    if (i === 1) return t("tomorrow");
    try {
      return new Intl.DateTimeFormat(`${lang}-IN`, { weekday: "short" }).format(new Date(`${date}T12:00:00`));
    } catch {
      return date;
    }
  };
}

const r0 = (x: number | null | undefined) => (x == null ? "—" : Math.round(x));

export function WeatherCard({ forecast, className }: { forecast: Forecast | null | undefined; className?: string }) {
  const t = useT(W);
  const dayName = useDayName();
  if (!forecast || !forecast.days?.length) {
    return <div className={cn("rounded-md border bg-white p-4 text-muted-foreground", className)}>{t("noWeather")}</div>;
  }
  const today = forecast.days[0];
  const Icon = ICON[today.kind] ?? Cloud;
  const severe = today.alerts.some((a) => a.level === "high");
  return (
    <section className={cn("rounded-md border bg-white p-4", severe && "border-warning", className)} aria-label={t("title")}>
      <div className="flex flex-wrap items-center gap-4">
        <div className={cn("grid h-14 w-14 place-items-center rounded-md", severe ? "bg-warning-soft text-[#7a3d06]" : "bg-primary-soft text-primary")}>
          <Icon className="h-8 w-8" aria-hidden />
        </div>
        <div className="min-w-[11rem] flex-1">
          <div className="text-small font-semibold text-muted-foreground">{t("title")} · {t("today")}</div>
          <div className="text-h3 font-bold">{t(`k_${today.kind}` as keyof typeof W)} · {r0(today.tmax)}° / {r0(today.tmin)}°</div>
          <div className="text-muted-foreground">
            {today.rain_prob != null ? t("rainChance", { p: today.rain_prob }) : null}
            {forecast.current?.temp_c != null ? ` · ${t("now", { t: r0(forecast.current.temp_c) })}` : null}
          </div>
        </div>
        <div className="flex gap-2">
          {forecast.days.slice(1, 3).map((d, i) => {
            const I = ICON[d.kind] ?? Cloud;
            return (
              <div key={d.date} className="w-20 rounded-md bg-surface px-2 py-1.5 text-center" title={t(`k_${d.kind}` as keyof typeof W)}>
                <div className="text-small font-semibold">{dayName(d.date, i + 1)}</div>
                <I className="mx-auto h-5 w-5 text-muted-foreground" aria-hidden />
                <div className="text-small num">{r0(d.tmax)}° · {d.rain_prob ?? 0}%</div>
              </div>
            );
          })}
        </div>
      </div>
      <ul className="mt-3 space-y-1.5">
        {today.alerts.length ? today.alerts.map((a) => (
          <li key={a.code} className={cn("flex items-start gap-2 rounded px-2.5 py-1.5", a.level === "high" ? "bg-warning-soft text-[#7a3d06]" : "bg-surface")}>
            {a.code === "heat" ? <Thermometer className="mt-0.5 h-4 w-4 shrink-0" /> : a.code === "wind" ? <Wind className="mt-0.5 h-4 w-4 shrink-0" /> :
              <CloudRain className="mt-0.5 h-4 w-4 shrink-0" />}
            <span>{t(`a_${a.code}` as keyof typeof W)}</span>
          </li>
        )) : <li className="text-success">{t("allClear")}</li>}
      </ul>
      <p className="mt-2 text-small text-muted-foreground">
        {t("source")} {forecast.stale ? t("old") : null}
      </p>
    </section>
  );
}

export function WeatherChip({ day }: { day: WxDay | null | undefined }) {
  const t = useT(W);
  if (!day) return <span className="text-small text-muted-foreground">—</span>;
  const Icon = ICON[day.kind] ?? Cloud;
  const warn = day.alerts.some((a) => a.level === "high");
  return (
    <span className={cn("inline-flex items-center gap-1 rounded px-2 py-0.5 text-small font-semibold", warn ? "bg-warning-soft text-[#7a3d06]" : "bg-surface")}
          title={`${t(`k_${day.kind}` as keyof typeof W)}${day.alerts.length ? " · " + day.alerts.map((a) => t(`a_${a.code}` as keyof typeof W)).join(" ") : ""}`}>
      <Icon className="h-4 w-4" aria-hidden /> {r0(day.tmax)}° · {day.rain_prob ?? 0}%
    </span>
  );
}

export function WeatherNote({ weather, timing }: { weather?: WxDay | null; timing?: { road: boolean; allowance_pct: number } | null }) {
  const t = useT(W);
  const rain = !!weather?.alerts?.some((a) => ["rain", "heavy_rain", "storm"].includes(a.code));
  if (!rain && !timing?.road) return null;
  return (
    <div className="space-y-1 rounded-md bg-surface px-3 py-2 text-small">
      {rain ? <p className="flex items-start gap-2"><CloudRain className="mt-0.5 h-4 w-4 shrink-0 text-primary" />{t("buyerRain")}</p> : null}
      {rain && timing?.allowance_pct ? <p className="pl-6">{t("buyerAllowance", { p: timing.allowance_pct })}</p> : null}
      {timing?.road ? <p className="text-muted-foreground">{t("road")}</p> : null}
    </div>
  );
}
