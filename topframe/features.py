"""Feature extraction.

Everything is a hand-rolled statistic over the raw string. No embeddings, no
tokenizer download, no vocabulary file. A 500-word document takes well under a
millisecond on a laptop, and the whole process stays around 10 MB.
"""

import math
import re
from collections import Counter
from typing import Dict, List, Optional

from . import lexicons as lx
from . import text as tx

_TRIAD = re.compile(r"\b[A-Za-z']+,\s+[A-Za-z']+,\s+and\s+[A-Za-z']+")
_PUNCT = "!?;:()\"'-"


def _mean(values: List[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _stdev(values: List[float]) -> float:
    if len(values) < 2:
        return 0.0
    m = _mean(values)
    return math.sqrt(sum((v - m) ** 2 for v in values) / len(values))


def _cv(values: List[float]) -> Optional[float]:
    m = _mean(values)
    if m <= 0 or len(values) < 2:
        return None
    return _stdev(values) / m


def features(text: str) -> Dict[str, Optional[float]]:
    """Return raw feature values. ``None`` means "not measurable here"."""
    text = tx.clean(text)
    paras = tx.paragraphs(text)
    sents = tx.sentences(text)
    ws = tx.words(text)
    n_words = len(ws)
    n_sents = len(sents)
    lowered = text.lower()

    if n_words == 0 or n_sents == 0:
        return {}

    sent_lengths = [len(tx.words(s)) for s in sents]
    mean_len = _mean(sent_lengths)
    lower_words = [w.lower() for w in ws]

    cliches = sum(lowered.count(phrase) for phrase in lx.CLICHES)
    transitions = 0
    uniform_starts = 0
    for s in sents:
        first_two = " ".join(tx.words(s)[:2]).lower()
        head = tx.first_word(s)
        if first_two in lx.TRANSITIONS or head in lx.TRANSITIONS:
            transitions += 1
        if head in lx.COMMON_OPENERS or head in lx.TRANSITIONS:
            uniform_starts += 1

    fourgrams = Counter(
        tuple(lower_words[i:i + 4]) for i in range(0, max(0, n_words - 3))
    )
    grams_total = sum(fourgrams.values())
    grams_repeated = grams_total - len(fourgrams)

    openers = [tx.first_word(s) for s in sents]
    para_lengths = [len(tx.words(p)) for p in paras if len(tx.words(p)) >= 10]

    return {
        "burstiness": _cv([float(v) for v in sent_lengths]),
        "mean_sent_len": mean_len,
        "near_mean": sum(1 for v in sent_lengths if abs(v - mean_len) <= 2) / n_sents,
        "contraction_rate": tx.contractions(text) / n_words * 100,
        "cliche_density": cliches / n_words * 100,
        "transition_rate": transitions / n_words * 100,
        "em_dash_per_k": text.count("\u2014") / max(1, len(text)) * 1000,
        "commas_per_sent": text.count(",") / n_sents,
        "ttr_root": len(set(lower_words)) / math.sqrt(n_words),
        "repeat4": grams_repeated / grams_total if grams_total else 0.0,
        "opener_div": len(set(openers)) / n_sents,
        "punct_variety": float(len({c for c in _PUNCT if c in text})),
        "mean_word_len": _mean([float(len(w)) for w in ws]),
        "para_cv": _cv([float(v) for v in para_lengths]) if len(para_lengths) >= 2 else None,
        "triad_rate": len(_TRIAD.findall(text)) / n_words * 100,
        "question_rate": sum(1 for s in sents if s.rstrip().endswith("?")) / n_words * 100,
        "start_uniformity": uniform_starts / n_sents,
    }