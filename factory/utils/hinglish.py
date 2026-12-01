"""Pure-Python Devanagari and Urdu to Natural Hinglish Transliterator.
Zero external dependencies, fast, and handles natural Hindi/Urdu-to-Roman phonetic conversion.
Guarantees 100% Roman alphabet output (no Arabic, Urdu, or Devanagari characters in subtitles).
"""
from __future__ import annotations

import re

# ── Devanagari Consonants with implicit 'a' ──────────────────────────
_CONSONANTS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "f", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v",
    "श": "sh", "ष": "sh", "स": "s", "ह": "h",
    # Nuqta variants
    "क़": "q", "ख़": "kh", "ग़": "gh", "ज़": "z", "ड़": "r", "ढ़": "rh", "फ़": "f",
}

# Independent vowels
_VOWELS = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo",
    "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au",
    "अं": "an", "अः": "ah",
}

# Dependent vowel signs (matras)
_MATRAS = {
    "ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo",
    "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au",
    "ं": "n", "ँ": "n", "ः": "h",
}

_VIRAMA = "्"

# ── Urdu / Perso-Arabic Vocabulary & Characters ──────────────────────
# Common spoken Hindustani words emitted by Whisper in Urdu script
_URDU_WORDS = {
    "دو": "do", "بھائی": "bhai", "کے": "ke", "کی": "ki", "کا": "ka", "کو": "ko",
    "اور": "aur", "وہاں": "wahan", "یہاں": "yahan", "پے": "pe", "ہم": "hum",
    "ہمنے": "humne", "ہم نے": "humne", "نے": "ne", "ایک": "ek", "بھی": "bhi",
    "سابیت": "saabit", "ثابت": "saabit", "کیا": "kiya", "کروڑ": "crore",
    "رپے": "rupaye", "روپے": "rupaye", "ملین": "million", "درام": "dirham",
    "درہم": "dirham", "پروپٹی": "property", "بیچوں": "bechoon", "ہوتے": "hote",
    "سارے": "saare", "ساتھ": "saath", "بات": "baat", "کام": "kaam",
    "گجراتی": "gujarati", "بزنس": "business", "پیسہ": "paisa", "پیسے": "paise",
    "دوبئی": "dubai", "دبئی": "dubai", "ویویک": "vivek", "کرتیمان": "kirtimaan",
    "لگ": "lag", "بکھ": "bhag", "لگبگ": "lagbhag", "تقریباً": "taqreeban",
    "بہت": "bahut", "نہیں": "nahi", "نہی": "nahi", "ہے": "hai", "ہیں": "hain",
    "تھا": "tha", "تھی": "thi", "تھے": "the", "ہاں": "haan", "نا": "na",
    "کچھ": "kuch", "کون": "kaun", "کب": "kab", "کہاں": "kahan", "کیسے": "kaise",
    "کیوں": "kyun", "میرا": "mera", "میری": "meri", "میرے": "mere", "تیرا": "tera",
    "تیری": "teri", "تیرے": "tere", "آپ": "aap", "تم": "tum", "وہ": "woh",
    "یہ": "yeh", "اپنا": "apna", "अपनी": "apni", "اپنے": "apne", "لوگ": "log",
    "لوگوں": "logon", "چیز": "cheez", "چیزیں": "cheezein", "وقت": "waqt",
    "زندگی": "zindagi", "دنیا": "duniya", "سوچ": "soch", "سمجھ": "samajh",
    "جان": "jaan", "سال": "saal", "دن": "din", "رات": "raat", "گھر": "ghar",
}

# Urdu compound aspirates (Do Chashmi He combinations)
_URDU_PAIRS = {
    "بھ": "bh", "پھ": "ph", "تھ": "th", "ٹھ": "th", "جھ": "jh", "چھ": "chh",
    "دھ": "dh", "ڈھ": "dh", "کھ": "kh", "گھ": "gh", "ڑھ": "rh", "ئے": "ye",
}

_URDU_CHARS = {
    "آ": "aa", "ا": "a", "أ": "a", "إ": "i", "ء": "", "ئ": "i", "ؤ": "o",
    "ب": "b", "پ": "p", "ت": "t", "ٹ": "t", "ث": "s",
    "ج": "j", "چ": "ch", "ح": "h", "خ": "kh",
    "د": "d", "ڈ": "d", "ذ": "z",
    "ر": "r", "ڑ": "r", "ز": "z", "ژ": "zh",
    "س": "s", "ش": "sh", "ص": "s", "ض": "z",
    "ط": "t", "ظ": "z", "ع": "a", "غ": "gh",
    "ف": "f", "ق": "q", "ک": "k", "گ": "g",
    "ل": "l", "م": "m", "ن": "n", "ں": "n",
    "ہ": "h", "ۂ": "h", "ۃ": "t", "ھ": "h",
    "ے": "e", "ى": "i",
    "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4",
    "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9",
    "\u064E": "a", "\u0650": "i", "\u064F": "u", "\u0651": "", "\u0652": "",
}


