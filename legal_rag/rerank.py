"""Supervised clause reranker API helper and POC experiment web form."""
from __future__ import annotations

import time
from functools import lru_cache
from pathlib import Path

import joblib

from experiments.model import (
    TARGET_DOC_ID,
    ablation_explanation,
    compute_query_features,
    load_clause_records,
    predict_scores,
)

ROOT = Path(__file__).resolve().parents[1]
SELECTED_MODEL_PATH = ROOT / "artifacts" / "selected.joblib"


class ServiceUnavailableError(RuntimeError):
    """Raised when model artifacts or PDF corpus are missing."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@lru_cache(maxsize=1)
def _load_bundle() -> dict:
    if not SELECTED_MODEL_PATH.is_file():
        raise ServiceUnavailableError(
            "MODEL_UNAVAILABLE",
            "Selected reranker artifact not found. Run `python -m experiments.train` first.",
        )
    return joblib.load(SELECTED_MODEL_PATH)


@lru_cache(maxsize=1)
def _load_clauses() -> dict[int, dict]:
    try:
        return load_clause_records()
    except (FileNotFoundError, ValueError) as exc:
        raise ServiceUnavailableError("CORPUS_UNAVAILABLE", str(exc)) from exc


def validate_rerank_request(body: object) -> tuple[str, int]:
    """Validate allowlisted fields for POST /api/v1/legal/rerank."""
    if not isinstance(body, dict) or set(body) - {"query", "top_k"}:
        raise ValueError("Only 'query' and optional 'top_k' fields are allowed")

    query = body.get("query")
    if not isinstance(query, str):
        raise ValueError("query must be a string")
    cleaned = query.strip()
    if not 3 <= len(cleaned) <= 300:
        raise ValueError("query length must be 3-300 characters")

    top_k = body.get("top_k", 3)
    if isinstance(top_k, bool) or not isinstance(top_k, int) or not 1 <= top_k <= 5:
        raise ValueError("top_k must be an integer between 1 and 5")

    return cleaned, top_k


def rerank_clauses(body: object) -> dict:
    """Rank PT_SUBDIVISION_2552 clauses 7-40 using the selected supervised model."""
    query, top_k = validate_rerank_request(body)
    bundle = _load_bundle()
    clause_records = _load_clauses()

    t0 = time.perf_counter()
    ordered_ids, X_q = compute_query_features(
        query, clause_records, bundle["vectorizers"]
    )
    scores = predict_scores(bundle, X_q)
    ranked_indices = sorted(
        range(len(ordered_ids)),
        key=lambda i: (-float(scores[i]), ordered_ids[i]),
    )[:top_k]

    results = []
    for idx in ranked_indices:
        cid = ordered_ids[idx]
        rec = clause_records[cid]
        results.append(
            {
                "document_id": TARGET_DOC_ID,
                "clause": cid,
                "pages": rec["pages"],
                "score": round(float(scores[idx]), 4),
                "text": rec["text"][:600],
                "explanation": ablation_explanation(bundle, X_q[idx], top_k=3),
            }
        )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    return {
        "model_version": bundle["version"],
        "scope": f"{TARGET_DOC_ID} (clauses 7-40)",
        "query": query,
        "top_k": top_k,
        "candidate_count": len(ordered_ids),
        "processing_ms": round(elapsed_ms, 3),
        "results": results,
        "legal_eligibility": None,
    }


def render_rerank_page() -> str:
    """Return minimal HTML POC interface for testing POST /api/v1/legal/rerank."""
    return """<!DOCTYPE html>
<html lang="th">
<head>
<meta charset="utf-8">
<title>Legal Clause Reranker POC</title>
<style>
body { font-family: system-ui, sans-serif; max-width: 880px; margin: 24px auto; padding: 0 16px; color: #0f172a; }
.warn { background: #fef3c7; border: 1px solid #f59e0b; padding: 10px 14px; border-radius: 6px; margin-bottom: 16px; }
.row { display: flex; gap: 8px; margin-bottom: 12px; }
input[type=text] { flex: 1; padding: 8px 10px; font-size: 15px; }
input[type=number] { width: 72px; padding: 8px; font-size: 15px; }
button { padding: 8px 16px; font-size: 15px; cursor: pointer; background: #1d4ed8; color: #fff; border: 0; border-radius: 4px; }
.card { border: 1px solid #cbd5e1; border-radius: 6px; padding: 12px; margin-top: 12px; }
.meta { font-size: 13px; color: #475569; margin-bottom: 6px; }
pre { background: #f8fafc; padding: 10px; overflow-x: auto; font-size: 12px; }
</style>
</head>
<body>
<h1>Supervised Legal Clause Reranker (POC)</h1>
<div class="warn"><strong>Scope Notice:</strong> Ranks clauses 7–40 of <code>PT_SUBDIVISION_2552</code> only. Relevance score is not legal approval (<code>legal_eligibility: null</code>).</div>
<form id="rerank-form" class="row">
  <input id="query" type="text" value="ระบบท่อและรางระบายน้ำในโครงการ" minlength="3" maxlength="300" required />
  <input id="top_k" type="number" value="3" min="1" max="5" />
  <button type="submit">Rerank</button>
</form>
<div id="status"></div>
<div id="results"></div>
<script>
document.getElementById('rerank-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const statusEl = document.getElementById('status');
  const resultsEl = document.getElementById('results');
  statusEl.textContent = 'Running...';
  resultsEl.innerHTML = '';
  const query = document.getElementById('query').value;
  const top_k = Number(document.getElementById('top_k').value);
  const res = await fetch('/api/v1/legal/rerank', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, top_k }),
  });
  const data = await res.json();
  if (!res.ok) {
    statusEl.textContent = `Error ${res.status}: ${data.error} (${data.message || ''})`;
    return;
  }
  statusEl.textContent = `Model ${data.model_version} | ${data.candidate_count} candidates | ${data.processing_ms} ms | legal_eligibility=${data.legal_eligibility}`;
  resultsEl.innerHTML = data.results.map(r => `
    <div class="card">
      <div class="meta"><strong>Clause ${r.clause}</strong> (${r.document_id}, PDF pages: ${r.pages.join(', ')}) | Score: <strong>${r.score}</strong></div>
      <p>${r.text}</p>
      <div class="meta">Local Ablation: ${r.explanation.map(x => `${x.feature}=${x.value} (Δ ${x.score_delta >= 0 ? '+' : ''}${x.score_delta})`).join(' | ')}</div>
    </div>
  `).join('');
});
</script>
</body>
</html>
"""
