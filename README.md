# Measure Land | Pathum Thani Legal PDF RAG & Clause Reranker

> **Research prototype, not a legal approval system.** คลังเอกสารยังไม่ครบทุกพื้นที่และฉบับแก้ไข ไม่สามารถรับรองว่ากฎหมายทุกฉบับยังมีผลบังคับใช้ ณ วันที่ประเมิน ผลแปลงจริงจึงเป็น **screening (`needs_info` / candidate)** เท่านั้น

ระบบต้นแบบตรวจสอบความเป็นไปได้เบื้องต้นของการจัดสรรที่อยู่อาศัยแนวราบ (บ้านเดี่ยว บ้านแฝด บ้านแถว) ในจังหวัดปทุมธานี พัฒนาต่อยอดจาก Measure Land โดยแยกการดึงข้อมูลผังเมืองจาก DPT (เฉพาะสีผังเมืองและหมายเลขบริเวณ) ออกจากระบบค้นคืนและวิเคราะห์ตัวบทกฎหมายจากไฟล์ PDF จริง พร้อมส่วนขยาย **Supervised Legal Clause Reranker POC** สำหรับจัดอันดับข้อกฎหมายในข้อกำหนดจัดสรรที่ดินจังหวัดปทุมธานี พ.ศ. 2552 (`PT_SUBDIVISION_2552`, ข้อ 7–40)

---

## 1. Prerequisites & Dependency Files

