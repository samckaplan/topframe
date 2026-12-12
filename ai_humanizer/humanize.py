"""Rule-based rewriting.

No generative model is involved, which is the point: the tool cannot invent
facts, cannot hallucinate, and costs nothing to run. Every edit below is a
deterministic text transformation you can read in full.
"""

import random
import re
from bisect import bisect_right
from collections import Counter
from typing import Dict, List, Optional, Tuple

from . import lexicons as lx
from . import text as tx

LEVELS = {"light": 40, "medium": 26, "strong": 18}

_BULLET = re.compile(r"^([ \t]*(?:[-*+\u2022]\s+|\d+[.)]\s+|#{1,6}\s+))(.*)$")
_SPACE_BEFORE_PUNCT = re.compile(r"[ \t]+([,.;:!?])")
_DOUBLE_COMMA = re.compile(r",\s*,")
_EM_DASH = re.compile(r"[ \t]*\u2014[ \t]*")
_DASH_ASIDE = re.compile(r"[ \t]*\u2014[^\u2014]{1,120}?\u2014[ \t]*")
_MULTI_SPACE = re.compile(r"[ \t]{2,}")

# Openers that are safe to lowercase when a marker is prefixed to them.
_AUXILIARIES = {
    "is", "are", "was", "were", "be", "been", "being", "has", "have", "had",
    "does", "do", "did", "can", "will", "would", "should", "could", "may",
    "might", "must",
}


def _is_verb(token: str) -> bool:
    word = token.lower()
    return word in _AUXILIARIES or word in lx.VERBS or (len(word) > 4 and word.endswith("ed"))


_LOWERCASE_SAFE = {
    "the", "this", "it", "in", "these", "there", "as", "for", "by", "a", "an",
    "their", "they", "its", "most", "many", "such", "at", "on", "from", "to",
}


def _replacement_pattern(phrase: str) -> "re.Pattern[str]":
    if phrase.endswith(","):
        return re.compile(r"(^|[.!?][ \t]+|\n)" + re.escape(phrase), re.IGNORECASE)
    head = r"\b" if phrase[:1].isalnum() else ""
    tail = r"\b" if phrase[-1:].isalnum() else ""
    return re.compile(head + re.escape(phrase) + tail, re.IGNORECASE)


_REPLACEMENTS = tuple(
    (phrase.lower() if phrase.isascii() else "", _replacement_pattern(phrase), target)
    for phrase, target in lx.REPLACEMENTS
)
_COMPLEMENT_GUARD = "".join(r"(?<!\b" + head + r"[ \t])" for head in lx.COMPLEMENT_HEADS)
_CONTRACTIONS = tuple(
    (re.compile(r"\b" + _COMPLEMENT_GUARD + re.escape(src) + r"\b(?!\s*,)"
                + (r"(?![ \t]+only\b)" if src.endswith(" not") else ""), re.IGNORECASE), dst)
    for src, dst in lx.CONTRACTIONS
)
# Pair only within the same sentence, and leave inverted clauses intact.
_NOT_ONLY = re.compile(
    r"\bnot only[ \t]+"
    r"(?!(?:is|are|am|was|were|do|does|did|has|have|had|can|could|should|will|would|may|might|must)\b)"
    r"((?:(?!\bnot only\b)[^.!?\n])+?),?[ \t]+but also[ \t]+",
    re.IGNORECASE,
)
_INTENSIFIER = re.compile(
    r"\b(an?[ \t]+)?(?:" + "|".join(lx.INTENSIFIERS) + r")[ \t]+", re.IGNORECASE
)
# Require an explicit clause starter so "shows that plan" keeps its demonstrative.
_THAT_CLAUSE = re.compile(
    r"\b(" + "|".join(lx.THAT_VERBS) + r")[ \t]+that(?=[ \t]+"
    r"(?:the|a|an|i|you|he|she|it|we|they|there|this|that|these|those|my|your|our|their|his|her|its)\b)",
    re.IGNORECASE,
)


def _case_like(sample: str, replacement: str) -> str:
    """Copy a leading capital from the matched text onto the replacement."""
    if not replacement:
        return replacement
    if sample[:1].isupper() and replacement[:1].islower():
        return replacement[0].upper() + replacement[1:]
    return replacement


def _capitalise_first_word(sentence: str) -> str:
    match = next(tx.word_matches(sentence), None)
    if match is None:
        return sentence
    head = match[0]
    if head[:1].islower() and head.islower():
        return tx.capitalise(sentence)
    return sentence


