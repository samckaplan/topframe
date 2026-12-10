"""Rule-based rewriting.

No generative model is involved, which is the point: the tool cannot invent
facts, cannot hallucinate, and costs nothing to run. Every edit below is a
deterministic text transformation you can read in full.
"""

import random
import re
from collections import Counter
from typing import Dict, List, Optional, Tuple

from . import lexicons as lx
from . import text as tx

LEVELS = {"light": 40, "medium": 26, "strong": 18}

_BULLET = re.compile(r"^([ \t]*(?:[-*+\u2022]\s+|\d+[.)]\s+|#{1,6}\s+))(.*)$")
_SPACE_BEFORE_PUNCT = re.compile(r"[ \t]+([,.;:!?])")
_DOUBLE_COMMA = re.compile(r",\s*,")
_EM_DASH = re.compile(r"[ \t]*\u2014[ \t]*")
_MULTI_SPACE = re.compile(r"[ \t]{2,}")

# Openers that are safe to lowercase when a marker is prefixed to them.
_AUXILIARIES = {
    "is", "are", "was", "were", "be", "been", "being", "has", "have", "had",
    "does", "do", "did", "can", "will", "would", "should", "could", "may",
    "might", "must",
}


def _has_verb(tokens: List[str]) -> bool:
    """Cheap verb test: enough to tell a clause from a bare noun phrase."""
    for token in tokens:
        word = token.lower()
        if word in _AUXILIARIES or word in lx.VERBS:
            return True
        if len(word) > 4 and word.endswith("ed"):
            return True
    return False


_LOWERCASE_SAFE = {
    "the", "this", "it", "in", "these", "there", "as", "for", "by", "a", "an",
    "their", "they", "its", "most", "many", "such", "at", "on", "from", "to",
}


def _pattern(phrase: str) -> "re.Pattern[str]":
    head = r"\b" if phrase[:1].isalnum() else ""
    tail = r"\b" if phrase[-1:].isalnum() else ""
    return re.compile(head + re.escape(phrase) + tail, re.IGNORECASE)


def _case_like(sample: str, replacement: str) -> str:
    """Copy a leading capital from the matched text onto the replacement."""
    if not replacement:
        return replacement
    if sample[:1].isupper() and replacement[:1].islower():
        return replacement[0].upper() + replacement[1:]
    return replacement


def _capitalise_first_word(sentence: str) -> str:
    ws = tx.words(sentence)
    if not ws:
        return sentence
    head = ws[0]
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
        for phrase, replacement in lx.REPLACEMENTS:
            if phrase.endswith(","):
                # Comma-suffixed entries are sentence openers ("Furthermore,").
                # Rewriting them mid-clause produces things like "point, plus, is",
                # so only fire at the start of a sentence.
                regex = re.compile(
                    r"(^|[.!?][ \t]+|\n)" + re.escape(phrase), re.IGNORECASE
                )

                def swap(match: "re.Match[str]", repl: str = replacement) -> str:
                    self.stats["cliches"] += 1
                    body = match.group(0)[len(match.group(1)):]
                    return match.group(1) + _case_like(body, repl)

                text = regex.sub(swap, text)
                continue

            regex = _pattern(phrase)

            def swap(match: "re.Match[str]", repl: str = replacement) -> str:  # noqa: F811
                self.stats["cliches"] += 1
                return _case_like(match.group(0), repl)

            text = regex.sub(swap, text)
        # "not only X but also Y" -> "both X and Y"
        text, n = re.subn(
            r"\bnot only\s+(.*?),?\s+but also\s+", r"both \1 and ", text,
            flags=re.IGNORECASE,
        )
        self.stats["cliches"] += n
        return text

    def _contract(self, text: str) -> str:
        for src, dst in lx.CONTRACTIONS:
            regex = re.compile(r"\b" + re.escape(src) + r"\b(?!\s*,)", re.IGNORECASE)

            def swap(match: "re.Match[str]", repl: str = dst) -> str:
                previous = text[:match.start()].rstrip().lower().split(" ")[-1]
                if previous in lx.COMPLEMENT_HEADS:
                    # "who we are" -> "who we're" is ungrammatical.
                    return match.group(0)
                self.stats["contractions"] += 1
                return _case_like(match.group(0), repl)

            text = regex.sub(swap, text)
        return text

    def _trim_intensifiers(self, text: str) -> str:
        """Drop adverbs models lean on ("highly", "significantly").

        Skipped after an article, so "a highly effective team" does not become
        "a effective team".
        """
        pattern = re.compile(
            r"\b(?:" + "|".join(lx.INTENSIFIERS) + r")\s+", re.IGNORECASE
        )

        def swap(match: "re.Match[str]") -> str:
            before = text[:match.start()].rstrip().lower()
            if before.endswith(" a") or before.endswith(" an"):
                return match.group(0)
            self.stats["intensifiers"] += 1
            return ""

        return pattern.sub(swap, text)

    def _drop_that(self, text: str) -> str:
        """Humans drop the optional "that"; models almost never do."""
        pattern = re.compile(
            r"\b(" + "|".join(lx.THAT_VERBS) + r")\s+that\b", re.IGNORECASE
        )
        text, count = pattern.subn(r"\1", text)
        self.stats["tightened"] += count
        return text

    def _fix_dashes(self, text: str) -> str:
        n = text.count("\u2014")
        if not n:
            return text
        self.stats["em_dashes"] += n

        # A pair of dashes around a short aside is a parenthetical: keep it
        # parenthetical instead of flattening it into two commas.
        for aside in re.findall(r"[ \t]*\u2014[^\u2014]{1,120}?\u2014[ \t]*", text):
            inner = aside.strip(" \t\u2014")
            if 1 <= len(tx.words(inner)) <= 14:
                text = text.replace(aside, " (" + inner + ") ", 1)
                self.stats["parentheticals"] += 1

        def swap(match: "re.Match[str]") -> str:
            tail = text[match.end():]
            first = (tx.words(tail) or [""])[0].lower().split("'")[0]
            # "location — it's about scope" needs a semicolon, not a comma.
            return "; " if first in lx.CLAUSE_STARTS else ", "

        text = re.sub(r"[ \t]*\u2014[ \t]*", swap, text)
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

        for marker, lead in lx.SPLIT_MARKERS:
            start = sentence.find(marker)
            while start != -1:
                left_words = len(tx.words(sentence[:start]))
                right_words = len(tx.words(sentence[start + len(marker):]))

                tail = sentence[start + len(marker):].lstrip()
                tail_words = tx.words(tail)
                first = (tail_words or [""])[0].lower().split("'")[0]
                if lead in ("And ", "But ", "So ", "Yet "):
                    # Both halves have to be clauses. "The spices of Asia, the
                    # dishes of Italy, and the stews of Europe" has no verb on
                    # the left, so splitting it leaves a fragment.
                    left_is_clause = _has_verb(tx.words(sentence[:start]))
                    if first in lx.PRONOUN_STARTS:
                        right_is_clause = True
                    elif first in ("the", "a", "an"):
                        right_is_clause = _has_verb(tail_words[:5])
                    else:
                        right_is_clause = False
                    if not (left_is_clause and right_is_clause):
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
            if len(tx.words(s)) > 13 or len(tx.words(s)) < 6:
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
        if len(tx.words(paragraph)) <= limit:
            return [paragraph]
        sents = tx.split_paragraph(paragraph)
        if len(sents) < 4:
            return [paragraph]

        total = len(tx.words(paragraph))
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