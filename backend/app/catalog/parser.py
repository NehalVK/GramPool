"""Voice-to-ledger parser (README 5.3): Kannada, Hindi, English and code-mixed speech, rural units, brands.

It never guesses. Each clause goes through catalogue search, which only accepts words that name a product or a
brand. When more than one SKU fits, the parser narrows the choice only with what the household itself has
done: a SKU already in this fortnight's row, then the SKU it usually buys. If that still leaves more than one,
it asks "Which one?" with the options. A pack size that cannot be made from whole packs is asked about, never
rounded. Works on native script and on romanised transcripts.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field

from app.catalog.lexicon import indic, norm
from app.catalog.search import CatalogIndex

REMOVE = ["hata do", "hatao", "hata", "hatado", "remove", "beda", "bedaa", "tegi", "tegedu", "tegedubidi", "cancel",
          "nikal", "nikalo", "nahi chahiye", "nahin chahiye", "ಬೇಡ", "ತೆಗೆ", "ತೆಗೆದು", "हटा", "हटाओ", "हटा दो",
          "नहीं चाहिए", "निकालो", "delete"]
SPLIT = ["aadha aadha", "adha adha", "ardha ardha", "arda arda", "half half", "50 50", "fifty fifty", "आधा आधा",
         "ಅರ್ಧ ಅರ್ಧ", "split", "baant", "batwara", "hanchi", "hanchiko", "ಹಂಚಿ"]
WITH = ["ke saath", "ke sath", "saath", "sath", "jote", "jothe", "jotege", "with", "ಜೊತೆ", "ಜೊತೆಗೆ", "के साथ", "साथ"]
CLAUSE_WORDS = ["aur", "and", "mattu", "matthe", "matte", "phir", "plus", "और", "ಮತ್ತು", "ಮತ್ತೆ"]

ASKS = {
    "which": {"en": "Which {name}? {opts}", "kn": "ಯಾವ {name}? {opts}", "hi": "कौन सा {name}? {opts}"},
    "which_remove": {"en": "Which {name} should I remove? {opts}", "kn": "ಯಾವ {name} ತೆಗೆಯಲಿ? {opts}",
                     "hi": "कौन सा {name} हटाऊँ? {opts}"},
    "pack": {"en": "{name} comes as {packs}. Did you mean {sug}?", "kn": "{name} {packs} ಆಗಿ ಬರುತ್ತದೆ. {sug} ಬೇಕೆ?",
             "hi": "{name} {packs} में आता है। क्या {sug} चाहिए?"},
    "half": {"en": "Half a {name} sack needs a neighbour to share it. Who will take the other half?",
             "kn": "ಅರ್ಧ {name} ಚೀಲಕ್ಕೆ ಇನ್ನೊಬ್ಬರು ಬೇಕು. ಉಳಿದ ಅರ್ಧ ಯಾರು ತೆಗೆದುಕೊಳ್ಳುತ್ತಾರೆ?",
             "hi": "आधी {name} बोरी के लिए एक पड़ोसी चाहिए। दूसरा आधा कौन लेगा?"},
    "split_who": {"en": "Who do you want to split the {name} sack with?", "kn": "{name} ಚೀಲವನ್ನು ಯಾರ ಜೊತೆ ಹಂಚುತ್ತೀರಿ?",
                  "hi": "{name} की बोरी किसके साथ बाँटनी है?"},
    "split_only": {"en": "Only a sack can be split 50/50 ({name} is not a sack).",
                   "kn": "ಚೀಲ ಮಾತ್ರ ಅರ್ಧ-ಅರ್ಧ ಹಂಚಬಹುದು ({name} ಚೀಲವಲ್ಲ).", "hi": "सिर्फ़ बोरी आधी-आधी बँट सकती है ({name} बोरी नहीं है)।"},
}


@dataclass
class Edit:
    item_id: str
    op: str                  # add | set | split
    qty: float
    heard: str
    partner_id: str | None = None
    why: str = ""            # how the SKU was chosen: only | row | usual | named


@dataclass
class Result:
    edits: list[Edit] = field(default_factory=list)
    questions: list[dict] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)


def _clauses(text: str) -> list[str]:
    out = []
    for piece in re.split(r"[,;\n।]+|\.(?=\s|$)", text or ""):
        cur: list[str] = []
        for tok in norm(piece).split():
            if tok in CLAUSE_WORDS:
                if cur:
                    out.append(" ".join(cur))
                cur = []
            else:
                cur.append(tok)
        if cur:
            out.append(" ".join(cur))
    return out


class Parser:
    def __init__(self, items: list, members: list[dict] | None = None, usual: dict | None = None,
                 row: dict | None = None, lang: str = "en", index: CatalogIndex | None = None):
        self.index = index or CatalogIndex(items)
        self.items = {i.id: i for i in items}
        self.members = members or []
        self.usual = {k: v for k, v in (usual or {}).items() if v}
        self.row = {k: v for k, v in (row or {}).items() if v}
        self.lang = lang if lang in ("en", "kn", "hi") else "en"

    # ---------------------------------------------------------------- helpers
    def _member(self, toks: list[str]) -> dict | None:
        for m in self.members:
            first = m["name"].lower().split()[0]
            for t in toks:
                if t == first or (len(first) >= 4 and difflib.SequenceMatcher(None, t, first).ratio() >= 0.84):
                    return m
        return None

    def _label(self, item) -> str:
        return self.index.label(item, self.lang)

    def _options(self, items: list, qty: dict | None = None) -> list[dict]:
        out = []
        for i in items[:6]:
            out.append({"item_id": i.id, "label": self._label(i), "name": i.name.get(self.lang) or i.name["en"], "type_id": i.type_id,
                        "qty": (qty or {}).get(i.id, 1), "usual": i.id in self.usual, "in_row": i.id in self.row})
        return out

    def _narrow(self, cands: list, remove: bool) -> tuple[list, str]:
        """Use only the household's own history to narrow a choice: its row first, then its usual."""
        if len(cands) == 1:
            return cands, "only"
        in_row = [i for i in cands if i.id in self.row]
        if len(in_row) == 1:
            return in_row, "row"
        if remove:
            return (in_row or cands), ""
        usual = [i for i in cands if i.id in self.usual]
        if len(usual) == 1:
            return usual, "usual"
        return cands, ""

    # ---------------------------------------------------------------- parse
    def parse(self, text: str, self_id: str | None = None) -> Result:
        res = Result()
        for clause in _clauses(text):
            if clause.strip():
                self._clause(clause.strip(), res, self_id)
        return res

    def _clause(self, clause: str, res: Result, self_id: str | None) -> None:
        toks = clause.split()
        joined = " " + clause + " "
        remove = any(f" {r} " in joined or (indic(r) and r in clause) for r in REMOVE)
        split = any(f" {s} " in joined for s in SPLIT)
        # strip the remove/split/with words before searching so that they are never read as products
        drop = set()
        for phrase in REMOVE + SPLIT + WITH:
            pt = phrase.split()
            for i in range(len(toks) - len(pt) + 1):
                if toks[i:i + len(pt)] == pt:
                    drop.update(range(i, i + len(pt)))
        partner = self._member([x for x in toks]) if split else None
        if partner:
            first = partner["name"].lower().split()[0]
            drop.update(i for i, t in enumerate(toks) if t == first or difflib.SequenceMatcher(None, t, first).ratio() >= 0.84)
        q = " ".join(t for i, t in enumerate(toks) if i not in drop)
        sc = self.index.scan(q)
        skip = {x["at"] for x in sc["numbers"]} | {x["at"] for x in sc["units"]}
        f = self.index.search(" ".join(t for i, t in enumerate(sc["tokens"]) if i not in skip), self.lang)
        if f.status == "none":
            words = [w for w in sc["unknown"] if not any(w == m["name"].lower().split()[0] for m in self.members)]
            if words:
                res.unknown.extend(words)
                if f.did_you_mean:
                    res.questions.append({"text": f.question, "did_you_mean": f.did_you_mean, "heard": clause})
            return
        if f.status in ("not_sold", "conflict") or (f.status == "choose" and not f.skus):
            res.questions.append({"text": f.question, "heard": clause, "options": self._options(
                [self.items[s] for s in f.skus if s in self.items])})
            return
        cands = [self.items[s] for s in f.skus if s in self.items]
        tname = self.index.tname(f.types[0], self.lang) if f.types else "item"
        # ---------------------------------------------------------- remove
        if remove:
            pick, why = self._narrow(cands, remove=True)
            if len(pick) == 1:
                res.edits.append(Edit(pick[0].id, "set", 0, clause, why=why))
            else:
                res.questions.append({"text": ASKS["which_remove"][self.lang].format(
                    name=tname, opts=""), "heard": clause, "options": self._options(pick), "op": "remove"})
            return
        # ---------------------------------------------------------- split a sack 50/50
        if split:
            sacks = [i for i in cands if i.sack]
            if not sacks:
                res.questions.append({"text": ASKS["split_only"][self.lang].format(name=tname), "heard": clause})
                return
            pick, why = self._narrow(sacks, remove=False)
            if len(pick) != 1:
                res.questions.append({"text": ASKS["which"][self.lang].format(name=tname, opts=""), "heard": clause,
                                      "options": self._options(pick), "op": "split"})
                return
            if partner and partner.get("id") != self_id:
                res.edits.append(Edit(pick[0].id, "split", 0.5, clause, partner_id=partner["id"], why=why))
            else:
                res.questions.append({"text": ASKS["split_who"][self.lang].format(
                    name=pick[0].name.get(self.lang) or pick[0].name["en"]), "item_id": pick[0].id})
            return
        # ---------------------------------------------------------- quantity and pack
        size_at = None
        n, amount = 1.0, None
        nums = [x for x in sc["numbers"] if not (x["heard"] in ("do", "दो") and x["at"] == len(sc["tokens"]) - 1)]
        for u in sc["units"]:
            num = next((x for x in nums if x["at"] == u["at"] - 1), None)
            dim, factor = u["unit"]
            amount = {"dim": dim, "value": (num["value"] if num else 1.0) * factor}
            size_at = num["at"] if num else None
            break
        free = [x for x in nums if x["at"] != size_at]
        if amount is None and free:
            n = free[0]["value"]
        elif amount is not None and free and size_at is None:
            n = free[0]["value"]
        container = [w for w in sc["tokens"] if any(w == norm(c) or (indic(c) and w.startswith(c))
                                                   for i in cands for c in i.unit_words)]
        qty: dict[str, float] = {}
        if amount:
            fit = []
            for i in cands:
                m = i.measure or {}
                if m.get("unit") != amount["dim"] or not m.get("amount"):
                    continue
                k = amount["value"] / float(m["amount"])
                if k >= 1 - 1e-9 and abs(k - round(k)) < 1e-6:
                    fit.append(i)
                    qty[i.id] = float(round(k)) * (n if size_at is not None and free else 1)
            if not fit:
                packs = sorted({self._label(i) for i in cands})[:3]
                best = min(cands, key=lambda i: abs(float((i.measure or {}).get("amount") or 1) - amount["value"]))
                k = amount["value"] / float((best.measure or {}).get("amount") or 1)
                sug = max(1, round(k + 0.4999))
                res.questions.append({"text": ASKS["pack"][self.lang].format(
                    name=tname[0].upper() + tname[1:], packs=" or ".join(p for p in packs),
                    sug=f"{sug} × {best.pack.get(self.lang) or best.pack['en']}"),
                    "item_id": best.id, "suggest": sug, "heard": clause, "options": self._options([best], {best.id: sug})})
                return
            cands = fit
        else:
            if container:
                by_box = [i for i in cands if any(norm(c) in container or any(w.startswith(c) for w in container)
                                                  for c in i.unit_words)]
                cands = by_box or cands
            if n == 0.5:
                sacks = [i for i in cands if i.sack]
                if sacks:
                    res.questions.append({"text": ASKS["half"][self.lang].format(
                        name=sacks[0].name.get(self.lang) or sacks[0].name["en"]), "item_id": sacks[0].id})
                    return
            for i in cands:
                qty[i.id] = n
        pick, why = self._narrow(cands, remove=False)
        if len(pick) > 1 and amount:                    # "haldi 200 g": the 200 g packet, not two 100 g packets
            exact = [i for i in pick if qty.get(i.id) == 1]
            if len(exact) == 1:
                pick, why = exact, "named"
        if len(pick) != 1:
            res.questions.append({"text": ASKS["which"][self.lang].format(name=tname, opts=""), "heard": clause,
                                  "options": self._options(pick, qty), "op": "add"})
            return
        item = pick[0]
        k = qty.get(item.id, n)
        if k <= 0 or abs(k - round(k)) > 1e-6:
            sug = max(1, round(k + 0.4999)) if k > 0 else 1
            pack = item.pack.get(self.lang) or item.pack.get("en", "pack")
            res.questions.append({"text": ASKS["pack"][self.lang].format(
                name=(item.name.get(self.lang) or item.name["en"]), packs=pack, sug=f"{sug} × {pack}"),
                "item_id": item.id, "suggest": sug, "heard": clause})
            return
        res.edits.append(Edit(item.id, "add", float(round(k)), clause,
                              why=why if why else ("named" if f.brands or f.size else "only")))


