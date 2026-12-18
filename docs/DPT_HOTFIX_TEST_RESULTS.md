# DPT color regression, 2026-12-18

- User-reported point: 13.986107, 100.607325. Screenshot showed DPT code 3.9, no color. This is a reported point, not a reverified live lookup.
- Fixture: code 3.9 + TKL title -> red candidate from the TKL Gazette map legend; unknown title or incompatible plan -> no color guess.
- Automated Python tests: 42 passed (including 10 new zoning/manual tests). Flask /health returned HTTP 200 and Vite returned HTTP 200 on local test server.
- Production Vite build succeeded; large bundle warning only.
- Browser smoke attempted: local Chromium launcher failed because the Chromium binary was absent. Live DPT and the updated browser E2E could not be confirmed in this environment. Run tests/ui_smoke.py on a computer with a functioning Chromium installation.
- Manual review is never a server-owned DPT result. TKL 2552 main PDF is missing, therefore no legally approved percentages or permission are asserted.
