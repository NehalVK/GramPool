/** A payment link from SMS: the person a helper ordered for pays from their own phone, no account needed. */
import { CheckCircle2, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { LangSwitch, Notice, SpeakButton, Spinner, TestModeBadge } from "@/components/common";
import { PackGlyph, ProductEmoji } from "@/components/kit";
import { Button } from "@/components/ui/button";
import { get, post } from "@/lib/api";
import { explain } from "@/lib/auth";
import { inr } from "@/lib/format";
import { C, dict, useLang, useT, type Lang } from "@/lib/i18n";
import { S } from "@/pages/shop/words";

const W = dict({
  title: ["Groceries ordered for {name}", "{name} ಅವರಿಗಾಗಿ ಆರ್ಡರ್ ಮಾಡಿದ ಸಾಮಾನು", "{name} के लिए ऑर्डर किया गया सामान"],
  say: ["Groceries ordered for {name}. At most {amount} rupees. The money is held safely until the bag reaches you.",
    "{name} ಅವರಿಗಾಗಿ ಆರ್ಡರ್. ಹೆಚ್ಚೆಂದರೆ {amount} ರೂಪಾಯಿ. ಚೀಲ ತಲುಪುವವರೆಗೆ ಹಣ ಸುರಕ್ಷಿತ.",
    "{name} के लिए ऑर्डर. ज़्यादा से ज़्यादा {amount} रुपये. थैला पहुँचने तक पैसे सुरक्षित."],
  done: ["Paid. The money is held safely until the bag reaches you. You will get an SMS when it is on the way.",
    "ಪಾವತಿಯಾಗಿದೆ. ಚೀಲ ತಲುಪುವವರೆಗೆ ಹಣ ಸುರಕ್ಷಿತ. ಚೀಲ ಬರುವಾಗ SMS ಬರುತ್ತದೆ.",
    "भुगतान हो गया. थैला पहुँचने तक पैसे सुरक्षित. थैला आते समय SMS आएगा."],
});

export default function PayLink() {
  const t = useT(W);
  const ts = useT(S);
  const tc = useT(C);
  const { lang, setLang } = useLang();
  const { token } = useParams();
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState("");
  const [paid, setPaid] = useState(false);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    get(`/api/pay/${token}`).then((d) => {
      setData(d);
      try {
        if (!localStorage.getItem("gp.lang") && d.language) setLang(d.language as Lang);
      } catch {
        /* ignore */
      }
    }).catch((e) => setErr(explain(e, lang)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);
  return (
    <div className="hh min-h-dvh bg-surface">
      <header className="border-b bg-white">
        <div className="mx-auto flex max-w-lg items-center justify-between px-4 py-3">
          <div className="text-h3 font-bold">{tc("appName")}</div>
          <LangSwitch compact />
        </div>
      </header>
      <main className="mx-auto max-w-lg space-y-4 px-4 py-6">
        {err ? <Notice tone="error">{err}</Notice> : null}
        {!data && !err ? <Spinner /> : null}
        {data ? (
          <>
            <h1 className="text-h2 font-bold">{t("title", { name: data.for })}</h1>
            <p className="text-muted-foreground">{data.place}</p>
            <SpeakButton text={t("say", { name: data.for, amount: data.total_rs })} />
            <div className="divide-y rounded-md border bg-white px-3">
              {data.lines.map((l: any) => (
                <div key={l.sku_id} className="flex items-center gap-3 py-2.5">
                  <PackGlyph icon={l.icon} color={l.color} size="sm" type={l.type_id} pack={l.container} />
                  <div className="flex-1"><div className="font-semibold"><ProductEmoji type={l.type_id} />{l.name}</div><div className="text-small text-muted-foreground">{l.pack} · {l.qty} ×</div></div>
                  <div className="num">{inr(l.ceiling_rs * l.qty)}</div>
                </div>
              ))}
            </div>
            {paid ? (
              <Notice tone="ok"><CheckCircle2 className="mr-1 inline h-5 w-5" />{t("done")}</Notice>
            ) : (
              <>
                <p className="text-body-lg">{ts("payBody", { amount: inr(data.total_rs) })}</p>
                <p className="font-semibold">{ts("payNoPin")}</p>
                <TestModeBadge />
                <Button size="xl" className="w-full" disabled={busy} onClick={async () => {
                  setBusy(true);
                  try {
                    await post(`/api/pay/${token}`);
                    setPaid(true);
                  } catch (e) {
                    setErr(explain(e, lang));
                  } finally {
                    setBusy(false);
                  }
                }}>
                  <ShieldCheck className="h-5 w-5" /> {ts("pay", { amount: inr(data.total_rs) })}
                </Button>
              </>
            )}
          </>
        ) : null}
      </main>
    </div>
  );
}
