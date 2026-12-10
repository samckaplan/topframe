"""Scoring: turn features into a 0-100 "reads like a model wrote it" number.

This is a calibrated heuristic, not a classifier with weights learned from
data. Each feature is mapped onto a 0-1 axis between "typical human value" and
"typical model value", then averaged with fixed weights and squashed through a
logistic so the reported score spreads out nicely.
"""

import math
from typing import Dict, List, Optional

from . import features as feat
from . import lexicons as lx
from . import text as tx

# name: (weight, typical human, typical model, human label, unit)
RAMPS: Dict[str, tuple] = {
    "burstiness":        (0.16, 0.70, 0.35, "sentence-length variance", "cv"),
    "mean_sent_len":     (0.08, 17.0, 27.0, "mean sentence length", "words"),
    "near_mean":         (0.05, 0.18, 0.38, "sentences near mean length", "share"),
    "contraction_rate":  (0.10, 2.40, 0.15, "contractions", "/100w"),
    "cliche_density":    (0.15, 0.08, 1.50, "cliche phrases", "/100w"),
    "transition_rate":   (0.10, 0.40, 1.90, "transition openers", "/100w"),
    "em_dash_per_k":     (0.05, 0.30, 2.20, "em dashes", "/1k char"),
    "commas_per_sent":   (0.05, 1.30, 2.60, "commas per sentence", "count"),
    "opener_div":        (0.05, 0.60, 0.30, "sentence-opener variety", "share"),
    "punct_variety":     (0.04, 4.50, 2.50, "punctuation variety", "kinds"),
    "mean_word_len":     (0.03, 4.55, 5.35, "mean word length", "chars"),
    "para_cv":           (0.04, 0.60, 0.22, "paragraph-length variance", "cv"),
    "triad_rate":        (0.03, 0.25, 1.10, "three-item lists", "/100w"),
    "question_rate":     (0.03, 1.10, 0.15, "questions", "/100w"),
    "start_uniformity":  (0.04, 0.35, 0.70, "uniform sentence starts", "share"),
}


VERDICTS = (
    (20, "likely human"),
    (40, "leaning human"),
    (60, "mixed / unclear"),
    (78, "leaning AI"),
    (101, "likely AI"),
)


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if x < lo else hi if x > hi else x


def _ai_ness(value: float, human: float, model: float) -> float:
    if human == model:
        return 0.5
    return _clamp((value - human) / (model - human))


def _verdict(score: float) -> str:
    for ceiling, label in VERDICTS:
        if score < ceiling:
            return label
    return "likely AI"


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def _suspects(text: str, limit: int = 3) -> List[dict]:
    """Per-sentence reasons, so the score is explainable instead of a black box."""
    scored = []
    for sentence in tx.sentences(text):
        ws = tx.words(sentence)
        if not ws:
            continue
        reasons = []
        points = 0.0
        low = sentence.lower()

        hits = [p for p in lx.CLICHES if p in low]
        if hits:
            points += 3.0
            reasons.append("cliche: " + ", ".join(hits[:2]))

        head = " ".join(ws[:2]).lower()
        if head in lx.TRANSITIONS or ws[0].lower() in lx.TRANSITIONS:
            points += 2.0
            reasons.append("formulaic opener: " + ws[0].lower())

        if len(ws) >= 30:
            points += 2.0
            reasons.append("%d words, no breathing room" % len(ws))
        elif len(ws) >= 24:
            points += 1.0
            reasons.append("%d-word sentence" % len(ws))

        if tx.contractions(sentence) == 0 and len(ws) >= 14:
            points += 1.0
            reasons.append("no contractions")

        if "\u2014" in sentence:
            points += 1.0
            reasons.append("em dash")

        if points >= 2.0:
            scored.append((points, sentence, reasons))

    scored.sort(key=lambda row: row[0], reverse=True)
    return [
        {"text": s, "reasons": r}
        for _, s, r in scored[:limit]
    ]


def detect(text: str) -> dict:
    values = feat.features(text)
    n_words = tx.word_count(text)
    n_sents = len(tx.sentences(text))

    if not values:
        return {
            "score": 0,
            "verdict": "not enough text",
            "confidence": 0.0,
            "words": 0,
            "sentences": 0,
            "signals": [],
            "suspects": [],
        }

    total_weight = 0.0
    weighted = 0.0
    signals = []
    for name, (weight, human, model, label, unit) in RAMPS.items():
        value = values.get(name)
        if value is None:
            continue
        ness = _ai_ness(value, human, model)
        total_weight += weight
        weighted += weight * ness
        signals.append({
            "name": name,
            "label": label,
            "value": round(value, 3),
            "unit": unit,
            "ai_ness": round(ness, 3),
            "weight": weight,
        })

    average = weighted / total_weight if total_weight else 0.5
    score = 100.0 * _sigmoid(7.0 * (average - 0.5))
    score = round(score, 1)

    # Short samples are noisy: 40 words cannot establish a rhythm.
    confidence = _clamp(n_words / 220.0, 0.15, 1.0)
    if n_words < 60:
        confidence = min(confidence, 0.3)

    signals.sort(key=lambda s: s["weight"] * abs(s["ai_ness"] - 0.5), reverse=True)

    return {
        "score": score,
        "verdict": _verdict(score) if n_words >= 40 else "too short to judge",
        "confidence": round(confidence, 2),
        "words": n_words,
        "sentences": n_sents,
        "signals": signals,
        "suspects": _suspects(text),
    }