# Development Summary: design and implementation

## Input → Model → UI
`public/landMeasureCore.js` supplies a closed GeoJSON polygon and the current DPT job identity. `src/LegalRagPanel.jsx` adds site facts and optional layout assumptions, sends the request, and invalidates stale responses on input/parcel changes. `legal_rag/integration.py` validates the geometry and DPT job, runs the existing plan-scoped PDF RAG, then invokes `legal_rag/development_summary.py`. The latter returns deterministic metrics, distinguished by provenance. `src/DevelopmentSummary.jsx` renders that single server response, evidence links and PDF export. No extra external API or secret is needed.

## Data provenance
| Field | Source / meaning |
|---|---|
| Site area / shape / centroid | Spherical Polygon measurements, compatible with Turf 6 area. Not title area; extent is cardinal bounding box, not automatically frontage/depth. |
| Road width/name/frontage/rail | User-entered unverified values; no invented road or nearest station. Rail requires named station and distance method. |
| Zone color/code | Existing DPT identity and plan legend validation; manual entries and demo have explicit labels. DPT point alone is not an overlay. |
| Legal metrics | Unknown/null unless substantiated. Targeted FAR/OSR evidence search only in matching plan clause; no numeric invention or assertion of current applicability. |
| Percentages | Source-bound RAG output with separate denominators. |
| Road/lot checks | Original PT subdivision PDF 2552 clauses 9, 17, 18; quote matched against actual PDF text. Stricter area/count band is a **conservative screening choice**, not legal cap. |
| Saleable area & lots | Scenario only; clause 34 original-edition park ratio and explicit user deductions/lot size. No physical feasibility guarantee; blocked if original prohibition candidate. |

## Test contract
- 51 automated tests passed (42 existing + 9 new); 100 synthetic fixtures inside existing regression.
- New scenarios verify 38,118.95 m² unit conversion, geometry center/extent, absent zoning, illustrative lot capacity, road screening by area/count, distinct legal denominators, prohibition suppression, input validation, manual provenance, and zero net area.
- Build passes; Vite warns about the existing large bundle.
- Live DPT and official zoning overlay/current-law verification are not validated by these tests. This project is not a substitute for confirmation from the provincial DPT and land authorities.
- Browser UI–Model test passed with local Chromium Headless Shell against the built Vite frontend and real Flask/PDF RAG API, with external tile/DPT requests blocked. It drives Leaflet Draw's completion event (not physical mouse drawing), verifies true polygon metrics, fills demo site facts, checks 11,428.57 m² / 71.43% / 47 lots and cited conditions, downloads a PDF, edits width and verifies the previous report disappears, re-runs and confirms the road screening changes. The 3-page exported PDF opened successfully (~1.3 MB, 15 clickable source links). Map capture with external tiles and live DPT are not verified.
