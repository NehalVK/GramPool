"""SMS, spoken calls and in-app messages.

People without a smartphone get an SMS and a phone call when their bag is on the way and when it is delivered.
With TWILIO_CALL_MODE=say (the default) the call speaks the message in their language (Kannada, Hindi or English,
Google voices through Twilio's <Say>), digits one by one, twice; with "missed" it only rings, as before.
Providers: "console" (default: messages are written to the server log and the admin's message log, nothing is sent)
and "twilio" (TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM). Indian SMS also needs DLT template registration
with your provider before go-live.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import new_id, now
from app.models import Household, Notification, User

log = logging.getLogger("grampool.notify")

T = {
    "otp": {"en": "GramPool code: {code}. It works for 5 minutes. Never share it with anyone.",
            "kn": "GramPool ಕೋಡ್: {code}. ಇದು 5 ನಿಮಿಷ ಮಾತ್ರ. ಯಾರಿಗೂ ಹೇಳಬೇಡಿ.",
            "hi": "GramPool कोड: {code}. यह 5 मिनट चलेगा. इसे किसी को न बताएँ."},
    "paid": {"en": "GramPool: Rs {amount} is held safely for order {order}. It is paid out only after you get your bag.",
             "kn": "GramPool: ಆರ್ಡರ್ {order} ಗಾಗಿ ₹{amount} ಸುರಕ್ಷಿತವಾಗಿ ಹಿಡಿದಿಡಲಾಗಿದೆ. ಚೀಲ ನಿಮ್ಮ ಕೈ ಸೇರಿದ ಮೇಲೆ ಮಾತ್ರ ಪಾವತಿ.",
             "hi": "GramPool: ऑर्डर {order} के लिए ₹{amount} सुरक्षित रखे गए हैं. थैला मिलने के बाद ही भुगतान होगा."},
    "pay_link": {"en": "{helper} ordered for you on GramPool (Rs {amount}). Pay safely here: {link}",
                 "kn": "{helper} ಅವರು GramPool ನಲ್ಲಿ ನಿಮಗಾಗಿ ಆರ್ಡರ್ ಮಾಡಿದ್ದಾರೆ (₹{amount}). ಇಲ್ಲಿ ಸುರಕ್ಷಿತವಾಗಿ ಪಾವತಿಸಿ: {link}",
                 "hi": "{helper} ने GramPool पर आपके लिए ऑर्डर किया है (₹{amount}). यहाँ सुरक्षित भुगतान करें: {link}"},
    "frozen": {"en": "GramPool: a truck is confirmed for your area. Final price Rs {amount}, Rs {back} returned to you. "
                     "Your delivery code is {code}.",
               "kn": "GramPool: ನಿಮ್ಮ ಪ್ರದೇಶಕ್ಕೆ ಲಾರಿ ಖಚಿತವಾಗಿದೆ. ಅಂತಿಮ ಬೆಲೆ ₹{amount}, ₹{back} ನಿಮಗೆ ವಾಪಸ್. "
                     "ನಿಮ್ಮ ಡೆಲಿವರಿ ಕೋಡ್ {code}.",
               "hi": "GramPool: आपके इलाके के लिए ट्रक पक्का हो गया है. अंतिम कीमत ₹{amount}, ₹{back} आपको वापस. "
                     "आपका डिलीवरी कोड {code} है."},
    "out": {"en": "GramPool: your bag is on the truck and arrives around {eta}. Give code {code} to the driver.",
            "kn": "GramPool: ನಿಮ್ಮ ಚೀಲ ಲಾರಿಯಲ್ಲಿದೆ, ಸುಮಾರು {eta} ಕ್ಕೆ ಬರುತ್ತದೆ. ಚಾಲಕರಿಗೆ ಕೋಡ್ {code} ಹೇಳಿ.",
            "hi": "GramPool: आपका थैला ट्रक पर है, लगभग {eta} बजे पहुँचेगा. ड्राइवर को कोड {code} बताएँ."},
    "delivered": {"en": "GramPool: your bag was delivered and Rs {amount} was paid. Something wrong? Tell us within 2 days.",
                  "kn": "GramPool: ನಿಮ್ಮ ಚೀಲ ತಲುಪಿದೆ, ₹{amount} ಪಾವತಿಯಾಗಿದೆ. ಏನಾದರೂ ತೊಂದರೆ ಇದ್ದರೆ 2 ದಿನಗಳಲ್ಲಿ ತಿಳಿಸಿ.",
                  "hi": "GramPool: आपका थैला पहुँच गया और ₹{amount} का भुगतान हुआ. कोई दिक्कत? 2 दिन में बताएँ."},
    "refund": {"en": "GramPool: Rs {amount} has been returned to you. {reason}",
               "kn": "GramPool: ₹{amount} ನಿಮಗೆ ವಾಪಸ್ ಮಾಡಲಾಗಿದೆ. {reason}",
               "hi": "GramPool: ₹{amount} आपको वापस कर दिए गए हैं. {reason}"},
    "wait_ask": {"en": "GramPool: the truck for your area is not full yet. Open GramPool to wait 15 more days or take a "
                       "refund. No answer in 2 days means a refund.",
                 "kn": "GramPool: ನಿಮ್ಮ ಪ್ರದೇಶದ ಲಾರಿ ಇನ್ನೂ ತುಂಬಿಲ್ಲ. ಇನ್ನೂ 15 ದಿನ ಕಾಯಲು ಅಥವಾ ಹಣ ವಾಪಸ್ ಪಡೆಯಲು GramPool "
                       "ತೆರೆಯಿರಿ. 2 ದಿನಗಳಲ್ಲಿ ಉತ್ತರವಿಲ್ಲದಿದ್ದರೆ ಹಣ ವಾಪಸ್.",
                 "hi": "GramPool: आपके इलाके का ट्रक अभी भरा नहीं है. 15 दिन और रुकने या पैसे वापस लेने के लिए GramPool "
                       "खोलें. 2 दिन में जवाब न मिला तो पैसे वापस."},
    "nudge": {"en": "GramPool: houses near you are {pct}% of the way to door delivery. Order this week to help your "
                    "area get it.",
              "kn": "GramPool: ನಿಮ್ಮ ಹತ್ತಿರದ ಮನೆಗಳು ಮನೆ ಬಾಗಿಲಿಗೆ ಡೆಲಿವರಿಗೆ {pct}% ತಲುಪಿವೆ. ಈ ವಾರ ಆರ್ಡರ್ ಮಾಡಿ.",
              "hi": "GramPool: आपके पास के घर घर-तक डिलीवरी के {pct}% पर हैं. इस हफ़्ते ऑर्डर करें."},
    "po": {"en": "GramPool purchase order {po}: {units} units for truck run {run}. Please confirm in your seller account.",
           "kn": "GramPool ಖರೀದಿ ಆದೇಶ {po}: ಲಾರಿ {run} ಗಾಗಿ {units} ಘಟಕಗಳು. ನಿಮ್ಮ ಮಾರಾಟಗಾರ ಖಾತೆಯಲ್ಲಿ ದೃಢೀಕರಿಸಿ.",
           "hi": "GramPool खरीद आदेश {po}: ट्रक {run} के लिए {units} यूनिट. अपने विक्रेता खाते में पुष्टि करें."},
    "problem": {"en": "GramPool: we have your report about order {order}. Your money for those items stays held until "
                      "it is sorted out.",
                "kn": "GramPool: ಆರ್ಡರ್ {order} ಬಗ್ಗೆ ನಿಮ್ಮ ದೂರು ಸಿಕ್ಕಿದೆ. ಸರಿಯಾಗುವವರೆಗೆ ಆ ಸಾಮಾನುಗಳ ಹಣ ಹಿಡಿದಿಡಲಾಗಿದೆ.",
                "hi": "GramPool: ऑर्डर {order} के बारे में आपकी शिकायत मिली. हल होने तक उन चीज़ों के पैसे रुके रहेंगे."},
    "say_out": {"en": "Hello, this is GramPool. Your bag is on the truck and arrives around {eta}. "
                      "Your delivery code is {code_spoken}. Again, the code is {code_spoken}.",
                "kn": "ನಮಸ್ಕಾರ, ಇದು ಗ್ರಾಮ್‌ಪೂಲ್. ನಿಮ್ಮ ಚೀಲ ಲಾರಿಯಲ್ಲಿದೆ, ಸುಮಾರು {eta} ಕ್ಕೆ ಬರುತ್ತದೆ. "
                      "ಡೆಲಿವರಿ ಕೋಡ್ {code_spoken}. ಮತ್ತೊಮ್ಮೆ, ಕೋಡ್ {code_spoken}.",
                "hi": "नमस्ते, यह ग्रामपूल है। आपका थैला ट्रक पर है और लगभग {eta} बजे पहुँचेगा। "
                      "डिलीवरी कोड है {code_spoken}। फिर से, कोड {code_spoken}।"},
    "say_done": {"en": "Hello, this is GramPool. Your bag has been delivered and {amount} rupees were paid. Thank you.",
                 "kn": "ನಮಸ್ಕಾರ, ಇದು ಗ್ರಾಮ್‌ಪೂಲ್. ನಿಮ್ಮ ಚೀಲ ತಲುಪಿದೆ, {amount} ರೂಪಾಯಿ ಪಾವತಿಯಾಗಿದೆ. ಧನ್ಯವಾದಗಳು.",
                 "hi": "नमस्ते, यह ग्रामपूल है। आपका थैला पहुँच गया है और {amount} रुपये का भुगतान हुआ। धन्यवाद।"},
    "call_out": {"en": "Missed call: your bag is on the way", "kn": "ಮಿಸ್ಡ್ ಕಾಲ್: ನಿಮ್ಮ ಚೀಲ ಬರುತ್ತಿದೆ",
                 "hi": "मिस्ड कॉल: आपका थैला आ रहा है"},
    "call_done": {"en": "Missed call: your bag was delivered", "kn": "ಮಿಸ್ಡ್ ಕಾಲ್: ನಿಮ್ಮ ಚೀಲ ತಲುಪಿದೆ",
                  "hi": "मिस्ड कॉल: आपका थैला पहुँच गया"},
}


# Times of day the way they are said: "11:40 AM", "ಬೆಳಿಗ್ಗೆ 11:40", "सुबह 11:40" (India time). Not "11:40 AM ಕ್ಕೆ".
_DAYPART = {"kn": ((5, "ಬೆಳಿಗ್ಗೆ"), (12, "ಮಧ್ಯಾಹ್ನ"), (16, "ಸಂಜೆ"), (19, "ರಾತ್ರಿ")),
            "hi": ((5, "सुबह"), (12, "दोपहर"), (16, "शाम"), (19, "रात"))}


def clock(dt: datetime, lang: str) -> str:
    ist = dt + timedelta(hours=5, minutes=30)
    parts = _DAYPART.get(lang)
    if not parts:
        return ist.strftime("%I:%M %p").lstrip("0")
    word = next((w for h, w in reversed(parts) if ist.hour >= h), parts[-1][1])     # before 5 am: night
    return f"{word} {ist.hour % 12 or 12}:{ist.minute:02d}"


def render(template: str, lang: str, params: dict) -> str:
    t = T.get(template, {})
    text = t.get(lang) or t.get("en") or template
    if isinstance(params.get("eta"), datetime):
        params = {**params, "eta": clock(params["eta"], lang)}
    try:
        return text.format(**params)
    except (KeyError, IndexError):
        return text


def queue(db: Session, phone: str, template: str, lang: str, params: dict, *, channel: str = "sms",
          user_id: str | None = None, household_id: str | None = None, ref: str = "", urgent: bool = False) -> Notification:
    n = Notification(id=new_id("msg"), user_id=user_id, household_id=household_id, to_phone=phone or "",
                     channel=channel, template=template, lang=lang if lang in ("en", "kn", "hi") else "en",
                     body=render(template, lang, params), ref=ref,
                     status="sent" if channel == "app" else "queued")
    db.add(n)
    db.flush()
    if urgent and channel != "app":
        _send(n)
    return n


def tell_household(db: Session, hh: Household, template: str, params: dict, *, ref: str = "", call: str = "") -> None:
    """Reach the person this order is for, the way they asked: in the app, by SMS, and a phone call if wanted."""
    if hh.demo:            # sample households made by the admin's demo tools never get real messages
        return
    owner = db.get(User, hh.owner_id)
    lang = hh.language or (owner.language if owner else "en")
    if hh.kind == "self" and owner:
        queue(db, owner.phone, template, lang, params, channel="app", user_id=owner.id, household_id=hh.id, ref=ref)
        if owner.notify_sms and hh.notify != "app":
            queue(db, owner.phone, template, lang, params, user_id=owner.id, household_id=hh.id, ref=ref)
    else:
        if hh.phone:
            queue(db, hh.phone, template, lang, params, household_id=hh.id, ref=ref)
            if call and hh.notify == "sms_call":
                _call(db, hh.phone, call, lang, params, household_id=hh.id, ref=ref)
        if owner:      # the helper sees the same news in the app, in the helper's language
            queue(db, owner.phone, template, owner.language, params, channel="app", user_id=owner.id,
                  household_id=hh.id, ref=ref)
    if hh.kind == "self" and call and hh.notify == "sms_call" and owner:
        _call(db, owner.phone, call, lang, params, user_id=owner.id, household_id=hh.id, ref=ref)


def _call(db: Session, phone: str, call: str, lang: str, params: dict, **kw) -> Notification:
    """A phone call: spoken in the person's language (TWILIO_CALL_MODE=say) or a missed call ("missed")."""
    if settings.twilio_call_mode == "say":
        spoken = {**params, "code_spoken": " ".join(str(params.get("code", "")))}
        return queue(db, phone, call.replace("call_", "say_", 1), lang, spoken, channel="missed_call", **kw)
    return queue(db, phone, call, lang, {}, channel="missed_call", **kw)