class Humanizer:
    def __init__(self, level: str = "medium", seed: int = 7) -> None:
        if level not in LEVELS:
            raise ValueError("level must be one of: " + ", ".join(sorted(LEVELS)))
        self.level = level
        self.rng = random.Random(seed)
        self.max_words = LEVELS[level]
        self.stats: Counter = Counter()

    # -- individual passes -------------------------------------------------

    def _de_cliche(self, text: str) -> str:
        # Regex case folding differs from lower() on some Unicode letters.
        lowered = text.lower() if text.isascii() else None
        for phrase, pattern, replacement in _REPLACEMENTS:
            if lowered is not None and phrase not in lowered:
                continue

            def swap(match: "re.Match[str]", repl: str = replacement) -> str:
                self.stats["cliches"] += 1
                # A comma-suffixed opener captures its sentence boundary.
                prefix = match.group(1) if match.re.groups else ""
                return prefix + _case_like(match[0][len(prefix):], repl)

            rewritten = pattern.sub(swap, text)
            if rewritten is not text:
                text = rewritten
                lowered = text.lower() if text.isascii() else None
        text, n = _NOT_ONLY.subn(r"both \1 and ", text)
        self.stats["cliches"] += n
        return text

    def _contract(self, text: str) -> str:
        for pattern, replacement in _CONTRACTIONS:
            def swap(match: "re.Match[str]", repl: str = replacement) -> str:
                self.stats["contractions"] += 1
                return _case_like(match[0], repl)

            text = pattern.sub(swap, text)
        return text

    def _trim_intensifiers(self, text: str) -> str:
        def swap(match: "re.Match[str]") -> str:
            if match.group(1):
                return match[0]
            self.stats["intensifiers"] += 1
            return ""

        return _INTENSIFIER.sub(swap, text)

    def _drop_that(self, text: str) -> str:
        text, count = _THAT_CLAUSE.subn(r"\1", text)
        self.stats["tightened"] += count
        return text

    def _fix_dashes(self, text: str) -> str:
        n = text.count("\u2014")
        if not n:
            return text
        self.stats["em_dashes"] += n

        # A pair of dashes around a short aside is a parenthetical: keep it
        # parenthetical instead of flattening it into two commas.
        def parenthetical(match: "re.Match[str]") -> str:
            inner = match[0].strip(" \t\u2014")
            if 1 <= tx.word_count(inner) <= 14:
                self.stats["parentheticals"] += 1
                return " (" + inner + ") "
            return match[0]

        text = _DASH_ASIDE.sub(parenthetical, text)

        def swap(match: "re.Match[str]") -> str:
            first = tx.first_word(text, match.end()).split("'")[0]
            # "location — it's about scope" needs a semicolon.
            return "; " if first in lx.CLAUSE_STARTS else ", "

        text = _EM_DASH.sub(swap, text)
        return _DOUBLE_COMMA.sub(",", text)

    def _find_cut(self, sentence: str) -> Optional[Tuple[int, str, Optional[str]]]:
        """Pick a split point, preferring one that leaves a short clause.

        Human prose has short sentences. Splitting a 30-word sentence down the
        middle just gives two 15-word sentences; splitting off a 6-word tail is
        what actually creates rhythm.
        """
        want = int(len(sentence) * 0.55)
        best_mid: Optional[Tuple[int, str, Optional[str]]] = None
        best_mid_distance = 10 ** 9
        best_short: Optional[Tuple[int, str, Optional[str]]] = None
        shortest = 10 ** 9

        tokens = []
        ends = []
        for match in tx.word_matches(sentence):
            tokens.append(match[0])
            ends.append(match.end())
        first_verb = next((i for i, token in enumerate(tokens) if _is_verb(token)), len(tokens))

        for marker, lead in lx.SPLIT_MARKERS:
            start = sentence.find(marker)
            while start != -1:
                left_words = bisect_right(ends, start)
                right_index = bisect_right(ends, start + len(marker))
                right_words = len(tokens) - right_index

                if lead in ("And ", "But ", "So ", "Yet "):
                    # Both halves must be clauses. Check the right-hand subject
                    # and its first few words, using the same tokenization.
                    first = tokens[right_index].lower().split("'")[0] if right_words else ""
                    right_is_clause = first in lx.PRONOUN_STARTS or (
                        first in ("the", "a", "an") and any(map(_is_verb, tokens[right_index:right_index + 5]))
                    )
                    if first_verb >= left_words or not right_is_clause:
                        start = sentence.find(marker, start + 1)
                        continue

                if left_words >= 5 and right_words >= 4:
                    distance = abs(start - want)
                    if distance < best_mid_distance:
                        best_mid_distance = distance
                        best_mid = (start, marker, lead)

                # A punchy tail: the right side is a few words long.
                if right_words >= 2 and 6 <= left_words <= 40:
                    if right_words < shortest:
                        shortest = right_words
                        best_short = (start, marker, lead)

                start = sentence.find(marker, start + 1)

        return best_short if best_short is not None else best_mid

    def _split_long(self, sentence: str) -> List[str]:
        parts: List[str] = []
        rest = sentence.strip()
        for _ in range(4):
            if len(tx.words(rest)) <= self.max_words:
                break
            cut = self._find_cut(rest)
            if cut is None:
                break
            index, marker, lead = cut
            left = rest[:index].rstrip()
            if not left.endswith((".", "!", "?", ":")):
                left = left + "."
            parts.append(left)
            self.stats["splits"] += 1
            tail = rest[index + len(marker):].lstrip()
            if lead is None:
                rest = tx.capitalise(tail)
            else:
                rest = lead + tail
        parts.append(rest.strip())
        return [p for p in parts if p]

    def _merge_short(self, sents: List[str]) -> List[str]:
        """Fold two very short sentences into one compound sentence.

        "It works. It is fast." reads like a list. "It works, and it is fast."
        reads like a person. Only fires on short pairs so it cannot produce the
        endless 40-word sentences that got us into this mess.
        """
        out: List[str] = []
        i = 0
        while i < len(sents):
            current = sents[i]
            follower = sents[i + 1] if i + 1 < len(sents) else None
            if (
                follower is not None
                and current.endswith(".")
                and len(tx.words(current)) <= 9
                and len(tx.words(follower)) <= 9
                and follower.lower().startswith(lx.MERGE_STARTS)
                and self.rng.random() < 0.7
            ):
                out.append(current[:-1] + ", and " + follower[0].lower() + follower[1:])
                self.stats["merges"] += 1
                i += 2
                continue
            out.append(current)
            i += 1
        return out

    def _vary_openers(self, sents: List[str]) -> List[str]:
        if len(sents) < 3:
            return sents
        for i in range(1, len(sents)):
            s = sents[i]
            head = tx.first_word(s)
            if head not in _LOWERCASE_SAFE:
                continue
            if not 6 <= tx.word_count(s) <= 13:
                continue
            if s.startswith(("And ", "But ", "So ", "Yet ")):
                continue
            prefixed = self.rng.choice(lx.OPENERS) + s[0].lower() + s[1:]
            sents[i] = prefixed
            self.stats["openers"] += 1
        return sents

    def _process_line(self, line: str) -> str:
        sents = tx.split_paragraph(line)
        if not sents:
            return line
        if self.level in ("medium", "strong"):
            grown: List[str] = []
            for s in sents:
                grown.extend(self._split_long(s))
            sents = grown
        if self.level == "strong":
            sents = self._merge_short(sents)
            sents = self._vary_openers(sents)
        sents = [_capitalise_first_word(s) for s in sents]
        return " ".join(sents)

    def _process_paragraph(self, paragraph: str) -> str:
        out_lines = []
        for raw in paragraph.split("\n"):
            match = _BULLET.match(raw)
            if match:
                prefix, body = match.group(1), match.group(2)
            else:
                prefix, body = "", raw
            if not body.strip():
                out_lines.append(raw)
                continue
            body = self._contract(body)
            body = self._de_cliche(body)
            body = self._trim_intensifiers(body)
            body = self._drop_that(body)
            body = self._fix_dashes(body)
            out_lines.append(prefix + self._process_line(body))
        para = "\n".join(out_lines)
        return _SPACE_BEFORE_PUNCT.sub(r"\1", para)

    def _split_long_paragraph(self, paragraph: str, limit: int = 110) -> List[str]:
        """Break a wall of text into two paragraphs, the way people do.

        Paragraph length is one of the signals a rewrite can move safely: real
        documents mix short and long paragraphs, machine drafts tend to march
        along at one uniform size.
        """
        if self.level == "light" or "\n" in paragraph:
            return [paragraph]
        total = tx.word_count(paragraph)
        if total <= limit:
            return [paragraph]
        sents = tx.split_paragraph(paragraph)
        if len(sents) < 4:
            return [paragraph]

        best_index = None
        best_delta = 10 ** 9
        running = 0
        for index, sentence in enumerate(sents[:-1], 1):
            running += len(tx.words(sentence))
            if running < 40 or total - running < 40:
                continue
            delta = abs(running - total * 0.55)
            if delta < best_delta:
                best_delta = delta
                best_index = index
        if best_index is None:
            return [paragraph]

        self.stats["paragraph_breaks"] += 1
        return [
            " ".join(sents[:best_index]),
            " ".join(sents[best_index:]),
        ]

    def run(self, text: str) -> str:
        paras = tx.paragraphs(text)
        if not paras:
            return ""
        out: List[str] = []
        for paragraph in paras:
            out.extend(self._split_long_paragraph(self._process_paragraph(paragraph)))
        cleaned = [_MULTI_SPACE.sub(" ", p) for p in out]
        cleaned = [p.strip() for p in cleaned]
        return "\n\n".join(p for p in cleaned if p)


def humanize(text: str, level: str = "medium", seed: int = 7) -> Dict[str, object]:
    """Return the rewritten text plus a summary of what changed."""
    engine = Humanizer(level=level, seed=seed)
    rewritten = engine.run(text)
    return {
        "text": rewritten,
        "level": level,
        "changes": dict(engine.stats),
    }