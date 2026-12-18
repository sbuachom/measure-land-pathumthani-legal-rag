"""Feature engineering and supervised classifier definitions for clause reranking.

This module is an offline/POC ranker over PT_SUBDIVISION_2552 (clauses 7-40).
Relevance scores rank candidate clauses only; they never determine legal approval.
"""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from legal_rag.pdf_rag import DOCS, ROOT, clauses as extract_clauses, compact, norm

TARGET_DOC_ID = "PT_SUBDIVISION_2552"
CLAUSE_IDS = tuple(range(7, 41))
VALIDATION_CLAUSES = (8, 15, 20, 28, 31, 37)
TEST_CLAUSES = (9, 14, 18, 24, 34, 36)
TRAIN_CLAUSES = tuple(
    c for c in CLAUSE_IDS if c not in VALIDATION_CLAUSES and c not in TEST_CLAUSES
)

FEATURE_NAMES = [
    "TFIDF char2 cosine",
    "TFIDF char3 cosine",
    "TFIDF char4 cosine",
    "TFIDF char5 cosine",
    "Trigram coverage",
    "Trigram Jaccard",
    "Trigram freq overlap",
    "Bigram coverage",
    "Length ratio",
]


def split_for_clause(clause_id: int) -> str:
    """Return deterministic split name for a clause ID."""
    if clause_id in VALIDATION_CLAUSES:
        return "validation"
    if clause_id in TEST_CLAUSES:
        return "test"
    return "train"


def clean_feature_text(text: str) -> str:
    """Normalize text and strip leading clause-number headers to reduce label leakage."""
    normalized = norm(text)
    return re.sub(r"^ข้อ\s+\d+\s*", "", normalized).strip()


def load_clause_records() -> dict[int, dict]:
    """Load hash-verified clauses 7-40 from PT_SUBDIVISION_2552."""
    doc = DOCS[TARGET_DOC_ID]
    pdf_path = ROOT / doc["file"]
    if not pdf_path.is_file():
        raise FileNotFoundError(f"Missing corpus file: {pdf_path}")
    actual_sha = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    if actual_sha != doc["sha256"]:
        raise ValueError(f"SHA256 mismatch for {TARGET_DOC_ID}")

    raw_clauses = extract_clauses(TARGET_DOC_ID)
    records: dict[int, dict] = {}
    for cid in CLAUSE_IDS:
        page_map = raw_clauses.get(cid, {})
        if not page_map:
            raise ValueError(f"Missing clause {cid} in {TARGET_DOC_ID}")
        pages = sorted(page_map.keys())
        full_text = norm(" ".join(page_map[p] for p in pages))
        records[cid] = {
            "document_id": TARGET_DOC_ID,
            "clause": cid,
            "pages": pages,
            "text": full_text,
            "feature_text": clean_feature_text(full_text),
            "split": split_for_clause(cid),
        }
    return records


def fit_vectorizers(train_texts: list[str]) -> dict[int, TfidfVectorizer]:
    """Fit character n-gram TF-IDF vectorizers (n=2..5) strictly on training text."""
    vectorizers: dict[int, TfidfVectorizer] = {}
    cleaned = [compact(t) for t in train_texts if compact(t)]
    for n in (2, 3, 4, 5):
        vec = TfidfVectorizer(
            analyzer="char",
            ngram_range=(n, n),
            sublinear_tf=True,
            lowercase=False,
        )
        vec.fit(cleaned)
        vectorizers[n] = vec
    return vectorizers


def _char_ngrams(text: str, n: int) -> Counter:
    c = compact(text)
    if len(c) < n:
        return Counter()
    return Counter(c[i : i + n] for i in range(len(c) - n + 1))


def pair_feature_vector(
    query: str,
    clause_feature_text: str,
    vectorizers: dict[int, TfidfVectorizer],
    q_vecs: dict[int, object] | None = None,
    c_vecs: dict[int, object] | None = None,
) -> list[float]:
    """Compute the 9 similarity and lexical overlap features for a (query, clause) pair."""
    cq = compact(query)
    cc = compact(clause_feature_text)

    cosines: list[float] = []
    for n in (2, 3, 4, 5):
        vec = vectorizers[n]
        qv = q_vecs[n] if q_vecs is not None else vec.transform([cq])
        cv = c_vecs[n] if c_vecs is not None else vec.transform([cc])
        sim = float(cosine_similarity(qv, cv)[0, 0])
        cosines.append(sim)

    q3 = _char_ngrams(cq, 3)
    c3 = _char_ngrams(cc, 3)
    q3_keys, c3_keys = set(q3.keys()), set(c3.keys())
    tri_cov = len(q3_keys & c3_keys) / len(q3_keys) if q3_keys else 0.0
    tri_union = len(q3_keys | c3_keys)
    tri_jaccard = len(q3_keys & c3_keys) / tri_union if tri_union else 0.0
    q3_total = sum(q3.values())
    tri_freq = (
        sum(min(q3[g], c3[g]) for g in q3_keys) / q3_total if q3_total else 0.0
    )

    q2_keys = set(_char_ngrams(cq, 2).keys())
    c2_keys = set(_char_ngrams(cc, 2).keys())
    bi_cov = len(q2_keys & c2_keys) / len(q2_keys) if q2_keys else 0.0

    max_len = max(len(cq), len(cc))
    len_ratio = min(len(cq), len(cc)) / max_len if max_len else 0.0

    return cosines + [tri_cov, tri_jaccard, tri_freq, bi_cov, len_ratio]


