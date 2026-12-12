"""Segmentation and tokenisation helpers.

Everything here is stdlib-only on purpose: no nltk, no spacy, no model files.
That is what keeps the whole tool under ~10 MB of RSS.
"""

import re
from typing import Iterator, List, Tuple

# Abbreviations take precedence over sentence endings.
_ABBREVIATIONS: Tuple[str, ...] = (
    "Mr.", "Mrs.", "Ms.", "Dr.", "Prof.", "Sr.", "Jr.", "St.", "Mt.",
    "vs.", "etc.", "e.g.", "i.e.", "a.m.", "p.m.", "Fig.", "No.",
    "Inc.", "Ltd.", "Co.", "U.S.", "U.K.", "Ph.D.", "approx.", "cf.",
)

_SENTENCE_MARKER = re.compile(
    r"\b(?:" + "|".join(map(re.escape, _ABBREVIATIONS))
    + r""")|(?P<ending>[.!?]["'’”)\]]*(?=[ \t]))"""
)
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


def split_paragraph(paragraph: str) -> List[str]:
    """Split at sentence endings and keep punctuation on the preceding sentence."""
    out = []
    start = 0
    for marker in _SENTENCE_MARKER.finditer(paragraph):
        if marker.lastgroup == "ending":
            out.append(paragraph[start:marker.end()].strip())
            start = marker.end()
    tail = paragraph[start:].strip()
    if tail:
        out.append(tail)
    return out


def sentences(text: str) -> List[str]:
    out: List[str] = []
    for para in paragraphs(text):
        out.extend(split_paragraph(para))
    return out


def words(text: str) -> List[str]:
    return _WORD.findall(text)


def word_matches(text: str) -> Iterator["re.Match[str]"]:
    return _WORD.finditer(text)


def word_count(text: str) -> int:
    return len(words(text))


def contractions(text: str) -> int:
    return len(CONTRACTION_RE.findall(text))


def first_word(sentence: str, start: int = 0) -> str:
    match = _WORD.search(sentence, start)
    return match[0].lower() if match else ""


def lower(text: str) -> str:
    return text.lower()


def capitalise(text: str) -> str:
    """Uppercase the first alphabetic character only."""
    for i, ch in enumerate(text):
        if ch.isalpha():
            return text[:i] + ch.upper() + text[i + 1:]
    return text
