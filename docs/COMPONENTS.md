# Component Documentation | Measure Land Pathum Thani Legal RAG

> **Disclaimer:** Research prototype only, not a legal approval or certified GIS overlay system. Always verify current gazetted laws, amendments, cadastral boundaries, and municipal requirements with the Department of Public Works and Town & Country Planning (DPT) and qualified legal/engineering reviewers.

---

## 1. Frontend (React + Vite + Leaflet / Measure Land)

| File | Role & Responsibilities |
|---|---|
| `index.html`, `src/main.jsx` | Vite SPA entry point mounting the React application and loading Tailwind/Leaflet styles. |
| `src/App.jsx` | Main interactive map shell: polygon drawing controls, area calculation, asynchronous DPT lookup (`POST /open-dpt` + `GET /job-status/<job_id>`), 2-field DPT identity display (`zone_color`, `zone_code`), and automatic trigger for the Legal RAG panel. |
| `public/landMeasureCore.js` | Core map geometry, measurement, unit conversion (sq.m / rai-ngan-wah), and GIS drawing helper logic integrated into Measure Land. |
| `src/LegalRagPanel.jsx` | Multi-mode Legal RAG UI supporting **Actual Polygon**, **PDF Real Demo** (6 curated Pathum Thani cases), and **Synthetic 100-Parcel Demo** tabs; renders per-use screening statuses (`detached`, `semi_detached`, `townhouse`), separate percentage denominators, clickable PDF page citations, illustrative layout area budget calculator, and JSON export. |
| `src/styles.css`, `src/legalRag.css`, `src/tailwind.css` | UI styling for the Measure Land workspace and Legal RAG drawer/modal. |

---

## 2. Backend Server & DPT/BMA Automation

| File | Role & Responsibilities |
|---|---|
| `selenium_dpt_server.py` | Flask application server (`127.0.0.1:5000`) providing `/health`, `POST /open-dpt`, and `GET /job-status/<job_id>`, and registering the `legal_rag` Blueprint (`create_legal_blueprint(JOBS, JOB_INPUTS)`). Uses `parse_dpt_appdata()` as a strict allowlist to extract zoning identity (`zone_color`, `zone_code`, plan metadata) while discarding DPT legal summary/prohibition text (`data2`). Retains separate Bangkok (BMA) fallback logic that is excluded from Pathum Thani PDF RAG. |
| `RUN_APP.bat` | Windows convenience launcher that starts both the Flask backend and the Vite React dev server. |

---

## 3. Core Legal RAG Package (`legal_rag/`)

| File | Role & Responsibilities |
|---|---|
| `legal_rag/__init__.py` | Package marker exposing `LegalEngine` and RAG modules. |
| `legal_rag/zoning.py` | `normalize_code()`, `plan_id()`, `legend_row()`, and `zoning_identity()`. Normalizes Thai digits and zone prefixes, routes strictly by exact plan name and original gazette year (`province`, `lamlukka`, `nongsuea`, `tkl`, `city`), resolves missing colors from plan-specific legends (labelled as candidate), and flags conflicts or year mismatches so invalid inputs fail closed. |
| `legal_rag/pdf_rag.py` | Hash-verified PDF ingestion (`PyMuPDF` / `fitz`), Thai PUA/Unicode normalization (`norm`, `compact`), OCR sidecar loading (`ocr_unverified` kept separate from numeric rules), clause/page-bounded chunking (~750 chars, 120 overlap), character trigram TF-IDF/cosine ranking (`rank`), source-bound rule indicators (`candidate`, `evaluate_pdf`), and optional local Ollama/Qwen claim generation with strict citation ID and normalized substring validation. |
| `legal_rag/integration.py` | Boundary between Measure Land and Legal RAG: `validate_polygon()` (closed, simple GeoJSON Polygon with 3–200 vertices, non-self-intersecting, canonical SHA-256 hash), `point_in_polygon()`, `point_context()` (binds `dpt_job_id` to exact polygon hash and point-in-polygon), `PDF_CASES` (6 real-PDF demo cases), `layout_scenario()` (illustrative `S <= (A - N) / 1.05` calculator under Clause 34), and `assess()` dispatching `actual`, `pdf_demo`, and `demo` modes. |
| `legal_rag/rerank.py` | Serves the supervised clause reranker POC: `@lru_cache` loading of `artifacts/selected.joblib`, allowlist validation (`query` 3–300 chars, `top_k` integer 1–5), `rerank_clauses()` returning ranked clauses with local feature ablation deltas and `legal_eligibility: null`, and `render_rerank_page()` for the HTML test form. |
| `legal_rag/routes.py` | Flask Blueprint registering: `GET /api/v1/legal/health`, `GET /api/v1/legal/cases`, `GET /api/v1/legal/pdf-cases`, `GET /api/v1/legal/corpus`, `GET /api/v1/legal/pdf/<doc_id>` (allowlisted PDF serving), `POST /api/v1/legal/assess` (max 64 KB), `POST /api/v1/legal/rerank` (max 16 KB), and `GET /experiments/rerank`. |
| `legal_rag/engine.py` | Isolated synthetic-fixture retrieval + rule engine (`LegalEngine`, `Retriever`, `extract_with_ollama`, `validated_extraction`) used strictly for the 100 synthetic demo cases (`mode="demo"`). |

