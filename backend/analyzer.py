from __future__ import annotations

import os
from functools import lru_cache
from typing import Iterable

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer


LABEL_THRESHOLDS = {
    "very_positive": 0.6,
    "positive": 0.2,
    "negative": -0.2,
    "very_negative": -0.6,
}

# Some environments (especially constrained local setups) crash at runtime when torch
# initializes OpenMP shared memory. Keep transformer opt-in, VADER remains default.
ENABLE_TRANSFORMER = os.getenv("USE_TRANSFORMER", "false").strip().lower() not in {
    "0",
    "false",
    "no",
}


@lru_cache(maxsize=1)
def _vader() -> SentimentIntensityAnalyzer:
    return SentimentIntensityAnalyzer()


@lru_cache(maxsize=1)
def _transformer_pipeline():
    if not ENABLE_TRANSFORMER:
        return None

    try:
        from transformers import pipeline

        return pipeline(
            "sentiment-analysis",
            model="distilbert-base-uncased-finetuned-sst-2-english",
        )
    except Exception:
        return None


def _clamp(score: float) -> float:
    return max(-1.0, min(1.0, round(score, 4)))


def _normalize_text(text: str) -> str:
    cleaned = " ".join((text or "").split()).strip()
    return cleaned[:512] if cleaned else ""


def _transformer_scores(texts: list[str]) -> list[float] | None:
    model = _transformer_pipeline()
    if model is None:
        return None

    try:
        results = model(texts, truncation=True)
        if isinstance(results, dict):
            results = [results]
        if len(results) != len(texts):
            return None

        scores: list[float] = []
        for result in results:
            label = str(result.get("label", "")).upper()
            confidence = float(result.get("score", 0.0))
            signed = confidence if label == "POSITIVE" else -confidence
            scores.append(_clamp(signed))
        return scores
    except Exception:
        return None


def score_texts(texts: Iterable[str]) -> list[float]:
    payload = [_normalize_text(text) for text in texts]
    if not payload:
        return []

    transformer_scores = _transformer_scores(payload)
    if transformer_scores is not None:
        return transformer_scores

    vader = _vader()
    return [
        _clamp(float(vader.polarity_scores(text).get("compound", 0.0)))
        for text in payload
    ]


def score_text(text: str) -> float:
    scores = score_texts([text])
    return scores[0] if scores else 0.0


def label_from_score(score: float) -> str:
    if score > LABEL_THRESHOLDS["very_positive"]:
        return "very_positive"
    if score > LABEL_THRESHOLDS["positive"]:
        return "positive"
    if score < LABEL_THRESHOLDS["very_negative"]:
        return "very_negative"
    if score < LABEL_THRESHOLDS["negative"]:
        return "negative"
    return "neutral"