### System Requirements
- **Python**: 3.11 or 3.12 (tested on Python 3.12)
- **Node.js / npm**: Node.js 22+ and npm
- **Browser**: Google Chrome / Chromium (for live Selenium DPT lookup or Playwright UI smoke tests)
- **Optional LLM**: [Ollama](https://ollama.com/) running locally on `localhost:11434` (not required for baseline PDF RAG or the supervised reranker)

### Dependency Files
| File | Purpose |
|---|---|
| [`requirements.txt`](requirements.txt) | Python backend, PDF parsing, Selenium, and scikit-learn ML reranker dependencies (`Flask`, `flask-cors`, `requests`, `selenium`, `webdriver-manager`, `PyMuPDF`, `scikit-learn`, `joblib`, `numpy`). |
| [`requirements-dev.txt`](requirements-dev.txt) | Optional UI smoke test dependency (`playwright`). |
| [`package.json`](package.json) / [`package-lock.json`](package-lock.json) | React + Vite + Leaflet + Turf.js + Tailwind CSS frontend dependencies and scripts (`dev`, `build`, `preview`). |

---

## 2. Setup & Execution Instructions

### Windows (PowerShell)

1. **Create a Python virtual environment and install Python dependencies:**
   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. **Install frontend dependencies:**
   ```powershell
   npm.cmd ci
   ```

3. **Verify PDF corpus hashes and warm the retrieval index:**
   ```powershell
   python tools/index_corpus.py
   ```

4. **(Optional / Reproduce ML Reranker) Train V1/V2/V3 models and generate artifacts:**
   ```powershell
   python -m experiments.train
   ```
   > Pre-trained artifacts (`selected.joblib`, `experiment_results.json`, `experiment_tracking.html`, `queries.json`, `pairs.csv`) are already included under `artifacts/`.

5. **Start the Backend Server (Terminal 1):**
   ```powershell
   python selenium_dpt_server.py
   ```
   Flask runs at `http://127.0.0.1:5000/` (Reranker POC form at `http://127.0.0.1:5000/experiments/rerank`).

6. **Start the Frontend Dev Server (Terminal 2):**
   ```powershell
   npm.cmd run dev
   ```
   Open the Measure Land UI at `http://127.0.0.1:5173/`.

> **Shortcut:** After dependencies are installed, you can run `RUN_APP.bat` on Windows to launch both servers.

### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
npm ci
python tools/index_corpus.py
python -m experiments.train   # optional: regenerate model artifacts
python selenium_dpt_server.py
```
In a second terminal:
```bash
npm run dev
```

### Optional Local Qwen (via Ollama)
```powershell
ollama pull qwen2.5:7b
ollama serve
$env:OLLAMA_MODEL="qwen2.5:7b"   # PowerShell (or: export OLLAMA_MODEL=qwen2.5:7b on Linux/macOS)
python selenium_dpt_server.py
```
ระบบเรียก `http://localhost:11434/api/generate` แบบ JSON format เท่านั้น และตรวจ citation ID + exact normalized quote substring ก่อนแสดงผล หากโมเดลไม่พร้อม ระบบยังคงทำงานด้วย baseline PDF RAG ได้ตามปกติ (ไม่นำคำตอบโมเดลไปอนุมัติหรือคำนวณตัวเลขอัตโนมัติ)

---

## 3. Component Documentation

เอกสารรายละเอียดครบทุกไฟล์และฟังก์ชันดูได้ที่ [`docs/COMPONENTS.md`](docs/COMPONENTS.md) และแผนภาพสถาปัตยกรรมที่ [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)

| Component | Responsibility |
|---|---|
| `src/App.jsx`, `public/landMeasureCore.js` | Interactive Leaflet/Measure Land map, polygon drawing, area calculation, async DPT lookup (`POST /open-dpt`), 2-field identity display (`zone_color`, `zone_code`), and automatic Legal RAG trigger. |
| `src/LegalRagPanel.jsx`, `src/legalRag.css` | Multi-mode UI (`Actual`, `PDF Real Demo`, `Synthetic 100-Parcel Demo`), per-use status, denominator-separated percentages, PDF page citations, illustrative layout area calculator, and JSON export. |
| `selenium_dpt_server.py`, `RUN_APP.bat` | Flask + Selenium server (`127.0.0.1:5000`); strict DPT allowlist (`parse_dpt_appdata`) discarding DPT `data2` legal summaries; separate BMA fallback excluded from Pathum Thani PDF RAG. |
| `legal_rag/zoning.py` | Normalizes Thai digits/prefixes, enforces exact plan-name & original-edition routing (`province`, `lamlukka`, `nongsuea`, `tkl`, `city`), resolves missing colors via plan legends, and fails closed on conflicts or year mismatches. |
| `legal_rag/pdf_rag.py` | SHA-256 verified PDF ingestion (`PyMuPDF`), Thai Unicode normalization, separate unverified OCR sidecars, clause/page-bounded chunking (~750 chars, 120 overlap), character trigram TF-IDF/cosine ranking, source-bound rule indicators, and optional grounded Ollama/Qwen claim validation. |
| `legal_rag/integration.py` | Polygon topology validation (`validate_polygon`), point-in-polygon job binding (`point_context`), 6 curated real-PDF demo cases (`PDF_CASES`), illustrative area budget formula `S <= (A - N) / 1.05` (`layout_scenario`), and mode dispatcher (`assess`). |
| `legal_rag/rerank.py` | Loads `artifacts/selected.joblib` via `@lru_cache`, validates `/api/v1/legal/rerank` requests, scores clauses 7–40 of `PT_SUBDIVISION_2552`, computes local feature ablation deltas, and serves `/experiments/rerank`. |
| `legal_rag/routes.py` | Flask Blueprint exposing `/api/v1/legal/*` and `/experiments/rerank` endpoints with payload size, media-type, field allowlist, and PDF allowlist checks. |
| `legal_rag/engine.py`, `data/` | Isolated synthetic retrieval + rule engine used strictly for the 100 synthetic demo cases (`mode="demo"`). |
| `experiments/model.py`, `experiments/train.py` | Supervised clause reranker pipeline: leak-free clause split (train 22 / val 6 / test 6), 9 char n-gram TF-IDF & lexical overlap features, V1/V2 Logistic Regression & V3 Random Forest training, validation selection, permutation importance, and HTML/JSON experiment tracking. |
| `artifacts/` | Stored dataset (`queries.json`, `pairs.csv`), trained bundles (`V1.joblib`, `V2.joblib`, `V3.joblib`, `selected.joblib`), metrics (`experiment_results.json`), HTML tracker (`experiment_tracking.html`), and regression test log (`tests.txt`). |
| `legal_pdfs/` | Original gazetted PDFs, `manifest.json` (17 records with source URLs, SHA-256 hashes, index status), and `ocr/*.json` unverified OCR sidecars. |
| `tools/` | `index_corpus.py` (hash verification + index warmup) and `ocr_pdf.py` (Tesseract OCR sidecar generator). |
| `tests/` | 32 automated `unittest` tests (`test_legal_integration.py`, `test_pdf_rag.py`, `test_reranker.py`) plus Playwright `ui_smoke.py`. |

---

## 4. User Workflow & Supervised Reranker POC

### A. Main Legal Screening Workflow
1. วาด polygon ใน Measure Land → กด **ตรวจสอบการใช้งาน (DPT)**.
2. Flask/Selenium ส่งพิกัดจุดกลางไป DPT และดึงเฉพาะ 2 ค่าที่แสดง: `zone_color`, `zone_code` พร้อมเก็บ `routing.plan_name`, ปีฉบับ, ที่มาของสี และวันประกาศไว้ภายในระบบ (ไม่ใช้ข้อความอนุญาต/ห้ามจาก DPT).
3. หาก DPT ไม่แสดงชื่อสีโดยตรง ระบบอ่านบัญชีสีของ PDF ต้นฉบับตามชื่อผังและเลขบริเวณ โดยติดป้าย candidate ชัดเจน; หากสีขัดกันหรือปีฉบับไม่ตรง ระบบจะคืน `unknown` (fail closed).
4. Legal RAG คัดเฉพาะเอกสารที่ตรงผังและตัวบททั่วไป, แบ่ง chunk ตามหน้า/ข้อ, จัดอันดับด้วย character trigram TF-IDF/cosine และสกัดข้อสังเกตพร้อมเลขหน้า PDF และ SHA-256.
5. หน้าผลแยกฐานเปอร์เซ็นต์อย่างชัดเจน (`entire_zone`, `whole_subdivision_project`, `permit_parcel`, `saleable_area`) และแสดงเครื่องคำนวณพื้นที่ขายเชิงคณิตศาสตร์ `(A - N) / 1.05` ตามข้อ 34 ฉบับ 2552 เป็น **illustrative scenario** แยกต่างหาก.

### B. Demonstration Modes (Without Live DPT)
- **สาธิต PDF จริง**: เลือกกรณีศึกษา เช่น `nongsuea-green` (หนองเสือ สีเขียว 5.1), `lamlukka-green` (ลำลูกกา 6.30), `tkl-new-red` (ท่าโขลง 3.15 แก้ไข 2568 — ขาด PDF หลัก 2552 จึงคืน `unknown`).
- **สาธิต · 100 แปลงสมมติ**: ใช้ข้อมูลสังเคราะห์แยกจากคลัง PDF จริงเพื่อทดสอบการทำงานและ regression.

### C. Supervised Clause Reranker POC (`/experiments/rerank`)
- ฝึกโมเดลเปรียบเทียบ 3 รุ่น (`V1` Logistic Regression 1 feature, `V2` Logistic Regression 9 features, `V3` Random Forest 150 trees 9 features) บนชุดข้อมูล 68 คำถาม / 1,112 คู่ จากข้อ 7–40 ของ `PT_SUBDIVISION_2552` โดยแยก split ตามข้อกฎหมายไม่ให้ข้ามกลุ่ม (`train` 22 / `validation` 6 / `test` 6).
- คัดเลือก `V3` จาก Validation MRR และแสดงค่า local feature ablation (`score_delta`) บน `POST /api/v1/legal/rerank` โดยกำหนด `legal_eligibility: null` เสมอ (คะแนนใช้จัดอันดับความเกี่ยวข้องของหลักฐานเท่านั้น).

---

## 5. REST API Reference

| Method & Path | Purpose | Limits / Status Codes |
|---|---|---|
| `GET /health` | Basic DPT/BMA server health check | `200` |
| `POST /open-dpt` | Start async DPT/BMA job (`lat`, `lng`, optional `geometry`) | `200`, `400` |
| `GET /job-status/<job_id>` | Poll async DPT job progress and identity result | `200`, `404` |
| `GET /api/v1/legal/health` | Legal RAG status, synthetic count, corpus summary | `200` |
| `GET /api/v1/legal/corpus` | Full `legal_pdfs/manifest.json` inventory | `200` |
| `GET /api/v1/legal/cases` | Summary of 100 synthetic demo fixtures | `200` |
| `GET /api/v1/legal/pdf-cases` | List of 6 curated real-PDF demonstration cases | `200` |
| `GET /api/v1/legal/pdf/<doc_id>` | Serve allowlisted PDF file by manifest `id` | `200`, `404` (`PDF_NOT_AVAILABLE`) |
| `POST /api/v1/legal/assess` | Run screening (`mode`: `actual`, `pdf_demo`, or `demo`) | Max 64 KB; `200`, `400`, `413`, `415`, `422` |
| `POST /api/v1/legal/rerank` | Supervised clause reranker POC (`query` 3–300 chars, `top_k` 1–5) | Max 16 KB; `200`, `400`, `413`, `415`, `422`, `503` |
| `GET /experiments/rerank` | Interactive HTML form for testing `/api/v1/legal/rerank` | `200` |

**Example `POST /api/v1/legal/assess` (`actual`):**
```json
{
  "mode": "actual",
  "geometry": {
    "type": "Polygon",
    "coordinates": [[[100.5, 14.0], [100.502, 14.0], [100.502, 14.002], [100.5, 14.002], [100.5, 14.0]]]
  },
  "dpt_job_id": null,
  "analysis_date": "2026-12-18",
  "layout_nonpark_m2": 4000
}
```

**Example `POST /api/v1/legal/rerank`:**
```json
{
  "query": "ระบบท่อและรางระบายน้ำในโครงการ",
  "top_k": 3
}
```

---

## 6. Testing & Verification

Run the complete Python unit & API regression suite (32 tests across `test_legal_integration.py`, `test_pdf_rag.py`, and `test_reranker.py`):
```powershell
python -m unittest discover -s tests -p "test*.py" -v
```

Verify corpus hashes & warm index:
```powershell
python tools/index_corpus.py
```

Re-run ML reranker training & tracking export:
```powershell
python -m experiments.train
```

Build frontend production bundle:
```powershell
npm.cmd run build
```

Optional Playwright UI smoke test (start Flask + Vite first):
```powershell
pip install -r requirements-dev.txt
python -m playwright install chromium
python tests/ui_smoke.py
```
(Blocks third-party map tiles so it verifies the local UI–API contract offline.)

---

## 7. Coverage Gaps & Deployment Gates

- `legal_pdfs/manifest.json` inventories 17 records (15 downloaded PDFs, 2 missing main plans: `PT_TKL_2552` and `PT_CITY_2546`). Missing main plans fail closed (`unknown`) and are never substituted with the provincial plan.
- Gazette PDFs downloaded from ASA/local portals are original editions (`verified_current: false`) and are not certified consolidated current law.
- OCR sidecars (`ocr_unverified`) are flagged separately and never used for automated numeric rule extraction.
- DPT lookup queries a single centroid point, not an authoritative cadastral GIS polygon overlay. Official GIS shapefiles, cadastral boundaries, current gazette verification, and qualified legal/engineering review are required before any real-world development decision.
- Do not expose the local development server publicly without adding authentication, TLS, rate limiting, and audit logging.
