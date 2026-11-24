# ste-signals

Public site for the Top & Bottom Signals odds. Twice daily a GitHub Action fetches free data, runs the frozen v12 engine and deploys a static site to Cloudflare Workers.

- `engine/compute_signals.py` — the frozen signal engine (v12). Never edit it to fit history; the regression test checks its sha256. New signals go through pre-registration and a single test, then a new engine version.
- `pipeline/sources.py` — one function per data source (network only).
- `pipeline/features.py` — pure calculations, ported from the dashboard's browser scripts (weekly RSI, 40-week average, trend state, analog, VRP, COT z-score, FRED helpers, Bitcoin on-chain).
- `pipeline/build_raw.py` — assembles `raw.json` for the engine; a failed source or out-of-range value is carried forward from `state/raw.json` and listed in `_carried` / `_failed_checks`. Never estimate a value.
- `pipeline/run.py` — fetch → engine → `site/data/latest.json`, `datastatus.json`, `status.json`; appends `state/odds_history.csv`.
- `site/` — static site (no build step): `index.html` (odds) and `evidence.html` (tests and data status).
- Public address: https://ste.fund/signals/ via the `ste-fund-router` Worker (strips `/signals`, proxies to the ste-signals Worker). Pages and scripts must use relative URLs (`assets/…`, `data/…`, `evidence`), never `/…`; `tests/test_site_paths.py` enforces this and the workflow checks both addresses after each deploy.
- Freshness: Yahoo rate-limits GitHub runners and FRED posts a day late, so the latest S&P 500 and VIX closes come from FMP (`FMP_API_KEY`); without that key the site runs a trading day behind. Each card's price and 1-day change come from the source's own quote (FMP for the S&P, Twelve Data for the rest): display only, never an engine input.
- Secrets (GitHub Actions): `FRED_API_KEY`, `TWELVEDATA_API_KEY`, `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, optional `FMP_API_KEY`.

Descriptive readings, not investment advice.
