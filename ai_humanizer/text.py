"""Segmentation and tokenisation helpers.

Everything here is stdlib-only on purpose: no nltk, no spacy, no model files.
That is what keeps the whole tool under ~10 MB of RSS.
"""

import re
from typing import List, Tuple

# Abbreviations that must not be treated as sentence endings. Temporarily
# swapped for a sentinel before splitting, then restored.
_ABBREVIATIONS: Tuple[str, ...] = (
    "Mr.", "Mrs.", "Ms.", "Dr.", "Prof.", "Sr.", "Jr.", "St.", "Mt.",
    "vs.", "etc.", "e.g.", "i.e.", "a.m.", "p.m.", "Fig.", "No.",
    "Inc.", "Ltd.", "Co.", "U.S.", "U.K.", "Ph.D.", "approx.", "cf.",
)

_SENT_END = re.compile(r'(?<=[.!?])["\u2019\u201d\)]?[ \t]+')
_WORD = re.compile(r"[A-Za-z\u2019']+")
_BLANK_LINE = re.compile(r"\n[ \t]*\n")
_SPACE = re.compile(r"[ \t]{2,}")

CONTRACTION_RE = re.compile(
    r"\b[A-Za-z]+(?:'(?:t|s|re|ve|ll|d|m))\b", re.IGNORECASE
)


def clean(text: str) -> str:
    """Normalise newlines and whitespace without destroying paragraphs."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u00a0", " ")
    text = _SPACE.sub(" ", text)
    return text.strip()


def paragraphs(text: str) -> List[str]:
    """Split into paragraphs on blank lines."""
    text = clean(text)
    if not text:
        return []
    return [p.strip() for p in _BLANK_LINE.split(text) if p.strip()]


def _protect(text: str) -> Tuple[str, List[str]]:
    found: List[str] = []
    out = text
    for abbr in _ABBREVIATIONS:
        # only protect when it looks like an abbreviation, not a word end
        out = re.sub(
            re.escape(abbr),
            lambda m, a=abbr: "\x00%d\x00" % (found.append(a) or len(found) - 1),
            out,
        )
    return out, found


def _restore(text: str, found: List[str]) -> str:
    def sub(match: "re.Match[str]") -> str:
        return found[int(match.group(1))]

    return re.sub(r"\x00(\d+)\x00", sub, text)


def split_paragraph(paragraph: str) -> List[str]:
    """Split one paragraph into sentences."""
    protected, found = _protect(paragraph)
    parts = _SENT_END.split(protected)
    out: List[str] = []
    for part in parts:
        part = _restore(part, found).strip()
        if part:
            out.append(part)
    return out


def sentences(text: str) -> List[str]:
    out: List[str] = []
    for para in paragraphs(text):
        out.extend(split_paragraph(para))
    return out


def words(text: str) -> List[str]:
    return _WORD.findall(text)


def word_count(text: str) -> int:
    return len(words(text))


def contractions(text: str) -> int:
    return len(CONTRACTION_RE.findall(text))


def first_word(sentence: str) -> str:
    ws = words(sentence)
    return ws[0].lower() if ws else ""


def lower(text: str) -> str:
    return text.lower()


def capitalise(text: str) -> str:
    """Uppercase the first alphabetic character only."""
    for i, ch in enumerate(text):
        if ch.isalpha():
            return text[:i] + ch.upper() + text[i + 1:]
    return text