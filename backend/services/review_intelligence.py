"""One lazy review bundle per FastAPI process. Uploaded reviews stay in memory."""

import itertools
import logging
import re
from collections import Counter
from datetime import UTC, datetime
from importlib.util import find_spec
from threading import Lock

import numpy as np
from fastapi import HTTPException
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer

from backend.services.review_model import predict, restore
from backend.services.review_text import DATA, LABELS, LIMIT, MODELS, clean, load

log = logging.getLogger("uvicorn.error")
ASPECTS = {
    "Battery": "battery|charging|charge|drains",
    "Display": "screen|display",
    "Camera": "lens|camera|photo|focus",
    "Performance": "performance|fast|speed|slow|response",
    "Heating": "heat|heats|hot|heating",
    "Price": "money|price|cost|value",
    "Quality": "quality|build|fabric|stitching|finish",
    "Packaging": "packaging|box|package",
    "Delivery": "delivery|arrived|shipping|late",
    "Support": "service|customer support|unhelpful",
    "Sound": "speakers|sound|bass|audio|microphone",
    "Comfort": "comfort|fit|strap|grip|sole",
    "Design": "design|colour|keyboard|trackpad",
    "Durability": "durability|broken|stopped working|damage",
}
PATTERNS = {k: re.compile(r"\b(?:" + v + r")\b") for k, v in ASPECTS.items()}
STOP = ENGLISH_STOP_WORDS - {"not", "never", "no", "cannot", "hardly", "barely"}
PUBLIC = [
    "review_id",
    "customer_id",
    "product_id",
    "product_name",
    "category",
    "brand",
    "review_title",
    "review_text",
    "actual_rating",
    "review_date",
    "verified_purchase",
    "helpful_votes",
    "sentiment",
    "predicted_rating",
    "confidence",
]


def mentioned(text):
    return [key for key, pattern in PATTERNS.items() if pattern.search(text)]


def phrases(texts):
    """Document counts, distinct from both keyword relevance and neural attribution."""
    words, pairs = Counter(), Counter()
    for text in texts:
        tokens = text.split()
        words.update({w for w in tokens if w not in STOP and w.isalpha()})
        pairs.update(
            {
                a + " " + b
                for a, b in itertools.pairwise(tokens)
                if a not in STOP and b not in STOP
            }
        )
    return {
        "words": dict(words.most_common(12)),
        "phrases": dict(pairs.most_common(10)),
    }


def keywords(df):
    return {
        label: phrases(df.loc[df.sentiment == label, "cleaned_review"])
        for label in LABELS
    }


def counts(values, labels):
    return {
        str(key): int(n)
        for key, n in values.value_counts().reindex(labels, fill_value=0).items()
    }


def totals(df):
    n = len(df)
    result = {
        "total_reviews": n,
        "sentiment_distribution": counts(df.sentiment, LABELS),
        "rating_distribution": counts(df.predicted_rating, range(1, 6)),
        "average_predicted_rating": float(df.predicted_rating.mean()) if n else None,
        "average_confidence": float(df.confidence.mean()) if n else None,
    }
    result["percentages"] = {
        k: round(v * 100 / max(n, 1), 2)
        for k, v in result["sentiment_distribution"].items()
    }
    if "actual_rating" in df and df.actual_rating.notna().any():
        result.update(
            average_actual_rating=float(df.actual_rating.mean()),
            actual_distribution=counts(df.actual_rating, range(1, 6)),
        )
    return result


def groups(df, key):
    """One groupby pass for product, segment, brand, date or risk breakdowns."""
    records = []
    for name, g in df.groupby(key):
        row = dict(
            name=str(name),
            count=len(g),
            average=round(float(g.actual_rating.mean()), 2),
            **counts(g.sentiment, LABELS),
        )
        if key == "product_name":
            row.update(
                product_id=int(g.product_id.iloc[0]),
                category=g.category.iloc[0],
                brand=g.brand.iloc[0],
            )
        if key in ("product_name", "segment"):
            row["complaints"] = dict(
                Counter(
                    a
                    for items in g.loc[g.sentiment == "Negative", "mentions"]
                    for a in items
                ).most_common(3)
            )
        records.append(row)
    return records


def action(label, aspects):
    issues = [a["aspect"] for a in aspects if a["sentiment"] == "Negative"]
    if issues:
        return (
            "Check reported concerns about "
            + ", ".join(issues).lower()
            + " before following up."
        )
    return {
        "Positive": "Check which strengths recur before featuring them.",
        "Negative": "Request details and check whether a replacement is needed.",
        "Neutral": "Ask which part of the experience could improve.",
    }[label]