VOICE_LANG = {"kn": "kn-IN", "hi": "hi-IN", "en": "en-IN"}


def twiml_for(n: Notification) -> str:
    """What the call does: speak the message twice in the person's language, or just ring and hang up."""
    if not n.template.startswith("say_"):
        return "<Response><Hangup/></Response>"
    from xml.sax.saxutils import escape, quoteattr
    voice = {"kn": settings.twilio_voice_kn, "hi": settings.twilio_voice_hi}.get(n.lang, settings.twilio_voice_en)
    say = f"<Say language={quoteattr(VOICE_LANG.get(n.lang, 'en-IN'))} voice={quoteattr(voice)}>{escape(n.body)}</Say>"
    return f'<Response><Pause length="1"/>{say}<Pause length="1"/>{say}</Response>'


def _send(n: Notification) -> None:
    provider = settings.sms_provider
    n.provider = provider
    if provider == "twilio" and settings.twilio_sid and settings.twilio_token and settings.twilio_from:
        from app.integrations import core
        base = f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_sid}"
        auth = (settings.twilio_sid, settings.twilio_token)
        if n.channel == "missed_call":
            r = core.call("twilio", "POST", f"{base}/Calls.json", auth=auth, timeout=10.0, force=True, data={
                "To": n.to_phone, "From": settings.twilio_from, "Timeout": "25", "Twiml": twiml_for(n)})
        else:
            r = core.call("twilio", "POST", f"{base}/Messages.json", auth=auth, timeout=10.0, force=True, data={
                "To": n.to_phone, "From": settings.twilio_from, "Body": n.body})
        if r is not None and r.status < 300:
            n.status, n.sent_at = "sent", now()
        elif r is not None:
            msg = r.body.get("message") if isinstance(r.body, dict) else str(r.body)
            n.status, n.error = "failed", f"{r.status} {str(msg)[:150]}"
        else:
            n.status, n.error = "failed", "Twilio could not be reached"
        return
    log.info("[%s to %s] %s", n.channel.upper(), _mask(n.to_phone), n.body if n.template != "otp" else "(sign-in code)")
    n.status, n.sent_at, n.provider = "logged", now(), "console"


def _mask(phone: str) -> str:
    return (phone[:-6] + "••••" + phone[-2:]) if len(phone) > 6 else phone


def send_pending(db: Session, limit: int = 50) -> int:
    rows = list(db.scalars(select(Notification).where(Notification.status == "queued")
                           .order_by(Notification.created_at).limit(limit)))
    for n in rows:
        _send(n)
    return len(rows)


def inbox(db: Session, user: User, limit: int = 30) -> list[dict]:
    rows = db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.channel == "app")
                      .order_by(Notification.created_at.desc()).limit(limit))
    from app.db import iso
    return [{"id": n.id, "template": n.template, "body": n.body, "ref": n.ref, "read": n.status == "read",
             "at": iso(n.created_at)} for n in rows]
