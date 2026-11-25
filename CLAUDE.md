# ste-signals

Public site for the Top & Bottom Signals odds. Twice daily a GitHub Action fetches free data, runs the frozen v12 engine and deploys a static site to Cloudflare Workers.

- `engine/compute_signals.py` — the frozen signal engine (v12). Never edit it to fit history; the regression test checks its sha256. New signals go through pre-registration and a single test, then a new engine version.
- `pipeline/sources.py` — one function per data source (network only).
- `pipeline/features.py` — pure calculations, ported from the dashboard's browser scripts (weekly RSI, 40-week average, trend state, analog, VRP, COT z-score, FRED helpers, Bitcoin on-chain).
- `pipeline/build_raw.py` — assembles `raw.json` for the engine; a failed source or out-of-range value is carried forward from `state/raw.json` and listed in `_carried` / `_failed_checks`. Never estimate a value.
- `pipeline/run.py` — fetch → engine → `site/data/latest.json`, `datastatus.json`, `status.json`; appends `state/odds_history.csv`.
- `pipeline/macro.py` + `pipeline/macro_extra.py` — the Macro page (`site/macro.html`, data `site/data/macro.json`): about 80 descriptive indicators tied to STE Foundations (inflation, the Fed, money and credit, government debt, scarce assets, global, playbook), plus the quick look. Runs after `run.py` as its own workflow step with `continue-on-error`, so it never blocks the odds. It never reads or writes `raw.json` or the engine. A failed indicator is carried forward from the last `macro.json` and marked `carried`. Regime labels come from `RULES` in `macro.py` and are shown on the page; change them only on purpose, never to fit today's data.
- Macro page layout (`site/assets/macro.js`): tabs (Quick look by default, one per group, Method), addressable as `macro#fed` etc. Quick look = KPIs, insights, the regime chart (50 years), the `KEY` list of indicators and up to 4 "biggest moves" (1-year change in the top tenth of the indicator's own history on its chart). Inflation charts are shaded by the same bands as the regime label (core PCE from 1960, CPI before). Longer explanations live in tooltips (the i buttons); glossary terms are in `GL` and get a dotted underline (hover or tap). No repeated Foundations lines on cards.
- Macro sources: FRED (most series), federalreserve.gov (FOMC calendar, SEP dot tables, statements, RSS), US Treasury Fiscal Data, IMF COFER (SDMX 3.0 CSV), BIS policy rates, Cleveland Fed nowcast JSON, DefiLlama, Shiller `ie_data.xls` and the GPR file (both via `xlrd`), Twelve Data (ETFs, FX, gold, BTC). CME FedWatch blocks GitHub runners (403, anti-scraping notice), so meeting odds are not shown.
- `.github/workflows/macro-probe.yml` runs `macro.py` on `claude/**` branches and commits `macro.json` back to the branch, for previews. It never deploys.
- `site/` — static site (no build step): `index.html` (odds), `macro.html` (macro regime) and `evidence.html` (tests and data status).
- Public address: https://ste.fund/signals/ via the `ste-fund-router` Worker (strips `/signals`, proxies to the ste-signals Worker). Pages and scripts must use relative URLs (`assets/…`, `data/…`, `evidence`), never `/…`; `tests/test_site_paths.py` enforces this and the workflow checks both addresses after each deploy.
- Freshness: Yahoo rate-limits GitHub runners and FRED posts a day late, so the latest S&P 500 and VIX closes come from FMP (`FMP_API_KEY`); without that key the site runs a trading day behind. Each card's price and 1-day change come from the source's own quote (FMP for the S&P, Twelve Data for the rest): display only, never an engine input.
- Secrets (GitHub Actions): `FRED_API_KEY`, `TWELVEDATA_API_KEY`, `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, optional `FMP_API_KEY`.

Descriptive readings, not investment advice.