def build_feature_matrix(
    pairs: list[dict],
    clause_records: dict[int, dict],
    vectorizers: dict[int, TfidfVectorizer],
) -> tuple[np.ndarray, np.ndarray]:
    """Build (X, y) feature and binary label arrays for a list of pair dicts."""
    clause_cache = {
        cid: {
            n: vectorizers[n].transform([compact(rec["feature_text"])])
            for n in (2, 3, 4, 5)
        }
        for cid, rec in clause_records.items()
    }
    query_cache: dict[str, dict[int, object]] = {}
    rows: list[list[float]] = []
    labels: list[int] = []
    for item in pairs:
        q = item["query"]
        cid = int(item["clause"])
        if q not in query_cache:
            cq = compact(q)
            query_cache[q] = {
                n: vectorizers[n].transform([cq]) for n in (2, 3, 4, 5)
            }
        rows.append(
            pair_feature_vector(
                q,
                clause_records[cid]["feature_text"],
                vectorizers,
                q_vecs=query_cache[q],
                c_vecs=clause_cache[cid],
            )
        )
        labels.append(int(item["label"]))
    return np.asarray(rows, dtype=np.float64), np.asarray(labels, dtype=np.int64)


def compute_query_features(
    query: str,
    clause_records: dict[int, dict],
    vectorizers: dict[int, TfidfVectorizer],
) -> tuple[list[int], np.ndarray]:
    """Compute feature matrix across all candidate clauses for a single query."""
    cq = compact(query)
    q_vecs = {n: vectorizers[n].transform([cq]) for n in (2, 3, 4, 5)}
    ordered_ids = sorted(clause_records.keys())
    rows = [
        pair_feature_vector(
            query,
            clause_records[cid]["feature_text"],
            vectorizers,
            q_vecs=q_vecs,
        )
        for cid in ordered_ids
    ]
    return ordered_ids, np.asarray(rows, dtype=np.float64)


def model_definitions() -> dict[str, tuple[list[int], object]]:
    """Return V1, V2, and V3 supervised classifier specs."""
    all_idx = list(range(len(FEATURE_NAMES)))
    return {
        "V1": (
            [1],  # TFIDF char3 cosine only
            Pipeline(
                [
                    ("scaler", StandardScaler()),
                    (
                        "clf",
                        LogisticRegression(
                            C=1.0,
                            max_iter=1000,
                            class_weight="balanced",
                            random_state=42,
                        ),
                    ),
                ]
            ),
        ),
        "V2": (
            all_idx,
            Pipeline(
                [
                    ("scaler", StandardScaler()),
                    (
                        "clf",
                        LogisticRegression(
                            C=0.5,
                            max_iter=1000,
                            class_weight="balanced",
                            random_state=42,
                        ),
                    ),
                ]
            ),
        ),
        "V3": (
            all_idx,
            RandomForestClassifier(
                n_estimators=150,
                max_depth=5,
                min_samples_leaf=3,
                class_weight="balanced",
                random_state=42,
                n_jobs=1,
            ),
        ),
    }


def predict_scores(bundle: dict, X_full: np.ndarray) -> np.ndarray:
    """Predict positive-class relevance probabilities from a saved model bundle."""
    idx = bundle["feature_indices"]
    return bundle["estimator"].predict_proba(X_full[:, idx])[:, 1]


def ablation_explanation(
    bundle: dict,
    row_full: np.ndarray,
    top_k: int = 3,
) -> list[dict]:
    """Compute local feature ablation deltas against training-set medians."""
    idx = bundle["feature_indices"]
    medians = np.asarray(bundle["train_medians"], dtype=np.float64)
    base_score = float(predict_scores(bundle, row_full.reshape(1, -1))[0])
    items: list[dict] = []
    for feat_idx in idx:
        perturbed = row_full.copy()
        perturbed[feat_idx] = medians[feat_idx]
        alt_score = float(predict_scores(bundle, perturbed.reshape(1, -1))[0])
        delta = base_score - alt_score
        items.append(
            {
                "feature": FEATURE_NAMES[feat_idx],
                "value": round(float(row_full[feat_idx]), 4),
                "score_delta": round(delta, 4),
            }
        )
    items.sort(key=lambda d: (-abs(d["score_delta"]), -d["value"], d["feature"]))
    return items[:top_k]
