# Design and implementation | PDF RAG V2

## Data flow

```mermaid
flowchart TD
 A[Measure Land polygon] --> B[Point query to DPT]
 B --> C[Zone color + zone code]
 C --> D[Internal routing: exact plan name/edition]
 D --> E[PDF corpus manifest + SHA256]
 E --> F[Relevant clause/page chunks + general legal sources]
 F --> G[Thai trigram TF-IDF retrieval]
 G --> H[Original-edition rule indicators]
 G --> I[Optional local Qwen grounded claims]
 H --> J[Evidence validator and denominator separation]
 I --> J
 J --> K[3 housing types + conditions + citations]
 K --> L[Screening only / unknown if evidence missing]
 K --> M[Separate hypothetical area budget]
```

## Design decisions
- DPT = identity provider, never legal reasoning. It is a single point, not whole-polygon overlay.
- Code normalization accepts Thai digits and zone abbreviations. Plan-specific PDF legend resolves color when DPT omits it, labelled as candidate. Original year mismatch or code/color conflict fail closed. A missing PDF is never replaced with a different plan.
- Retrieval filter by plan ID and published/effective dates when known. Original sources remain unverified-current. Legal precedence, amendments, exceptions, regulatory applicability must be confirmed before controlling decision.
- Character trigrams + TF-IDF/cosine, clause boundaries when text permits, per-page overlapping segments; no cross-page citation without explicit page. Source document hashes verified at ingestion. OCR is separately marked and never drives numeric rule extraction.
- Qwen optional through local Ollama, citation ID and exact normalized quote validation. Semantic legal correctness still requires human review; no generated number used for an automatic decision.
- Per-use status: residential_candidate / prohibition_candidate / conditional_candidate / unknown, never a final approval. Three separate denominators: entire zone, whole subdivision project, permit parcel; common area uses saleable-area basis.
- Illustrative area budget: A gross area, N mutually exclusive nonpark deductions; S saleable and P garden; S + P + N ≤ A, P ≥ .05 S under original local subdivision clause 34. S ≤ (A−N)/1.05. No legal certified S until full GIS, rules and layout.

## Example test matrix
| Case | Expected behavior |
|---|---|
| Province code 1.1 vs Lam Luk Ka code 1.1 | Different plan-specific colors |
| Lam Luk Ka 6.30 | Special prohibition candidate from clause 12 |
| Nong Suea 5.1 | Townhouse conditional candidate; distinct 5% project and 70% permit-parcel open area |
| TKL 3.15 | Evidence from 2568 amendment; primary plan missing, unknown |
| Mismatched color/number or future edition | Unknown, no cross-plan fallback |
| DPT job stale/out of parcel | No context, all use statuses unknown |
| Demo 100 synthetic parcels | Detached/semi-detached/townhouse status matches generated fixtures |
| 10 rai, nonpark assumption 4,000 sqm | Illustrative 71.43% saleable; not legal eligibility |

Actual automated coverage and local browser tests are in test_results_v2.txt and ui_smoke_results_v2.txt. No real DPT network round-trip or real Qwen model run was verified for this V2 submission.