---

## 4. Supervised Clause Reranker POC (`experiments/` & `artifacts/`)

| File | Role & Responsibilities |
|---|---|
| `experiments/__init__.py` | Package marker for supervised reranker experiments. |
| `experiments/model.py` | Feature pipeline over `PT_SUBDIVISION_2552` clauses 7–40 (34 clauses): SHA-256 corpus check, `"ข้อ n"` header stripping (`clean_feature_text`), deterministic clause-level split (`train` 22 / `validation` 6 / `test` 6), `fit_vectorizers()` (char 2–5 TF-IDF with `sublinear_tf=True` fit on `train` only), 9 similarity/lexical features (`FEATURE_NAMES`), `V1`/`V2`/`V3` classifier definitions (`model_definitions`), and `ablation_explanation()` (local perturbation vs training medians). |
| `experiments/train.py` | End-to-end training & experiment tracking CLI (`python -m experiments.train`): constructs 68 queries (2 per clause) and 1,112 split-isolated pairs, trains `V1` (LogisticRegression, 1 feature), `V2` (LogisticRegression, 9 features), and `V3` (RandomForestClassifier 150 trees, `max_depth=5`, `min_samples_leaf=3`, 9 features), selects the winner by `(validation MRR, validation F1, -feature_count)`, runs permutation importance (20 repeats on test), and saves all artifacts. |
| `artifacts/queries.json` | 68 Thai queries mapped to `gold_clause` (clauses 7–40) and split (`train`/`validation`/`test`). |
| `artifacts/pairs.csv` | 1,112 labeled `(split, query_id, query, gold_clause, clause, label)` pairs (68 positive, 1,044 negative). |
| `artifacts/V1.joblib`, `V2.joblib`, `V3.joblib`, `selected.joblib` | Serialized model bundles containing trained estimator, `train`-fit TF-IDF vectorizers, feature indices, and training medians. |
| `artifacts/experiment_results.json` | Complete validation/test metrics (Precision, Recall, F1, MRR, Recall@1, Recall@3, confusion matrices, latency, bundle size), permutation importance, topic slice Recall@1, and local ablation examples. |
| `artifacts/experiment_tracking.html` | Standalone HTML comparison report across V1, V2, and V3. |
| `artifacts/tests.txt` | Recorded output of the 32-test `unittest` regression suite. |

---

## 5. Legal Corpus, Data, Tools, Docs, and Tests

| Directory / File | Role & Responsibilities |
|---|---|
| `legal_pdfs/` | Original gazetted PDFs, `manifest.json` (17 entries with SHA-256 hashes, source URLs, status), `legal_pdfs/README.md`, and `legal_pdfs/ocr/*.json` unverified OCR sidecars. |
| `data/` | Synthetic-only datasets (`legal_corpus.demo.json`, `parcels.demo.json`) isolated from real PDFs; generated via `make_demo_data.py`. |
| `tools/index_corpus.py` | Verifies SHA-256 hashes of all files in `legal_pdfs/manifest.json` and warms the page/clause extraction index. |
| `tools/ocr_pdf.py` | Helper CLI using `pymupdf` + `tesseract` (`tha+eng`) to regenerate unverified OCR sidecars for scanned PDFs. |
| `evaluate.py`, `make_demo_data.py` | Generates the 100 synthetic fixtures (`data/parcels.demo.json`) and evaluates synthetic latency/coverage (`docs/evaluation.demo.json`). |
| `tests/test_legal_integration.py` | 14 API, polygon validation, DPT job binding, synthetic regression, and LLM grounding rejection tests. |
| `tests/test_pdf_rag.py` | 14 PDF RAG routing, legend conflict, date guard, denominator separation, missing-plan fail-closed, and PDF serving tests. |
| `tests/test_reranker.py` | 4 supervised reranker API, HTTP validation (400/413/415/422/503), `/experiments/rerank` page, and split-isolation tests. |
| `tests/ui_smoke.py` | Playwright browser smoke test verifying the local React + Flask UI contract with third-party tiles blocked. |
| `docs/` | `ARCHITECTURE.md` (system Mermaid flow & design decisions), `COMPONENTS.md` (this reference), plus verification logs and screenshots. |
