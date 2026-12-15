"""Shared word lists and text helpers for search and the voice parser (Kannada, Hindi, English, code-mixed)."""
from __future__ import annotations

import re
import unicodedata

NUM = {
    # English
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "half": 0.5,
    # Kannada (romanised and script)
    "ondu": 1, "ond": 1, "eradu": 2, "yeradu": 2, "erdu": 2, "mooru": 3, "muru": 3, "naalku": 4, "nalku": 4,
    "aidu": 5, "aydu": 5, "aaru": 6, "elu": 7, "yelu": 7, "entu": 8, "yentu": 8, "ombattu": 9, "hattu": 10,
    "ippattu": 20, "ardha": 0.5, "arda": 0.5, "kaal": 0.25,
    "ಒಂದು": 1, "ಒಂದ": 1, "ಎರಡು": 2, "ಮೂರು": 3, "ನಾಲ್ಕು": 4, "ಐದು": 5, "ಆರು": 6, "ಏಳು": 7, "ಎಂಟು": 8,
    "ಒಂಬತ್ತು": 9, "ಹತ್ತು": 10, "ಅರ್ಧ": 0.5,
    # Hindi (romanised and script)
    "ek": 1, "do": 2, "teen": 3, "tiin": 3, "chaar": 4, "char": 4, "paanch": 5, "panch": 5, "paach": 5,
    "chhah": 6, "chhe": 6, "che": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10, "gyarah": 11, "barah": 12,
    "pandrah": 15, "bees": 20, "aadha": 0.5, "adha": 0.5, "aadhaa": 0.5, "dedh": 1.5, "dhai": 2.5,
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "छः": 6, "सात": 7, "आठ": 8, "नौ": 9,
    "दस": 10, "आधा": 0.5, "डेढ़": 1.5, "ढाई": 2.5,
}
# unit word -> (dimension, factor): g (grams), ml (millilitres), pc (pieces)
UNITS = {
    "kilo": ("g", 1000), "kilos": ("g", 1000), "kg": ("g", 1000), "kgs": ("g", 1000), "kilogram": ("g", 1000),
    "kilu": ("g", 1000), "ಕೆಜಿ": ("g", 1000), "ಕಿಲೋ": ("g", 1000), "किलो": ("g", 1000), "केजी": ("g", 1000),
    "gram": ("g", 1), "grams": ("g", 1), "gm": ("g", 1), "gms": ("g", 1), "g": ("g", 1), "ग्राम": ("g", 1),
    "ಗ್ರಾಂ": ("g", 1), "ser": ("g", 1000), "seer": ("g", 1000), "सेर": ("g", 1000), "ಸೇರು": ("g", 1000),
    "pav": ("g", 250), "paav": ("g", 250), "pau": ("g", 250), "पाव": ("g", 250), "ಪಾವು": ("g", 250),
    "litre": ("ml", 1000), "liter": ("ml", 1000), "litres": ("ml", 1000), "liters": ("ml", 1000), "ltr": ("ml", 1000),
    "l": ("ml", 1000), "ಲೀಟರ್": ("ml", 1000), "ಲೀ": ("ml", 1000), "लीटर": ("ml", 1000), "ml": ("ml", 1),
    "ಮಿಲಿ": ("ml", 1), "मिली": ("ml", 1),
    "dozen": ("pc", 12), "darjan": ("pc", 12), "darzan": ("pc", 12), "दर्जन": ("pc", 12), "ಡಜನ್": ("pc", 12),
}


def norm(text: str) -> str:
    """Lower case, NFC, accents off Latin letters, units split from digits, punctuation to spaces."""
    t = unicodedata.normalize("NFC", (text or "").lower())
    t = t.replace("é", "e").replace("è", "e").replace("’", "'").replace("'s ", " ")
    t = t.replace("½", " half ").replace("-", " ").replace("–", " ").replace("/", " ").replace("×", " x ")
    t = re.sub(r"[!?\"“”()\[\],.;:&+]", " ", t)
    t = re.sub(r"(\d)\s*(kg|kgs|kilo|l|ltr|litre|liter|g|gm|gms|grams|gram|ml)\b", r"\1 \2", t)
    t = re.sub(r"(\d)(ಕೆಜಿ|ಕಿಲೋ|किलो|ग्राम|लीटर|ಲೀಟರ್)", r"\1 \2", t)
    return re.sub(r"\s+", " ", t).strip()


def indic(tok: str) -> bool:
    return any("ऀ" <= ch <= "෿" for ch in tok)


def osa(a: str, b: str, cap: int = 3) -> int:
    """Optimal string alignment distance (Damerau-Levenshtein with adjacent swaps), stopped early above cap."""
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    prev2 = None
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        best = cur[0]
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            if prev2 is not None and i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                cur[j] = min(cur[j], prev2[j - 2] + 1)
            best = min(best, cur[j])
        if best > cap:
            return cap + 1
        prev2, prev = prev, cur
    return prev[-1]


def close(tok: str, word: str) -> bool:
    """Does a heard token stand for this word? Exact; Indic case endings; small typos on longer Latin words."""
    if tok == word:
        return True
    if indic(word):
        return len(word) >= 2 and tok.startswith(word)
    if indic(tok) or len(word) < 5 or len(tok) < 4 or tok[0] != word[0]:
        return False
    limit = 1 if len(word) < 8 else 2
    return osa(tok, word, limit) <= limit


def number(tok: str) -> float | None:
    if re.fullmatch(r"\d+(\.\d+)?", tok):
        return float(tok)
    if tok in NUM:
        return float(NUM[tok])
    for k, v in NUM.items():
        if indic(k) and len(k) >= 2 and tok.startswith(k):
            return float(v)
    return None


def unit(tok: str) -> tuple[str, float] | None:
    if tok in UNITS:
        return UNITS[tok]
    for k, v in UNITS.items():
        if indic(k) and len(k) >= 2 and tok.startswith(k):
            return v
    return None
