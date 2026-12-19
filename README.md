# Measure Land | Pathum Thani Legal PDF RAG V2

ระบบต้นแบบตรวจสอบความเป็นไปได้ของการจัดสรรที่อยู่อาศัยแนวราบ (บ้านเดี่ยว บ้านแฝด บ้านแถว) จากโค้ด Measure Land เดิม โดยแยกหน้า DPT ออกจากการค้นและประมวลผล PDF กฎหมายจริง

**Research prototype, not a legal approval system.** คลังเอกสารยังไม่ครบทุกพื้นที่และฉบับแก้ไข ไม่สามารถรับรองว่ากฎหมายทุกฉบับยังมีผลบังคับใช้ ณ วันที่ประเมิน ผลแปลงจริงจึงเป็น screening เท่านั้น

## Run online in GitHub Codespaces (no local installation)

1. On the GitHub repository, choose **Code → Codespaces → Create codespace on main**. Select an available machine according to your account budget. Codespaces uses metered cloud compute/storage; check your quota and stop the codespace when finished.
2. The dev container installs Python 3.12, Node 22, dependencies and PDF index, then runs Flask and Vite. If the browser does not open automatically, use **Ports → 5173 → Open in Browser**. Keep the forwarded port **Private**; there is no need to forward Flask port 5000.
3. If needed, in the Codespaces terminal run `bash codespaces.sh setup` followed by `bash codespaces.sh start`. Logs: `output/codespaces/flask.log` and `output/codespaces/vite.log`. The experimental reranker is available at `/experiments/rerank` on the same forwarded web URL.
4. Try **Legal RAG → สาธิต PDF จริง → หนองเสือสีเขียว → ประเมินข้อกฎหมาย → Export Summary PDF**. DPT live access depends on external network and headless Chromium. The Codespaces setup uses the signed Debian package sources for Chromium/ChromeDriver (avoids unrelated stale Yarn repository keys). If DPT reports a ChromeDriver error, rerun setup and restart the Codespace; the demo uses real bundled PDFs and hypothetical site inputs, not a verified legal determination.