def _is_urdu_text(text: str) -> bool:
    return any(("\u0600" <= c <= "\u06FF") or ("\u0750" <= c <= "\u077F")
               or ("\uFB50" <= c <= "\uFEFC") for c in text)


def _transliterate_urdu_word(word: str) -> str:
    m_lead = re.match(r"^[^\w\s\u0600-\u06FF\u0750-\u077F\uFB50-\uFEFC]+", word)
    lead = m_lead.group(0) if m_lead else ""
    m_trail = re.search(r"[^\w\s\u0600-\u06FF\u0750-\u077F\uFB50-\uFEFC]+$", word)
    trail = m_trail.group(0) if m_trail else ""
    clean = word[len(lead):len(word) - len(trail)] if trail else word[len(lead):]

    if not clean:
        return word

    if clean in _URDU_WORDS:
        return lead + _URDU_WORDS[clean] + trail

    res = []
    i = 0
    n = len(clean)
    while i < n:
        if i + 1 < n and clean[i:i+2] in _URDU_PAIRS:
            res.append(_URDU_PAIRS[clean[i:i+2]])
            i += 2
            continue
        ch = clean[i]
        if ch == "و":
            if i == 0:
                if i + 1 < n and clean[i+1] == "ی":
                    res.append("v")
                else:
                    res.append("w")
            else:
                res.append("o")
        elif ch == "ی":
            if i == n - 1:
                res.append("i")
            elif i + 1 < n and clean[i+1] in ("ا", "ے", "و"):
                res.append("y")
            else:
                res.append("i")
        elif ch in _URDU_CHARS:
            res.append(_URDU_CHARS[ch])
        else:
            res.append(ch)
        i += 1

    out = "".join(res)
    # Strip any remaining Urdu/Arabic unicode artifacts
    out = re.sub(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFEFC]", "", out)
    return lead + out + trail


def _transliterate_devanagari_word(word: str) -> str:
    res = []
    i = 0
    n = len(word)
    while i < n:
        ch = word[i]
        if i + 1 < n and word[i:i+2] in _CONSONANTS:
            ch = word[i:i+2]
            i += 1

        if ch in _VOWELS:
            res.append(_VOWELS[ch])
        elif ch in _CONSONANTS:
            base = _CONSONANTS[ch]
            if i + 1 < n and word[i+1] == _VIRAMA:
                res.append(base)
                i += 1
            elif i + 1 < n and word[i+1] in _MATRAS:
                matra = _MATRAS[word[i+1]]
                if matra == "ee" and (i + 2 == n or not word[i+2].isalpha()):
                    matra = "i"
                res.append(base + matra)
                i += 1
            else:
                is_last_letter = (i + 1 == n or word[i+1] in " .,!?-")
                if is_last_letter:
                    res.append(base)
                else:
                    res.append(base + "a")
        elif ch in _MATRAS:
            res.append(_MATRAS[ch])
        else:
            res.append(ch)
        i += 1

    w_str = "".join(res)
    w_str = re.sub(r"aa$", "a", w_str)
    # Strip any remaining Devanagari unicode artifacts
    w_str = re.sub(r"[\u0900-\u097F]", "", w_str)
    return w_str


def to_hinglish(text: str) -> str:
    """Convert Devanagari or Urdu text to natural, readable Roman Hinglish.
    Preserves English words, punctuation, numbers, and spacing.
    Guarantees 100% Roman characters in output.
    """
    if not text:
        return ""

    words = text.split()
    out_words = []

    for word in words:
        # If the word is already pure ASCII, keep it
        if all(ord(c) < 128 for c in word):
            out_words.append(word)
            continue

        if _is_urdu_text(word):
            out_words.append(_transliterate_urdu_word(word))
        else:
            out_words.append(_transliterate_devanagari_word(word))

    result = " ".join(out_words)
    # Ultimate safeguard: ensure absolutely zero Arabic/Urdu/Devanagari remains
    result = re.sub(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFEFC\u0900-\u097F]", "", result)
    return result
