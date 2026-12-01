"""Safety and family-friendly filtering: zero curse words and strictly under-18 safe."""
from __future__ import annotations

import re
from typing import Any

# Regex targeting curse words, vulgarities, and profanities.
# Uses word boundaries to avoid false positives on words like "assess", "class", "grass", "peacock".
PROFANITY_PATTERN = re.compile(
    r"\b("
    r"fuck(?:ing|ed|er|ers|s)?|f\*ck[a-z]*|f\*\*k|"
    r"shit(?:ting|ty|s)?|sh\*t[a-z]*|bullshit[a-z]*|horseshit[a-z]*|"
    r"bitch(?:es|ing|y)?|b\*tch[a-z]*|"
    r"ass|asses|asshole(?:s)?|assh\*le[a-z]*|dumbass(?:es)?|jackass(?:es)?|"
    r"cunt(?:s)?|c\*nt[a-z]*|"
    r"dick(?:s|head|heads)?|d\*ck[a-z]*|"
    r"pussy|pussies|p\*ssy[a-z]*|"
    r"cock|cocks|c\*ck[a-z]*|"
    r"slut(?:s)?|whore(?:s)?|bastard(?:s)?|twat(?:s)?|"
    r"motherfuck(?:er|ers|ing)?|goddamn(?:ed)?|goddammit|"
    r"wank(?:er|ers|ing)?|prick(?:s)?|piss(?:ed|ing|es)?|"
    r"chutiya[a-z]*|chutiye|madarchod[a-z]*|behenchod[a-z]*|bhenchod[a-z]*|"
    r"bhosdike|bhosadi[a-z]*|gaand[a-z]*|gand[a-z]*|lauda[a-z]*|loda[a-z]*|lodu|"
    r"harami[a-z]*|kameene|kameena|saala|saale|raand|"
    r"चूतिया|मादरचोद|बहनचोद|भोसड़ी|गांड|लौड़ा|लंड|हरामी|कमीने"
    r")\b",
    re.IGNORECASE,
)

# Regex targeting adult 18+ explicit themes (drugs, pornography, explicit sexual acts)
ADULT_THEMES_PATTERN = re.compile(
    r"\b("
    r"porn|porno|pornography|orgasm(?:s)?|erotic|erotica|"
    r"blowjob(?:s)?|handjob(?:s)?|cumshot(?:s)?|deepthroat|"
    r"threesome(?:s)?|dildo(?:s)?|masturbat(?:e|ed|ing|ion)|"
    r"cocaine|heroin|methamphetamine|fentanyl|crackhead(?:s)?"
    r")\b",
    re.IGNORECASE,
)


def check_text(text: str) -> tuple[bool, str]:
    """Check text for curse words or 18+ adult themes.
    Returns (is_clean, reason_or_word).
    """
    if not text:
        return True, ""

    m = PROFANITY_PATTERN.search(text)
    if m:
        return False, f"curse word '{m.group(0)}'"

    m_adult = ADULT_THEMES_PATTERN.search(text)
    if m_adult:
        return False, f"18+ adult theme '{m_adult.group(0)}'"

    return True, ""


def is_clean_clip(
    start: float,
    end: float,
    transcript: list[dict[str, Any]] | None = None,
    title: str = "",
    caption: str = "",
    reason: str = "",
) -> tuple[bool, str]:
    """Verify that a clip candidate has zero curse words and is suitable for under 18.
    Checks:
      1. Candidate metadata (title, caption, reason).
      2. Spoken dialogue in the transcript between `start` and `end`.
    """
    # 1. Metadata check
    for label, val in [("title", title), ("caption", caption), ("reason", reason)]:
        ok, detail = check_text(val)
        if not ok:
            return False, f"{label} contains {detail}"

    # 2. Spoken transcript check
    if transcript:
        for seg in transcript:
            seg_start = float(seg.get("start", 0))
            seg_end = float(seg.get("end", 0))
            # Check segments that overlap with the clip duration
            if seg_end > (start - 0.2) and seg_start < (end + 0.2):
                seg_text = seg.get("text", "")
                ok, detail = check_text(seg_text)
                if not ok:
                    return False, f"spoken dialogue at {seg_start:.1f}s contains {detail}"

                # Also inspect word-level entries if present
                for w in seg.get("words", []) or []:
                    w_text = w.get("word", "")
                    ok, detail = check_text(w_text)
                    if not ok:
                        return False, f"spoken word at {w.get('start', seg_start):.1f}s contains {detail}"

    return True, ""


def censor_word(word: str) -> str:
    """Mask a profane word with asterisks (e.g. 'f***ing' or 's***')."""
    m = PROFANITY_PATTERN.search(word)
    if not m:
        return word
    matched = m.group(0)
    if len(matched) <= 2:
        replacement = matched[0] + "*" * (len(matched) - 1)
    else:
        replacement = matched[0] + "*" * (len(matched) - 2) + matched[-1]
    return word[: m.start()] + replacement + word[m.end() :]


def censor_text(text: str) -> str:
    """Mask any profanities in a full sentence/string."""
    return PROFANITY_PATTERN.sub(lambda m: censor_word(m.group(0)), text)