GitHub Pages alone cannot execute the Python backend. Codespaces is a private development preview, not public production hosting. Do not make this research prototype public. [GitHub Codespaces billing](https://docs.github.com/en/billing/concepts/product-billing/github-codespaces).

## 1. Setup / Run

ต้องมี Python 3.11 หรือ 3.12, Node.js 22+ / npm, Chromium/Google Chrome สำหรับ Selenium และอินเทอร์เน็ตสำหรับ DPT/แผนที่ภายนอก. RAG PDF baseline ทำงานในเครื่องโดยไม่ใช้ API key, ไม่ต้องมี LLM.

Windows PowerShell:
```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
npm ci
python tools/index_corpus.py
python selenium_dpt_server.py
```
เปิดอีก terminal:
```powershell
npm run dev
```
หรือหลังติดตั้ง dependencies ใช้ `RUN_APP.bat`. เปิด http://127.0.0.1:5173/; Flask http://127.0.0.1:5000/

Linux/macOS: `python3 -m venv .venv && source .venv/bin/activate`, `pip install -r requirements.txt`, `npm ci`; รันคำสั่งสอง terminal เช่นเดียวกัน.

### Optional local Qwen

ติดตั้ง Ollama และดาวน์โหลดโมเดลบนเครื่อง เช่น `ollama pull qwen2.5:7b` แล้วเปิด `ollama serve` (ถ้าไม่ได้เปิดอยู่). ใน terminal ของ Flask กำหนด `$env:OLLAMA_MODEL="qwen2.5:7b"` (PowerShell) หรือ `export OLLAMA_MODEL=qwen2.5:7b` (Linux/macOS). ระบบเรียก localhost:11434/api/generate ด้วย JSON format เท่านั้น. หากโมเดลไม่สำเร็จ ระบบยังให้ผล baseline. Qwen ไม่ได้ทดสอบ live ในชุดส่งมอบ; ไม่ใช้คำตอบโมเดลเป็นการอนุมัติหรือคำนวณตัวเลขอัตโนมัติ.

## 2. User workflow

1. วาด polygon ใน Measure Land → กดตรวจสอบการใช้งาน (DPT).
2. Flask/Selenium ใช้พิกัดจุดกลาง; ดึงเฉพาะ 2 ค่าที่แสดง: `zone_color`, `zone_code`. ไม่ใช้ข้อความ permitted/prohibited จาก DPT. Backend เก็บ `routing.plan_name`, ปีฉบับ, ที่มาของสี, วันประกาศที่หน้าเว็บรายงาน เพื่อป้องกันเลข/สีซ้ำต่างผัง.
3. หาก DPT ไม่แสดงชื่อสีโดยตรง ระบบอาจอ่านบัญชีสีของ PDF ต้นฉบับตามชื่อผังและเลขบริเวณ; ทำเครื่องหมาย candidate ชัดเจน. สีขัดกันหรือฉบับไม่ตรงจะไม่สรุป.
4. เมื่อได้ข้อมูลสี+เลข เปิด Legal RAG อัตโนมัติ → ส่ง job ID และ polygon ที่ตรงกับ job ไป Flask.
5. RAG เลือกเอกสาร **เฉพาะผังที่ตรง** และตัวบททั่วไป; เลือกข้อจากตาราง legend กฎหมาย → แยก chunk ขนาดประมาณ 750 Unicode chars, overlap 120, page-based metadata → ค้นด้วย character trigram TF-IDF/cosine เหมาะกับภาษาไทยที่ไม่เว้นวรรค → คืนหน้าหลักฐาน/ข้อ/ลิงก์ PDF/hash. ไม่มี vector embedding หรือ ANN ใน baseline นี้.
6. Rule extraction ให้ข้อสังเกตจากตัวบทเดิมสำหรับ 3 ประเภทที่อยู่อาศัย; Qwen optional สร้างข้อสังเกตด้วยข้อความอ้างอิง ตรวจ citation ID และ quote substring; ห้ามนำคำตอบโมเดลไปเปลี่ยนผลการอนุมัติ. OCR ที่ยังไม่ตรวจทานไม่ส่งให้ Qwen.
7. หน้าผลแสดงเงื่อนไขและเปอร์เซ็นต์แยกฐาน (ทั้งบริเวณผัง, แปลงที่ยื่นขออนุญาต, โครงการ, พื้นที่จัดจำหน่าย), ไม่อนุมาน % พื้นที่ขายจากโควตาผัง.
8. บันทึก JSON ผลประเมิน และเปิด PDF หลักฐานตามหน้า. PDF export ของ DPT สรุปสี/เลขอย่างเดียว.
9. ทางเลือก: ใส่พื้นที่ถนน/ระบบระบายน้ำ/ข้อจำกัดที่ไม่ทับซ้อนเพื่อประมาณพื้นที่ขายเชิงคณิตศาสตร์จากเกณฑ์สวน 5% ของพื้นที่จัดจำหน่ายในข้อ 34 ฉบับ 2552; สูตร (A − N)/1.05 ไม่ใช่ข้อสรุปพื้นที่ขายตามกฎหมาย/ผลออกแบบจริง.

### Demonstration without DPT live

- เปิดปุ่ม Legal RAG → **สาธิต PDF จริง** → เลือกกรณีหนองเสือสีเขียว → ประเมินข้อกฎหมาย.
- จำลองโครงการ 10 ไร่ (16,000 ตร.ม.): ตัวบท 2550 ข้อ 11(11) บ้านแถวในโครงการจัดสรรมีเพดาน 5% ของพื้นที่โครงการ = 800 ตร.ม. ภายใต้สมมุติฐาน; บ้านเดี่ยวมีเกณฑ์ที่ว่าง 70% ของแปลงที่ยื่นขออนุญาต ไม่ใช่พื้นที่ขาย. ผลจากเอกสารฉบับเดิม ต้องตรวจการใช้บังคับจริง.
- ตัวอย่างผังเมืองจังหวัดสีม่วงและลำลูกกาบริเวณ 6.30 → พบข้อความห้ามในฉบับเดิม.
- ตัวอย่าง 3.15 สีแดง เทศบัญญัติ 2568 → พบหลักฐานแก้ไข แต่ขาดฉบับหลัก จึงไม่อนุมัติ.
- **สาธิต · 100 แปลงสมมติ** ใช้ข้อมูลและตัวบทสังเคราะห์เดิม แยกจากคลัง PDF จริง; ใช้ทดสอบการทำงานเท่านั้น.

## 3. Component documentation

| Component | Responsibility |
|---|---|
| `src/App.jsx`, `public/landMeasureCore.js` | map drawing, polygon, DPT async request, 2-field display, automatic legal panel |
| `src/LegalRagPanel.jsx` | actual/PDF demo/synthetic tabs, evidence details, percentages, site layout illustration, JSON |
| `selenium_dpt_server.py` | existing Flask/Selenium, extract identity only; BMA fallback remains separate |
| `legal_rag/zoning.py` | normalize Thai digits/code, exact plan routing and legend validation |
| `legal_rag/pdf_rag.py` | hash-checked PDF ingestion, OCR sidecars, clause/page chunking, TF-IDF, source-bound indicators, optional Qwen |
| `legal_rag/integration.py` | polygon/job binding, 3 types, unknown states, demo and area formula |
| `legal_rag/routes.py` | API, manifest, allowlisted PDF access |
| `legal_rag/engine.py`, `data/` | legacy synthetic datasets/rule model isolated from real PDFs |
| `legal_pdfs/` | original PDF copies, OCR sidecars, manifest provenance/coverage |
| `tools/` | corpus verification/index warming and OCR regeneration |
| `tests/` | API/unit regression, repeated synthetic fixtures, UI smoke (Playwright) |

## 4. API

GET `/api/v1/legal/health`, `/corpus`, `/cases`, `/pdf-cases`, `/pdf/<doc_id>` (full URL prefix /api/v1/legal). Do not expose local development server publicly.

- POST `/open-dpt`: receives lat,lng,geometry → asynchronous job ID; /job-status/<id> returns zone_color, zone_code plus routing metadata.
- POST `/api/v1/legal/assess` real:
```json
{"mode":"actual","geometry":{"type":"Polygon","coordinates":[[[100.5,14],[100.502,14],[100.502,14.002],[100.5,14.002],[100.5,14]]]},"dpt_job_id":"server job ID","analysis_date":"2026-12-18","layout_nonpark_m2":4000}
```
- PDF demonstration: `{"mode":"pdf_demo","case_id":"nongsuea-green","analysis_date":"2026-12-18"}`
- Synthetic: `{"mode":"demo","case_id":"DEMO-PT-002"}`

Response: `status=needs_info` for real/PDF demo; `screening_status` (candidate only), `reason`, `percentages`, `conditions`, `evidence`, `model`, `parcel_legal_developable_pct=null`, `saleable_pct=null`. Evidence uses document_id, page, clause where identified, exact normalized excerpt or unverified OCR, source URL, SHA256; PDF page is file page, not printed Gazette numbering. Theoretical scenario is stored separately.

## 5. Testing
```bash
python -m unittest discover -s tests -p "test*.py" -v
python tools/index_corpus.py
npm run build
pip install -r requirements-dev.txt
python -m playwright install chromium
# start Flask + Vite, then
python tests/ui_smoke.py
```
Use CHROMIUM_PATH if installed browser in another location. The smoke test blocks third-party map requests, so it verifies UI–Model interface locally, not network live DPT. See docs/test_results_v2.txt and docs/ui_smoke_results_v2.txt.

## 6. Coverage / deployment gates

- `legal_pdfs/manifest.json` inventories actual PDFs, source links, hashes and missing items. Original Gazette copies from ASA are not certified consolidated law; verify against the official Gazette and provincial DPT.
- The 2552 main TKL plan and 2546 Pathum city plan are unavailable as PDFs in this collection; do not substitute the province plan. The 2565 and 2568 TKL amendments are included.
- OCR may mistake Thai digits/letters; do not apply OCR text as binding numeric rules. Verify against rendered original. Other local plan revisions, building regulations, local ordinances and EIA triggers require official case-by-case checks.
- DPT point is not authoritative polygon overlay. Add official GIS shapefiles/GeoJSON and parcel overlay, cadastral geometry, zoning version and usage quota, verified project facts, local approvals and legal review before any real "permitted"/% clearance.
- Layout illustration does not size individual lots, roads or drainage, nor guarantee sales area.
- Model authenticity/citations guard rejects ungrounded quote IDs but does not guarantee semantic correctness. No real-world validation with a legal expert or 100 real parcels yet.
- This archive is GitHub-ready; upload with a private/public repo of your choice. No remote repo was created. Do not commit secrets. 

## 7. Report experiment extension (supervised Reranker)
In this report edition, the existing V2 PDF screening remains unchanged. A separate supervised model POC is implemented and served on the same Flask server. It ranks 34 clauses (7–40) of PT_SUBDIVISION_2552, with 68 authored synthetic queries and one primary clause label per query. This is not a legal-permission classifier and the test is not independent expert legal validation.

- Run from project root: `python -m experiments.train`.
- Reproducible artifacts: `artifacts/experiment_results.json`, `queries.json`, `pairs.csv`, `experiment_tracking.html` (local experiment tracker, an alternative to MLflow), trained joblib files. Only load trusted local artifacts; joblib can execute code.
- Launch existing Flask server and browse `http://127.0.0.1:5000/experiments/rerank` for the experiment UI.
- POST `/api/v1/legal/rerank` with `{"query":"ระบบท่อและรางระบายน้ำในโครงการ","top_k":3}`. Returns candidate clauses, PDF pages, scores and feature ablation explanations; legal_eligibility is always null.
- The training split is by primary/candidate clause, vectorizers fit only train text, model selected on validation MRR/F1; test pool consists of 6 held-out clauses, not the full corpus. Inference UI searches 34 clauses.
- Test: `python -m unittest discover -s tests -p "test*.py" -v`.

The 32-test regression was executed in the report environment; see `artifacts/tests.txt` and `artifacts/api_experiment_results.json`. V2 browser smoke had already passed. For the newly added experimental page, browser E2E could not be executed in the latest environment because the Chromium binary was unavailable. To run on your machine install Playwright and chromium, then execute `PYTHONPATH=. python tests/ui_experiment.py` (PowerShell: `$env:PYTHONPATH="."; python tests/ui_experiment.py`). 

## DPT Hotfix — 18 December 2026

Reported regression: point **13.986107, 100.607325**, UI showed zone number **3.9** without a color. Live DPT could not be verified from the development environment. The regression fixture assumes the reported plan name is TKL; no coordinate-to-zone result is fabricated.

- `legal_rag/dpt_identity.py`: case-insensitive and nested JSON identity-only parser; prevents mixing different areas; legal `data2` never traversed.
- `legal_rag/zoning.py`: TKL legend from the gazette map in `legal_pdfs/PT_TKL_AMEND_2565.pdf`, PDF page 3. Original edition zone ranges were cross-checked against the published text copy at https://www.scribd.com/document/767950691/ ; official original record https://odl.parliament.go.th/handle/20.500.13072/135137 . These are provisional color candidates, NOT current-law clearance. With explicitly matching TKL plan, 3.9 resolves to red; number 3.9 alone is insufficient. The legal original PDF 2552 is still missing.
- The visible source name and linked legend distinguish the PDF-derived candidate from explicitly returned DPT color. A conflict or missing color blocks automatic Legal RAG.
- When DPT is incomplete, open the Legal RAG panel and choose **กรอกผังเอง**; enter full plan name, code and color observed on the source. Manual assessment remains unverified and is not a DPT job.
- Replace files in the existing project, then stop both old terminals and restart `RUN_APP.bat` (Windows) or `python selenium_dpt_server.py` and `npm run dev` in separate terminals. Hard refresh the webpage and draw/test again.
- Regression tests: `python -m unittest discover -s tests -p "test_*.py" -v`. Live Selenium/DPT not covered by these tests.

## 9. Development Summary dashboard

After drawing a polygon and obtaining the DPT zone (or selecting manual review), open **Legal RAG**. Fill the actual road name, measured right-of-way width and source, frontage, station and distance method if known. Select the proposed housing type and optionally enter planned lot area/dimensions and separate non-park land deductions. Click **ประเมินข้อกฎหมาย**. The resulting dashboard contains:

- Turf-compatible polygon area, rai-ngan-square wah, vertex-mean center, approximate east-west/north-south extents, edge lengths, and a parcel outline. Click **เพิ่มภาพแผนที่จริง** to capture the current map; this is neither a cadastral survey nor a legal map certification.
- DPT identity and plan routing, road and rail facts labeled user-entered/unverified, three housing alternatives, source-linked legal conditions and legal percentages with their denominator.
- FAR, OSR, bonus FAR, GFA, legal developable percentage and legal maximum units remain null when no applicable current legal evidence has been verified. Do not substitute other-use quota or minimum open-space percentage for a parcel's coverage or FAR.
- Illustrative saleable land derived from the original 2552 park ratio and disjoint user-entered deductions: `S=(A-N)/1.05`, then `floor(S / (4 * planned_plot_area_wa))` for arithmetic housing capacity. This is not a permit or a layout design; prohibition candidates suppress the scenario.
- Original-edition screening of road right-of-way and housing lot size, with PDF references. For road screening the higher of the area/count bands is conservatively displayed, not a legal unit limit. The actual route, easements, building controls, EIA, official overlays, current law and exceptions require verification.
- **Export Summary PDF** exports the dashboard sections and source references. The existing DPT-only PDF export is unchanged. All analysis is local and no external model is required.

API contract: `POST /api/v1/legal/assess` accepts optional `summary_facts` for `actual`, `manual_review`, and `pdf_demo`. Keys: `housing_type` (detached/semi_detached/townhouse), `road_name`, `road_source`, `frontage_m`, `station_name`, `rail_distance_m`, `rail_distance_method` (straight_line/travel_route/document), `plot_area_wa`, `plot_width_m`, `plot_depth_m`. Existing top-level `road_width_m` is the right-of-way width (not carriageway). Missing numeric values are null, not zero. The server returns `development_summary`; the synthetic 100-parcel teaching API is unchanged. Editing a field or changing the drawn parcel invalidates a prior report.

Sample: **สาธิต PDF จริง** → nongsuea-green (hypothetical 10 rai) → non-park deductions 4,000 m², planned lot 60 sq wa (12 × 20 m), entered road width 8 m. Arithmetic result: 11,428.57 m² (71.43%) and 47 lots; these values are demonstrations, not legal entitlement. Do not use example values for other parcels.

Tests: `python -m unittest discover -s tests -p "test_*.py" -v`, `npm run build`. Optional browser test with Flask and Vite running: `python tests/ui_development_summary.py` (requires Playwright Chromium; set `CHROMIUM_PATH` if using system Chromium). Test artifacts are written to `output/summary_ui`. See `docs/DEVELOPMENT_SUMMARY.md`.

## GIS zoning and cadastral parcel boundaries (2026-12-19)

**Different layers:** the uploaded land-office parcel boundaries are cadastral geometry, not land-use zoning. The main "ตรวจสอบการใช้งาน" button now runs a DPT coordinate search directly, without requiring a zoning GIS database. If the result contains both color and zone code, the Legal RAG report opens automatically. No real zoning dataset is shipped.

- Open **แสดงขอบเขตที่ดิน** at zoom ≥ 17. Only the current viewport is queried from a read-only indexed geometry-only GeoPackage, up to 1,000 features. Click a cyan parcel and select it to measure the polygon. Single exterior rings of at most 200 vertices can pass to the existing land-measure geometry contract; holes, multipart and unsupported shapes must be inspected separately. Parcel outlines are approximate and not evidence of ownership.
- The optional GIS APIs and synthetic regression fixtures remain available for development/testing; they are not part of the default DPT lookup path.
- Optional GIS API import: temporary, unverified zoning file (up to 10 MiB) for the currently selected polygon; fields `plan_name`, `zone_code`, `zone_color` as strings on every feature, WGS84 lon/lat, Polygon/MultiPolygon, no legacy CRS object. Import results expire after 15 minutes and cannot be used for a different polygon.
- Install official/reviewed zoning geometry only when independently obtained and checked. Use `python tools/install_zoning_gis.py <file.geojson> --dataset-id <id> --source-url <official URL> --data-date YYYY-MM-DD --reviewed-by <reviewer> --source-note <edition and coverage> --confirm-reviewed`. The local directory `data/gis/` and parcel data directory `data/parcel_layers/` are gitignored. Actual GIS fails closed if the source or checksum is missing/invalid. The demo cannot be promoted as actual data.
- Spatial intersections use Shapely/STRtree and pyproj (EPSG:32647 for approximate metric area). Duplicate same-zone geometry is unioned; overlap between different zoning identities and uncovered space are excluded from zone shares. Never interpret GIS shares as legal development or saleable percentages. Multiple zones have separate PDF evidence and no aggregate legal eligibility/units/saleable estimate.
- Optional private cadastral preparation from the supplied regional office RAR archives: use system GDAL `ogr2ogr` and libarchive, `pip install -r requirements-parcels.txt`, then `python tools/prepare_parcel_layers.py <RAR directory> <output directory>`. The converter reads only SHP/SHX/PRJ, transforms Indian 1975 UTM 47N/48N (EPSG:24047/24048) to EPSG:4326 using explicit EPSG:1304 (Indian 1975 to WGS 84 (2)), excludes out-of-region records/corrupt bounds, makes per-office indexed geometry-only packages, and writes the source manifest with counts/checksums. It does not read or export DBF. Duplicate source archive omitted. Install privately with `python tools/install_parcel_layers.py <output directory>` (verify SHA256 and schema). Keep the data on authorized private servers; do not push archives, owner attributes, or geometry to the public repository.
- API: `GET /api/v1/parcels/status`, `GET /api/v1/parcels/viewport?west=...&south=...&east=...&north=...`; `GET /api/v1/legal/gis/status`, `POST /api/v1/legal/gis/lookup` (actual/import/demo); `POST /api/v1/legal/assess` (gis/gis_import/gis_demo). Legacy APIs are unchanged.
- Testing: `python -m unittest discover -s tests -p 'test_*.py'`, `node --test tests/ui_dpt_wait.test.cjs`, `npm run build`.

### Coordinate alignment correction

- Numeric searches accept decimal WGS84 `latitude, longitude` (also space/semicolon-separated). The marker uses the exact input, not Nominatim's nearby place centroid. The selected parcel centroid remains a separate field.
- The Department of Lands GIS manual, printed pp. 141 and 159, specifies operation EPSG:1304 for Google Satellite/KML. This release pins the operation (+210, +814, +289 m geocentric translations), rather than letting PROJ choose EPSG:1812 automatically. See [DOL GIS manual](https://www.dol.go.th/media/813280638332440576/migration/2025/10/WXsLGo0gaKMTYmwhu6ib8A7q.pdf) and [EPSG operation 1304](https://epsg.io/4240-1304). It is an approximate datum conversion, not a survey-verified fit on every individual parcel. Source accuracy, survey epoch, and imagery alignment remain limitations. No arbitrary screen-space shifts are applied.
- Rebuild from the original SHP/SHX/PRJ; the new private manifest records `datum_operation: EPSG:1304` per layer. Install all corrected layers into a fresh private staging directory, verify all expected layer counts/checksums, then switch the dataset as a unit. Keep the old dataset as a backup (outside the tracked repository). Never mix old and new datum conversions.
- Run `node --test tests/ui_coordinate_search.test.cjs tests/ui_dpt_wait.test.cjs` and `python -m unittest tests/test_parcel_crs.py` (or unittest discovery).

### Additional cadastral coverage (Thanyaburi and Ban Phaeo)

- The preparation list includes all 15 provincial/branch offices in the four target provinces, including the two previously missing offices. Obtain the original RAR files from the Department of Lands' open data portal: [Pathum Thani (Thanyaburi)](https://data.go.th/dataset/landparcel-pathumthani) and [Samut Sakhon (Ban Phaeo)](https://data.go.th/dataset/landparcel-samutsakhon). Save with the office filenames specified in `tools/prepare_parcel_layers.py`. Catalog metadata for these resources is from 2021; this is not a current cadastral register. Credit the Department of Lands (Creative Commons Attribution as listed in the catalog).
- A complete set of office files does not establish that every current legal parcel is present. Retain the per-office source and excluded geometry counts and do not automatically reinterpret ambiguous UTM zones. Never publish the source archives or private parcel data in Git; run the document and geometry checks privately before installing.

### Direct DPT and WebGL2 (Codespaces)

The Esri DPT map requires WebGL2. Codespaces uses Firefox ESR with software-rendered Mesa on an Xvfb display; run `bash codespaces.sh setup` then `bash codespaces.sh start`. Chromium remains available on a compatible desktop. DPT still depends on the external service and network. Never treat a timeout, rendering error, or empty response as a zoning identity. The DPT point result does not establish whole-parcel coverage.

### Direct DPT symbol extraction (restored November 2026 approach)

The uploaded original Land Measure app displayed the official use-code image at `/files/images/usecode/` together with the area number (`NAME`, `บริเวณ`). The default DPT workflow now reads the actual visible same-result symbol and exact area number, preserving the original PNG in the result and Legal RAG report. Clear solid icons are conservatively named; patterned/ambiguous icons require an explicit DPT color. Live lookups do not fabricate color from code or substitute GIS/database or historical PDF legends. Chrome can additionally observe the coordinate search appdata response using the original APP_DATA_PROCEDURE request filter. Firefox uses the same visible result. No denied request is replayed. An external DPT connection remains necessary.


## Interactive Site Planner (concept design)

After drawing a valid single-ring polygon and running Legal RAG, open **ทดลองจัดผังบ้านจัดสรร 2D / 3D** below the development summary. The planner is lazy-loaded and uses no WebGL or additional 3D packages. The 2D grid uses local metric coordinates; lots and connected internal road rectangles are checked against the drawn boundary and the user-selected margin. It does not determine legal permission or public road access. If the RAG flags a prohibition candidate, starting the planner is disabled. The plan remains preliminary when zoning data are missing or point-only.

- Adjust lot width/depth, assumed internal road width, border buffer, rotation, offsets and illustrative park target. Drag the empty plan area to shift the grid. Click a plot to cycle sale → park → reserve → sale. Automatic orientation tries a small set of alignments (not a global optimizer).
- The displayed count, saleable area, roads, parks and remaining space are calculated from placed rectangles, not a presumed percentage or statutory maximum. Park target is a design assumption (% of total area); it does not substitute for the statutory park-area formula or road/turning/access requirements. The map polygons are not a cadastral survey.
- Save up to three comparison scenarios per RAG result or export WGS84 GeoJSON. The optional 3D massing view is an illustrative orthographic projection with fixed visual height; no detailed buildings or structural design. It has an independent camera rotation. The planner is reset on a new RAG result or when its input changes.
- Performance bound: up to 600 plots / bounded candidate checks; larger or irregular sites may need manual subdivision or a different planning algorithm. Holes and self-intersecting polygons are rejected. There is no road access, emergency turning, drainage, infrastructure or legal subdivision certification.

Testing: `node --test tests/site_planner.test.mjs`. Optional full local browser integration (uses a synthetic drawn polygon and real local RAG, no live DPT): start Flask and Vite, install Playwright and Chromium, then `CHROMIUM_PATH=/path/to/chromium python tests/ui_site_planner.py`.

### ทางเลือกตรวจ DPT ผ่าน Chrome ของผู้ใช้ (ไม่ต้องใช้ GIS ผังสี)
หาก Codespaces เชื่อมต่อ DPT ไม่ได้ สามารถติดตั้ง [Chrome DPT Connector](browser_connector/README.md) ครั้งเดียวบนเครื่องผู้ใช้ โปรแกรมจะตรวจจับ extension อัตโนมัติและเปิด DPT เพื่อส่งพิกัด อ่านสีและหมายเลขผังจริงที่แสดงในหน้า แล้วส่งผลกลับ Legal RAG โดยไม่ใช้ค่าที่คาดเดา ผลดังกล่าวเป็นข้อมูลจาก Chrome ผู้ใช้ที่ยังไม่ได้รับการยืนยันจากเซิร์ฟเวอร์ และเป็นเพียงพิกัดจุดเดียว วิธีนี้ต้องให้ DPT เปิดได้บนเครือข่ายเครื่องผู้ใช้เอง
