/** The batch checker, made simple: one price per item for everyone on the truck, every allocation under a batch ID,
 *  and whether the records are intact. Nobody's name is shown. */
import { ArrowLeft, CheckCircle2, ChevronRight, XCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { LangSwitch, Notice, SpeakButton, Spinner } from "@/components/common";
import { EmptyState, PackGlyph, ProductEmoji } from "@/components/kit";
import { Button } from "@/components/ui/button";
import { get } from "@/lib/api";
import { explain, HOME, useAuth } from "@/lib/auth";
import { inr, when } from "@/lib/format";
import { C, dict, useLang, useT } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const W = dict({
  title: ["Check prices and fairness", "ಬೆಲೆ ಮತ್ತು ನ್ಯಾಯ ಪರಿಶೀಲಿಸಿ", "कीमत और निष्पक्षता जाँचें"],
  intro: ["Everyone on the same truck pays the same price for the same item. Here is every price and every bag, without names.",
    "ಒಂದೇ ಲಾರಿಯಲ್ಲಿ ಎಲ್ಲರೂ ಒಂದೇ ಸಾಮಾನಿಗೆ ಒಂದೇ ಬೆಲೆ ಕೊಡುತ್ತಾರೆ. ಇಲ್ಲಿ ಎಲ್ಲಾ ಬೆಲೆ ಮತ್ತು ಎಲ್ಲಾ ಚೀಲಗಳು, ಹೆಸರಿಲ್ಲದೆ.",
    "एक ट्रक पर सब एक चीज़ की एक ही कीमत देते हैं. यहाँ हर कीमत और हर थैला है, बिना नाम के."],
  run: ["Truck {n}", "ಲಾರಿ {n}", "ट्रक {n}"],
  noRuns: ["No trucks yet for your orders", "ನಿಮ್ಮ ಆರ್ಡರ್‌ಗಳಿಗೆ ಇನ್ನೂ ಲಾರಿ ಇಲ್ಲ", "आपके ऑर्डर के लिए अभी कोई ट्रक नहीं"],
  intact: ["All records are intact", "ಎಲ್ಲಾ ದಾಖಲೆಗಳು ಸರಿಯಾಗಿವೆ", "सभी रिकॉर्ड सही हैं"],
  intactHint: ["{n} records checked: none has been changed.", "{n} ದಾಖಲೆಗಳನ್ನು ಪರಿಶೀಲಿಸಲಾಗಿದೆ: ಯಾವುದೂ ಬದಲಾಗಿಲ್ಲ.",
    "{n} रिकॉर्ड जाँचे गए: कोई नहीं बदला."],
  broken: ["Records were changed: tell GramPool support", "ದಾಖಲೆಗಳು ಬದಲಾಗಿವೆ: GramPool ಸಹಾಯಕ್ಕೆ ತಿಳಿಸಿ",
    "रिकॉर्ड बदले गए हैं: GramPool सहायता को बताएँ"],
  yours: ["Your batch ID: {id}", "ನಿಮ್ಮ ಬ್ಯಾಚ್ ಐಡಿ: {id}", "आपका बैच आईडी: {id}"],
  prices: ["One price for everyone on this truck", "ಈ ಲಾರಿಯಲ್ಲಿ ಎಲ್ಲರಿಗೂ ಒಂದೇ ಬೆಲೆ", "इस ट्रक पर सबके लिए एक कीमत"],
  item: ["Item", "ಸಾಮಾನು", "चीज़"],
  price: ["Price", "ಬೆಲೆ", "कीमत"],
  shop: ["Village shop", "ಊರ ಅಂಗಡಿ", "गाँव की दुकान"],
  bags: ["Every bag on this truck", "ಈ ಲಾರಿಯ ಎಲ್ಲಾ ಚೀಲಗಳು", "इस ट्रक के सभी थैले"],
  show: ["Show all {n}", "ಎಲ್ಲಾ {n} ತೋರಿಸಿ", "सभी {n} दिखाएँ"],
  you: ["You", "ನೀವು", "आप"],
  say: ["Truck {n}. {ok}. Everyone pays the same price for the same item.", "ಲಾರಿ {n}. {ok}. ಎಲ್ಲರೂ ಒಂದೇ ಸಾಮಾನಿಗೆ ಒಂದೇ ಬೆಲೆ ಕೊಡುತ್ತಾರೆ.",
    "ट्रक {n}. {ok}. सब एक चीज़ की एक ही कीमत देते हैं."],
});

export default function Check() {
  const t = useT(W);
  const tc = useT(C);
  const { lang } = useLang();
  const { me } = useAuth();
  const { runId } = useParams();
  const nav = useNavigate();
  const [runs, setRuns] = useState<any[] | null>(null);
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState("");
  const [all, setAll] = useState(false);
  useEffect(() => {
    setErr("");
    if (runId) get(`/api/check/runs/${runId}`).then(setData).catch((e) => setErr(explain(e, lang)));
    else get("/api/check/runs").then((r) => setRuns(r.runs)).catch((e) => setErr(explain(e, lang)));
  }, [runId, lang]);
  const back = me ? HOME[me.role] : "/";
  return (
    <div className="hh min-h-dvh bg-surface">
      <header className="border-b bg-white">
        <div className="mx-auto flex max-w-2xl items-center gap-2 px-3 py-2.5">
          <Button variant="ghost" size="icon" onClick={() => (runId ? nav("/check") : nav(back))} aria-label={tc("back")}><ArrowLeft className="h-5 w-5" /></Button>
          <div className="flex-1 truncate text-h3 font-bold">{t("title")}</div>
          <LangSwitch compact />
        </div>
      </header>
      <main className="mx-auto max-w-2xl space-y-4 px-3 py-4">
        <p className="text-muted-foreground">{t("intro")}</p>
        {err ? <Notice tone="error">{err}</Notice> : null}
        {!runId ? (
          !runs ? <Spinner /> : runs.length ? (
            <div className="grid gap-2">
              {runs.map((r) => (
                <Link key={r.id} to={`/check/${r.id}`} className="flex items-center justify-between rounded-md border bg-white p-3 hover:border-primary">
                  <span><b>{t("run", { n: r.number })}</b> <span className="text-small text-muted-foreground">· {when(r.created_at)}</span></span>
                  <ChevronRight className="h-5 w-5" />
                </Link>
              ))}
            </div>
          ) : <EmptyState title={t("noRuns")} />
        ) : !data ? (!err ? <Spinner /> : null) : (
          <>
            <div className={cn("flex items-center gap-3 rounded-md p-4", data.records.ok ? "bg-success-soft" : "bg-danger-soft")}>
              {data.records.ok ? <CheckCircle2 className="h-9 w-9 text-success" /> : <XCircle className="h-9 w-9 text-destructive" />}
              <div>
                <div className="text-h3 font-bold">{data.records.ok ? t("intact") : t("broken")}</div>
                {data.records.ok ? <div className="text-small">{t("intactHint", { n: data.records.count })}</div> : null}
              </div>
            </div>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h1 className="text-h2 font-bold">{t("run", { n: data.run.number })}</h1>
              <SpeakButton text={t("say", { n: data.run.number, ok: data.records.ok ? t("intact") : t("broken") })} />
            </div>
            {data.mine.map((id: string) => <div key={id} className="board px-4 py-2 text-h3 font-bold">{t("yours", { id })}</div>)}
            <section className="rounded-md border bg-white">
              <h2 className="border-b px-4 py-2.5 font-bold">{t("prices")}</h2>
              <div className="divide-y">
                {data.prices.map((p: any) => (
                  <div key={p.sku_id} className="flex items-center gap-3 px-4 py-2.5">
                    <PackGlyph icon={p.icon} color={p.color} size="sm" type={p.type_id} pack={p.container} />
                    <div className="min-w-0 flex-1"><div className="font-semibold"><ProductEmoji type={p.type_id} />{p.name}</div><div className="text-small text-muted-foreground">{p.pack}</div></div>
                    <div className="text-right num">
                      <div className="font-bold">{inr(p.final_rs)}</div>
                      {p.local_rs ? <div className="text-small text-muted-foreground">{t("shop")} <s>{inr(p.local_rs)}</s></div> : null}
                    </div>
                  </div>
                ))}
              </div>
            </section>
            <section className="rounded-md border bg-white">
              <h2 className="border-b px-4 py-2.5 font-bold">{t("bags")}</h2>
              <div className="grid grid-cols-2 gap-px bg-border sm:grid-cols-3">
                {(all ? data.allocations : data.allocations.filter((a: any) => a.mine).concat(data.allocations.filter((a: any) => !a.mine).slice(0, 8)))
                  .map((a: any) => (
                    <div key={a.batch_id} className={cn("bg-white px-3 py-2 num", a.mine && "bg-board-soft")}>
                      <div className="font-bold tracking-wide">{a.batch_id} {a.mine ? <span className="text-small">· {t("you")}</span> : null}</div>
                      <div className="text-small text-muted-foreground">{a.items} × · {inr(a.total_rs)}</div>
                    </div>
                  ))}
              </div>
              {!all && data.allocations.length > 9 ? (
                <Button variant="quiet" className="w-full" onClick={() => setAll(true)}>{t("show", { n: data.allocations.length })}</Button>
              ) : null}
            </section>
          </>
        )}
      </main>
    </div>
  );
}