class ReviewEngine:
    def __init__(self, folder, path):
        self.model, self.vec, self.meta = restore(folder)
        self.frame, _ = load(path)
        df = self.frame
        self.known = set(self.vec.get_vocabulary()[2:])
        self.emb = self.model.get_layer("embedding").get_weights()[0]
        self.tfidf = TfidfVectorizer(ngram_range=(1, 3), min_df=2, max_features=16000)
        self.tfidf.fit(df.loc[df.split == "train", "cleaned_review"])
        self.terms = self.tfidf.get_feature_names_out()
        # Stored predictions are descriptive. Only the separate test report measures performance.
        scores = [
            self.infer(df.cleaned_review.iloc[i : i + 256].tolist())[1]
            for i in range(0, len(df), 256)
        ]
        s = np.vstack([x["sentiment"] for x in scores])
        df["sentiment"] = np.asarray(LABELS)[s.argmax(1)]
        df["confidence"] = s.max(1)
        df["predicted_rating"] = np.vstack([x["rating"] for x in scores]).argmax(1) + 1
        df["month"] = df.review_date.str[:7]
        df["mentions"] = df.cleaned_review.apply(mentioned)
        self.timestamp = datetime.now(UTC).isoformat()
        self.products = groups(df, "product_name")

    def infer(self, texts):
        try:
            ids = self.vec(texts).numpy()
            return ids, predict(self.model, ids)
        except Exception as exc:
            log.exception("Review inference failed")
            raise HTTPException(
                503, "Review inference unavailable. Retry later."
            ) from exc

    def prepare(self, raw):
        text = clean(raw)
        words = text.split()[:LIMIT]
        known = [w for w in words if w in self.known and w.isalpha() and w not in STOP]
        if (
            not known
            or len(words) < 2
            or len(raw) > 3000
            or sum(w in self.known for w in words) < len(words) * 0.25
        ):
            raise ValueError(
                "Enter at least two words of recognizable English feedback (3,000 character limit)."
            )
        return text

    def analyze(self, items, explain=False):
        """Run the batch, clause approximations and optional leave-one-word-out probes."""
        texts = [self.prepare(item["review_text"]) for item in items]
        ids, probs = self.infer(texts)
        terms = self.tfidf.transform(texts)
        clauses, indices = [], []
        for item in items:
            mapping = {}
            for clause in re.split(
                r"[.,;!?]|\b(?:but|although|however|yet)\b",
                item["review_text"],
                flags=re.IGNORECASE,
            ):
                part = clean(clause)
                found = mentioned(part)
                if found and len(mapping) < len(ASPECTS):
                    for key in found:
                        mapping.setdefault(key, len(clauses))
                    clauses.append(part)
            indices.append(mapping)
        labels = []
        for offset in range(0, len(clauses), 256):
            labels.extend(
                self.infer(clauses[offset : offset + 256])[1]["sentiment"].argmax(1)
            )
        results = []
        for i, item in enumerate(items):
            s, r = probs["sentiment"][i], probs["rating"][i]
            label = LABELS[s.argmax()]
            aspects = [
                {"aspect": k, "sentiment": LABELS[labels[j]]}
                for k, j in indices[i].items()
            ]
            vector = terms[i : i + 1]
            ranked = self.terms[vector.indices[np.argsort(-vector.data)]]
            top = [str(t) for t in ranked if all(w not in STOP for w in t.split())][:7]
            result = dict(
                item,
                cleaned_review=texts[i],
                sentiment=label,
                confidence=float(s.max()),
                confidence_percentage=round(100 * s.max(), 2),
                predicted_rating=int(r.argmax()) + 1,
                rating_confidence=float(r.max()),
                expected_rating=float(r @ np.arange(1, 6)),
                sentiment_probabilities=dict(
                    zip([l.lower() for l in LABELS], s.tolist())
                ),
                rating_probabilities=dict(zip("12345", r.tolist())),
                rating_derived=[float(r[:2].sum()), float(r[2]), float(r[3:].sum())],
                keywords=top,
                aspects=aspects,
                insight=action(label, aspects),
                model_version=self.meta["model_version"],
            )
            result["unknown_words"] = sum(
                w not in self.known for w in texts[i].split()[:LIMIT]
            )
            if explain:
                words = texts[i].split()
                idx = list(dict.fromkeys(w for w in words[:LIMIT] if w in self.known))[
                    :40
                ]
                probes = [" ".join(x for x in words if x != w) for w in idx]
                pairs = [(w, t) for w, t in zip(idx, probes) if t]
                shifts = {}
                if pairs:
                    changed = self.infer([t for _, t in pairs])[1]["sentiment"]
                    shifts = {
                        w: round(float((s[2] - s[0] - p[2] + p[0]) * 100), 3)
                        for (w, _), p in zip(pairs, changed)
                    }
                result.update(
                    tokens=words,
                    sequence=ids[i].tolist(),
                    truncated=2 * len(words) - 1 > LIMIT,
                    contributions=shifts,
                    embedding_preview=self.emb[
                        ids[i, : min(len(words), 6)], :6
                    ].tolist(),
                )
            results.append(result)
        return results


class ReviewService:
    """Loading failure affects only this module. Subsequent requests can retry."""

    def __init__(self, folder=MODELS, path=DATA):
        self.folder, self.path = folder, path
        self.lock = Lock()
        self.engine = None

    def get(self):
        with self.lock:
            if self.engine is None:
                try:
                    self.engine = ReviewEngine(self.folder, self.path)
                except Exception as exc:
                    log.exception("Review bundle unavailable")
                    raise HTTPException(
                        503, "Check the review model, vocabulary and dataset."
                    ) from exc
            return self.engine

    def health(self):
        try:
            meta = self.get().meta
        except HTTPException:
            meta = {}
        return {
            "status": "ready" if meta else "unavailable",
            "model_loaded": bool(meta),
            "sentiment_available": bool(meta),
            "rating_available": bool(meta),
            "tensorflow_available": find_spec("tensorflow") is not None,
            "vocabulary_available": (self.folder / "review_vocabulary.json").is_file(),
            "dataset_available": self.path.is_file(),
            "model_version": meta.get("model_version"),
            "last_training_date": meta.get("training_date"),
        }