READBACK = {
    "en": {"added": "Added", "removed": "Removed", "split": "Split request sent to", "usual": "your usual",
           "row": "already in your row", "nothing": "Sorry, I did not understand."},
    "kn": {"added": "ಸೇರಿಸಲಾಗಿದೆ", "removed": "ತೆಗೆಯಲಾಗಿದೆ", "split": "ಅರ್ಧ ಚೀಲ ಹಂಚಿಕೆ ಕೇಳಲಾಗಿದೆ:",
           "usual": "ನೀವು ಯಾವಾಗಲೂ ತೆಗೆದುಕೊಳ್ಳುವುದು", "row": "ಈಗಾಗಲೇ ನಿಮ್ಮ ಲೆಕ್ಕದಲ್ಲಿದೆ", "nothing": "ಕ್ಷಮಿಸಿ, ಅರ್ಥವಾಗಲಿಲ್ಲ."},
    "hi": {"added": "जोड़ा गया", "removed": "हटाया गया", "split": "आधा-आधा बाँटने का अनुरोध भेजा:",
           "usual": "जो आप हमेशा लेते हैं", "row": "पहले से आपके हिसाब में", "nothing": "माफ़ कीजिए, समझ नहीं आया।"},
}


def readback(edits: list[Edit], items: dict, lang: str, names: dict[str, str]) -> str:
    rb = READBACK.get(lang, READBACK["en"])
    parts = []
    for e in edits:
        it = items[e.item_id]
        nm = it.name.get(lang) or it.name["en"]
        pack = it.pack.get(lang) or it.pack.get("en", "")
        note = f" ({rb[e.why]})" if e.why in ("usual", "row") else ""
        if e.op == "split":
            parts.append(f"{rb['split']} {names.get(e.partner_id, '')}: ½ {nm}{note}")
        elif e.op == "set" and e.qty == 0:
            parts.append(f"{nm}: {rb['removed']}")
        elif lang == "en":
            parts.append(f"{rb['added']} {e.qty:g} × {nm} ({pack}){note}")
        else:
            parts.append(f"{nm} {e.qty:g} × {pack} {rb['added']}{note}")
    return "; ".join(parts) if parts else rb["nothing"]
