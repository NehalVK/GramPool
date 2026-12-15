"""Catalogue search for the shop, the voice parser and the phone menu (README 5.3, 6.6).

The rule: search never puts one product in place of another. A query must name the product itself (a *head*
word: "turmeric", "haldi", "ಅರಿಶಿನ") or a brand. Words that only describe a form or a container ("powder",
"packet", "oil" on its own) narrow a search but never choose a product. When more than one product, brand or
pack fits, the answer is a question, not a pick. Typos are forgiven only on longer words, and only to the same
word ("termeric" is turmeric); anything else comes back as "not found, did you mean ...".
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from app.catalog import data as D
from app.catalog.lexicon import close, indic, norm, number, osa, unit

STOP = {
    "mere", "mera", "meri", "ghar", "mein", "me", "jodo", "jod", "dena", "de", "chahiye", "please", "add", "my", "row",
    "to", "in", "house", "ke", "ki", "ka", "ge", "haaki", "haku", "beku", "kodi", "kodu", "nanage", "namma", "mane",
    "manege", "for", "of", "the", "bhi", "sir", "amma", "anna", "hai", "hain", "list", "item", "ಬೇಕು", "ನನಗೆ", "ಹಾಕಿ",
    "ಕೊಡಿ", "मेरे", "घर", "में", "जोड़ो", "जोडो", "चाहिए", "दे", "लिख", "likh", "likho", "vaale", "wala", "wali", "kaa",
    "avara", "avaru", "avra", "e", "aa", "ಆ", "ಈ", "ಅವರ", "ಮನೆ", "i", "want", "need", "buy", "some", "show", "me",
    "find", "get", "with", "and", "or", "x", "×", "rs", "rupees", "only", "what", "is", "are", "price", "cost", "any",
    "do", "dijiye", "dijie", "lao", "le", "lo", "ko", "se", "aur", "mattu", "kudi", "beda", "bedaa",
}
KIND_RANK = {"type": 0, "brand": 1, "group": 2, "variant": 3}
CONTAINERS = {norm(w) for w in D.SACK + D.PACKET + D.TIN + D.BOX + D.BOTTLE}
FORM_WORDS = {"powder": ["turmeric", "chilli", "coriander", "sambar-powder", "rasam-powder", "detergent",
                         "tooth-powder"],
              "pudi": ["turmeric", "chilli", "coriander", "sambar-powder", "rasam-powder", "detergent"],
              "ಪುಡಿ": ["turmeric", "chilli", "coriander", "sambar-powder", "rasam-powder", "detergent"],
              "पाउडर": ["turmeric", "chilli", "coriander", "detergent", "tooth-powder"],
              "flour": ["atta", "ragi-flour", "besan", "rice-flour"], "hittu": ["atta", "ragi-flour", "besan", "rice-flour"],
              "ಹಿಟ್ಟು": ["atta", "ragi-flour", "besan", "rice-flour"], "masala": ["garam-masala", "sambar-powder"],
              "seeds": ["mustard-seed", "jeera"], "bar": ["detergent-bar", "dishwash", "bath-soap"]}

ASK = {
    "one_type": {"en": "Which {name}? There are {n}: {opts}.", "kn": "ಯಾವ {name}? {n} ಇವೆ: {opts}.",
                 "hi": "कौन सा {name}? {n} हैं: {opts}।"},
    "many_types": {"en": "Which one do you mean: {opts}?", "kn": "ಯಾವುದು ಬೇಕು: {opts}?", "hi": "कौन सा चाहिए: {opts}?"},
    "conflict": {"en": "{brand} doesn't make {name}. Did you mean {brand} {theirs}, or another brand of {name}?",
                 "kn": "{brand} {name} ಮಾಡುವುದಿಲ್ಲ. {brand} {theirs} ಬೇಕೆ, ಅಥವಾ ಬೇರೆ {name}?",
                 "hi": "{brand} {name} नहीं बनाता। {brand} {theirs} चाहिए, या कोई और {name}?"},
    "generic": {"en": "Which {word}? For example: {opts}.", "kn": "ಯಾವ {word}? ಉದಾಹರಣೆಗೆ: {opts}.",
                "hi": "कौन सा {word}? जैसे: {opts}।"},
    "none": {"en": "I couldn't find “{words}”.", "kn": "“{words}” ಸಿಗಲಿಲ್ಲ.", "hi": "“{words}” नहीं मिला।"},
    "dym": {"en": " Did you mean {opts}?", "kn": " {opts} ಎಂದು ಹೇಳಿದಿರಾ?", "hi": " क्या आपका मतलब {opts} था?"},
    "try": {"en": " Say the item's name (like turmeric or haldi), or browse the aisles.",
            "kn": " ವಸ್ತುವಿನ ಹೆಸರು ಹೇಳಿ (ಉದಾ: ಅರಿಶಿನ), ಅಥವಾ ವಿಭಾಗಗಳನ್ನು ನೋಡಿ.",
            "hi": " सामान का नाम बोलें (जैसे हल्दी), या विभाग देखें।"},
    "not_sold": {"en": "{name} is not sold on GramPool: {why}.", "kn": "{name} ಗ್ರಾಮ್‌ಪೂಲ್‌ನಲ್ಲಿ ಮಾರಾಟವಿಲ್ಲ: {why}.",
                 "hi": "{name} ग्रामपूल पर नहीं बिकता: {why}।"},
    "or": {"en": " or ", "kn": " ಅಥವಾ ", "hi": " या "},
}
LI = {"en": 0, "kn": 1, "hi": 2}


@dataclass
class Found:
    status: str = "none"                    # found | choose | conflict | not_sold | none
    skus: list[str] = field(default_factory=list)
    types: list[str] = field(default_factory=list)
    brands: list[str] = field(default_factory=list)
    size: dict | None = None                # {"amount": 5000.0, "dim": "g"}
    units: list[str] = field(default_factory=list)
    generic: list[str] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)
    did_you_mean: list[dict] = field(default_factory=list)
    question: str = ""
    reason: str = ""
    heard: str = ""

    def as_dict(self) -> dict:
        return dict(self.__dict__)


def _join(opts: list[str], lang: str) -> str:
    if len(opts) <= 1:
        return "".join(opts)
    return ", ".join(opts[:-1]) + ASK["or"][lang] + opts[-1]


class CatalogIndex:
    def __init__(self, items: list):
        self.items = {i.id: i for i in items}
        self.by_type: dict[str, list] = defaultdict(list)
        for i in items:
            self.by_type[i.type_id].append(i)
        table: dict[tuple[tuple[str, ...], str], set[str]] = defaultdict(set)

        def add(words: str, kind: str, *targets: str) -> None:
            toks = tuple(norm(words).split())
            if toks and targets:
                table[(toks, kind)].update(targets)

        heads: set[str] = set()
        for tid, t in D.TYPES.items():
            for h in list(t["heads"]) + list(t["names"]):
                add(h, "type", tid)
                heads.update(norm(h).split())
        for g, words in D.GROUPS.items():
            members = [tid for tid, t in D.TYPES.items() if t.get("group") == g] + D.GROUP_EXTRA.get(g, [])
            for w in words:
                add(w, "group", *members)
                heads.update(norm(w).split())
        brands = sorted({i.brand for i in items if i.brand})
        families: dict[str, set[str]] = defaultdict(set)
        for b in brands:
            add(b, "brand", b)
            for alt in D.BRAND_SCRIPT.get(b, []):
                add(alt, "brand", b)
            toks = norm(b).split()
            if len(toks) > 1 and toks[0] not in D.GENERIC and toks[0] not in heads and len(toks[0]) >= 3:
                families[toks[0]].add(b)
            for extra in toks[1:]:                          # "sandal" in Mysore Sandal: a refining word
                if extra not in heads and extra not in D.GENERIC and len(extra) >= 4:
                    add(extra, "variant", *[i.id for i in items if i.brand == b])
        for first, bs in families.items():
            add(first, "brand", *bs)
        for i in items:
            for w in norm(i.variant).split():
                if len(w) >= 4 and w not in heads and w not in D.GENERIC and w not in STOP and not w.isdigit():
                    add(w, "variant", i.id)
        self.heads = heads
        self.phrases = sorted(((toks, kind, frozenset(tg)) for (toks, kind), tg in table.items()),
                              key=lambda p: (-len(p[0]), KIND_RANK[p[1]]))
        self.vocab = sorted({w for (toks, kind), _ in table.items() if kind in ("type", "group", "brand")
                             for w in toks if not indic(w) and len(w) >= 4})
        self.multi = sorted({" ".join(toks) for (toks, kind), _ in table.items()
                             if kind in ("type", "brand") and len(toks) > 1})

    # ------------------------------------------------------------------ helpers
    def live(self, tid: str) -> list:
        return [i for i in self.by_type.get(tid, []) if i.status == "live"]

    def label(self, item, lang: str) -> str:
        return f"{item.brand} {item.pack.get(lang) or item.pack.get('en', '')}".strip() if item.brand else \
            (item.pack.get(lang) or item.pack.get("en", ""))

    def tname(self, tid: str, lang: str) -> str:
        t = D.TYPES.get(tid)
        name = t["names"][LI.get(lang, 0)] if t else tid
        if lang == "en" and name and not name.startswith("Sona"):
            name = name[0].lower() + name[1:]
        return name

    # ------------------------------------------------------------------ matching
    def scan(self, text: str) -> dict:
        toks = [t for t in norm(text).split() if t]
        out = {"type": [], "group": [], "brand": [], "variant": [], "numbers": [], "units": [], "generic": [],
               "containers": [], "unknown": [], "tokens": toks}
        # words that already have a meaning (numbers, units, containers, generic words) never stand for a product
        # by a typo: "chila" (a bag) must not become "chili"
        reserved = [t in CONTAINERS or t in D.GENERIC or t in STOP or number(t) is not None or unit(t) is not None
                    for t in toks]
        pos = 0
        while pos < len(toks):
            best = None
            for ptoks, kind, targets in self.phrases:
                n = len(ptoks)
                if best and n < best[0]:
                    break
                if pos + n > len(toks):
                    continue
                if all((toks[pos + k] == ptoks[k]) if reserved[pos + k] else close(toks[pos + k], ptoks[k])
                       for k in range(n)):
                    fuzz = sum(toks[pos + k] != ptoks[k] for k in range(n))
                    cand = (n, -KIND_RANK[kind], -fuzz, kind, targets, " ".join(toks[pos:pos + n]))
                    if best is None or cand[:3] > best[:3]:
                        best = cand
            if best:
                out[best[3]].append({"targets": set(best[4]), "heard": best[5], "at": pos})
                pos += best[0]
                continue
            tok = toks[pos]
            if number(tok) is not None and tok not in ("a", "an"):
                out["numbers"].append({"value": number(tok), "at": pos, "heard": tok})
            elif unit(tok):
                out["units"].append({"unit": unit(tok), "at": pos, "heard": tok})
            elif tok in CONTAINERS:
                out["containers"].append(tok)
            elif tok in D.GENERIC or tok in FORM_WORDS:
                out["generic"].append(tok)
            elif tok in STOP or (len(tok) <= 2 and not indic(tok)):
                pass
            else:
                out["unknown"].append(tok)
            pos += 1
        return out

    @staticmethod
    def size_of(scan: dict) -> dict | None:
        """A pack size in the query: a number followed by a unit ("5 kg", "500 g", "1 litre")."""
        for u in scan["units"]:
            n = next((x for x in scan["numbers"] if x["at"] == u["at"] - 1), None)
            dim, factor = u["unit"]
            if n is not None:
                return {"amount": n["value"] * factor, "dim": dim, "heard": f"{n['heard']} {u['heard']}"}
        return None

    @staticmethod
    def fits(item, size: dict | None) -> bool:
        if not size:
            return True
        m = item.measure or {}
        return m.get("unit") == size["dim"] and abs(float(m.get("amount", 0)) - size["amount"]) < 1e-6

    def suggestions(self, words: list[str]) -> list[dict]:
        out = []
        for w in words:
            if indic(w) or len(w) < 3:
                continue
            for phrase in self.multi:                       # "mustard" -> "mustard oil", "mustard seeds"
                if w in phrase.split() and len(out) < 3:
                    out.append({"word": phrase, "types": sorted({t for h in self.scan(phrase)["type"]
                                                                  for t in h["targets"]}), "brands": []})
            scored = sorted((osa(w, v, 2), v) for v in self.vocab if abs(len(v) - len(w)) <= 2)
            for d, v in scored:
                if d <= 2 and d <= max(1, len(w) // 3) and v not in [x["word"] for x in out]:
                    sc = self.scan(v)
                    tids = sorted({t for h in sc["type"] + sc["group"] for t in h["targets"]})
                    brands = sorted({b for h in sc["brand"] for b in h["targets"]})
                    out.append({"word": v, "types": tids, "brands": brands})
                if len(out) >= 3:
                    break
        return out

    # ------------------------------------------------------------------ search
    def search(self, text: str, lang: str = "en", prefer: set[str] | None = None, limit: int = 60) -> Found:
        lang = lang if lang in LI else "en"
        sc = self.scan(text)
        f = Found(heard=text, size=self.size_of(sc), units=[u["heard"] for u in sc["units"]],
                  generic=list(sc["generic"]), unknown=list(sc["unknown"]))
        q = text.strip()
        if q.isdigit() and len(q) == 2:                       # a picture-card number from the phone menu
            tid = next((k for k, t in D.TYPES.items() if t.get("card") == q), None)
            if tid:
                sc["type"].append({"targets": {tid}, "heard": q, "at": 0})
        specific = set().union(*[h["targets"] for h in sc["type"]]) if sc["type"] else set()
        grouped = set().union(*[h["targets"] for h in sc["group"]]) if sc["group"] else set()
        brands = set().union(*[h["targets"] for h in sc["brand"]]) if sc["brand"] else set()
        variant_skus = set().union(*[h["targets"] for h in sc["variant"]]) if sc["variant"] else set()
        f.brands = sorted(brands)
        if specific and grouped:
            types = (specific & grouped) or specific
        else:
            types = specific or grouped
        excluded = sorted(t for t in types if D.TYPES.get(t, {}).get("category") == "excluded")
        types = {t for t in types if t not in excluded}
        if not types and not brands and not variant_skus:
            if excluded:
                from app.catalog.items import gates
                it = self.by_type[excluded[0]][0]
                g = gates(it)
                bad = [g[k]["why"] for k in ("G3", "G5", "G2", "G4", "G1", "G6") if not g[k]["ok"]]
                f.status, f.types = "not_sold", excluded
                f.reason = bad[0] if bad else "not in the catalogue"
                f.question = ASK["not_sold"][lang].format(name=self.tname(excluded[0], lang), why=f.reason)
                f.question = f.question[0].upper() + f.question[1:]
                return f
            forms = [g for g in sc["generic"] if g in FORM_WORDS]
            if forms:
                tids = FORM_WORDS[forms[0]]
                if sc["containers"]:                       # "hittu ondu chila": only atta comes in a bag
                    boxed = [t for t in tids if any(any(norm(c) in sc["containers"] for c in i.unit_words)
                                                    for i in self.live(t))]
                    if len(boxed) == 1:
                        tids = boxed
                if len(tids) == 1:
                    pool = self.live(tids[0])
                    f.skus, f.types = [i.id for i in pool], tids
                    f.status = "found" if len(pool) == 1 else "choose"
                    f.question = "" if len(pool) == 1 else ASK["one_type"][lang].format(
                        name=self.tname(tids[0], lang), n=len(pool),
                        opts=_join([self.label(i, lang) for i in pool[:5]], lang))
                    return f
                f.status, f.types = "choose", tids
                f.question = ASK["generic"][lang].format(word=forms[0], opts=_join(
                    [self.tname(t, lang) for t in FORM_WORDS[forms[0]][:4]], lang))
                return f
            f.status = "none"
            f.did_you_mean = self.suggestions(sc["unknown"])
            words = " ".join(sc["unknown"] or sc["generic"] or sc["tokens"]) or text
            f.question = ASK["none"][lang].format(words=words)
            if f.did_you_mean:
                f.question += ASK["dym"][lang].format(opts=_join([d["word"] for d in f.did_you_mean], lang))
            else:
                f.question += ASK["try"][lang]
            return f
        pool = [i for t in sorted(types) for i in self.live(t)] if types else \
            [i for i in self.items.values() if i.status == "live" and i.category != "excluded"]
        if brands:
            by_brand = [i for i in pool if i.brand in brands]
            if not by_brand and types:
                theirs = sorted({i.type_id for i in self.items.values() if i.brand in brands and i.status == "live"})
                f.status = "conflict"
                f.types = sorted(types) + theirs
                f.skus = [i.id for i in pool][:limit] + [i.id for i in self.items.values()
                                                         if i.brand in brands and i.status == "live"][:limit]
                b = sorted(brands)[0]
                f.question = ASK["conflict"][lang].format(
                    brand=b, name=self.tname(sorted(types)[0], lang),
                    theirs=_join([self.tname(t, lang) for t in theirs[:3]], lang))
                return f
            pool = by_brand
        if variant_skus:
            narrowed = [i for i in pool if i.id in variant_skus]
            if narrowed:
                pool = narrowed
        if f.size:
            sized = [i for i in pool if self.fits(i, f.size)]
            if sized:
                pool = sized
        prefer = prefer or set()
        pool.sort(key=lambda i: (i.id not in prefer, i.type_id, i.brand, i.grams))
        f.skus = [i.id for i in pool][:limit]
        f.types = sorted({i.type_id for i in pool}, key=lambda t: [i.type_id for i in pool].index(t))
        if len(f.skus) == 1:
            f.status = "found"
            return f
        if not f.skus:
            f.status = "none"
            f.question = ASK["none"][lang].format(words=text) + ASK["try"][lang]
            return f
        f.status = "choose"
        if len(f.types) == 1:
            items = [self.items[s] for s in f.skus]
            f.question = ASK["one_type"][lang].format(name=self.tname(f.types[0], lang).split(" (")[0],
                                                      n=len(items), opts=_join([self.label(i, lang) for i in items[:5]],
                                                                               lang))
        else:
            f.question = ASK["many_types"][lang].format(
                opts=_join([self.tname(t, lang) for t in f.types[:5]], lang))
        return f


_CACHE: dict = {"key": None, "index": None}


def index_for(items: list) -> CatalogIndex:
    """One index per catalogue version: rebuilt only when an item is added or changes status."""
    key = tuple(sorted((i.id, i.status, i.brand, i.variant) for i in items))
    if _CACHE["key"] != key:
        _CACHE["key"], _CACHE["index"] = key, CatalogIndex(items)
    return _CACHE["index"]
