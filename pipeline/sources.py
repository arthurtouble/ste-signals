"""Network access, one function per source. Each returns plain rows or raises; build_raw.py decides
what to do when a source fails (carry yesterday's value forward and flag it)."""
import base64
import csv
import io
import json
import os
import re
import struct
import time
import urllib.error
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
      "Accept": "application/json,text/html,*/*"}


def get(url, tries=4, pause=2.0, as_json=True, headers=None):
    err = None
    for a in range(tries):
        try:
            req = urllib.request.Request(url, headers={**UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read().decode("utf-8", "replace")
            return json.loads(body) if as_json else body
        except urllib.error.HTTPError as e:
            try:
                snippet = e.read().decode("utf-8", "replace")[:200]
            except Exception:  # noqa: BLE001
                snippet = ""
            err = f"{e} {snippet}".strip()
            if 400 <= e.code < 500 and e.code != 429:
                break  # a client error will not fix itself on retry
            if a + 1 < tries:
                time.sleep(pause * (a + 1) * (5 if e.code == 429 else 1))
        except Exception as e:  # noqa: BLE001
            err = e
            if a + 1 < tries:
                time.sleep(pause * (a + 1))
    raise RuntimeError(f"GET failed after {tries} tries: {url.split('?')[0]}: {err}")


# ---------- Yahoo Finance (chart API) ----------
# Yahoo rate-limits GitHub's machines (HTTP 429) for the whole run. Once both hosts refuse one symbol, later calls fail
# at once, so each caller goes straight to its fallback instead of waiting about a minute per symbol.
_yahoo_blocked = [False]


def yahoo_daily(sym, period1, adjusted=False):
    if _yahoo_blocked[0]:
        raise RuntimeError("Yahoo refused an earlier request in this run (HTTP Error 429); not asked again")
    j, last, refused = None, None, 0
    for host in ("query1", "query2"):
        u = f"https://{host}.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?interval=1d&period1={period1}&period2=1900000000"
        try:
            j = get(u, tries=2)
            break
        except RuntimeError as e:
            last = e
            refused += "HTTP Error 429" in str(e)
    if j is None:
        _yahoo_blocked[0] = refused == 2
        raise last
    res = j["chart"]["result"][0]
    ts = res["timestamp"]
    q = res["indicators"]["adjclose"][0]["adjclose"] if adjusted and res["indicators"].get("adjclose") else res["indicators"]["quote"][0]["close"]
    out = []
    for t, c in zip(ts, q):
        if c is None or not c > 0:
            continue
        d = time.strftime("%Y-%m-%d", time.gmtime(t))  # UTC date of the bar, as the dashboard's browser script did
        out.append((d, float(c)))
    dedup = {}
    for d, c in out:
        dedup[d] = c
    return sorted(dedup.items())


# ---------- Cboe index history (fallback for SKEW) ----------
def cboe_history(index):
    body = get(f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{index}_History.csv", as_json=False)
    out = []
    for row in csv.reader(io.StringIO(body)):
        if not row or not re.match(r"\d", row[0]):
            continue
        d = row[0].strip()
        if "/" in d:
            m, dd, yy = d.split("/")
            d = f"{yy}-{int(m):02d}-{int(dd):02d}"
        try:
            out.append((d, float(row[-1])))
        except ValueError:
            continue
    return sorted(out)


# ---------- FRED ----------
def fred(series, start):
    key = os.environ["FRED_API_KEY"]
    u = (f"https://api.stlouisfed.org/fred/series/observations?series_id={series}&api_key={key}&file_type=json"
         f"&observation_start={start}")
    j = get(u)
    return [(o["date"], None if o["value"] in (".", "") else float(o["value"])) for o in j["observations"]]


# ---------- CFTC (legacy futures-only report) ----------
def cftc(code, limit=170):
    q = urllib.parse.urlencode({
        "$select": "report_date_as_yyyy_mm_dd,noncomm_positions_long_all,noncomm_positions_short_all,open_interest_all",
        "$where": f"cftc_contract_market_code='{code}'", "$order": "report_date_as_yyyy_mm_dd DESC", "$limit": str(limit)})
    j = get("https://publicreporting.cftc.gov/resource/6dca-aqww.json?" + q)
    rows = [{"date": r["report_date_as_yyyy_mm_dd"][:10], "long": float(r["noncomm_positions_long_all"]),
             "short": float(r["noncomm_positions_short_all"]), "oi": float(r["open_interest_all"])} for r in j]
    return list(reversed(rows))


# ---------- Coin Metrics community API ----------
def coinmetrics(asset, metrics, start):
    """Fetches metric by metric, so one metric the free tier refuses does not lose the rest.
    Returns rows keyed by time; raises only if every metric failed. `_missing` lists refused metrics."""
    by_t, missing = {}, []
    for m in metrics:
        try:
            for r in _cm_one(asset, m, start):
                by_t.setdefault(r["time"], {"time": r["time"]})[m] = r.get(m)
        except RuntimeError as e:
            missing.append(f"{m}: {e}")
        time.sleep(0.7)  # community tier: 10 requests per 6 seconds
    if not by_t:
        raise RuntimeError("Coin Metrics: " + "; ".join(missing))
    rows = [by_t[t] for t in sorted(by_t)]
    coinmetrics.missing = missing
    return rows


def _cm_one(asset, metric, start):
    metrics = [metric]
    url = (f"https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets={asset}&metrics={','.join(metrics)}"
           f"&frequency=1d&start_time={start}&page_size=10000")
    rows = []
    while url:
        j = get(url)
        rows += j["data"]
        url = j.get("next_page_url")
    return rows


# ---------- Twelve Data ----------
_last_td = [0.0]


def twelvedata(symbol, outputsize=5000, interval="1day", end_date=None):
    key = os.environ["TWELVEDATA_API_KEY"]
    wait = 8.5 - (time.time() - _last_td[0])  # free plan: 8 requests a minute
    if wait > 0:
        time.sleep(wait)
    p = {"symbol": symbol, "interval": interval, "outputsize": outputsize, "apikey": key, "order": "ASC"}
    if end_date:
        p["end_date"] = end_date
    j = get("https://api.twelvedata.com/time_series?" + urllib.parse.urlencode(p))
    _last_td[0] = time.time()
    if j.get("status") == "error":
        raise RuntimeError(f"Twelve Data {symbol}: {j.get('message')}")
    return [(v["datetime"][:10], float(v["close"])) for v in j["values"]]


def twelvedata_quote(symbol):
    """Latest quote with the source's own previous close and % change (not computed from a stored price)."""
    key = os.environ["TWELVEDATA_API_KEY"]
    wait = 8.5 - (time.time() - _last_td[0])
    if wait > 0:
        time.sleep(wait)
    j = get("https://api.twelvedata.com/quote?" + urllib.parse.urlencode({"symbol": symbol, "apikey": key}))
    _last_td[0] = time.time()
    if j.get("status") == "error":
        raise RuntimeError(f"Twelve Data quote {symbol}: {j.get('message')}")
    return {"price": float(j["close"]), "prev_close": float(j["previous_close"]), "chg_pct": float(j["percent_change"]),
            "as_of": str(j["datetime"])[:10], "open": bool(j.get("is_market_open")), "src": "Twelve Data"}


# ---------- Financial Modeling Prep (optional key FMP_API_KEY) ----------
def fmp_key():
    return os.environ.get("FMP_API_KEY") or None


def fmp_eod(symbol, start):
    """Official daily closes, e.g. ^GSPC or ^VIX. FMP posts the US close the same evening."""
    j = get("https://financialmodelingprep.com/stable/historical-price-eod/light?" +
            urllib.parse.urlencode({"symbol": symbol, "from": start, "apikey": fmp_key()}))
    if not isinstance(j, list):
        raise RuntimeError(f"FMP {symbol}: {str(j)[:150]}")
    return sorted((r["date"][:10], float(r["price"])) for r in j if r.get("price") is not None)


def fmp_quote(symbol):
    j = get("https://financialmodelingprep.com/stable/quote?" + urllib.parse.urlencode({"symbol": symbol, "apikey": fmp_key()}))
    if not isinstance(j, list) or not j:
        raise RuntimeError(f"FMP quote {symbol}: {str(j)[:150]}")
    q = j[0]
    from datetime import datetime, timezone  # noqa: PLC0415
    from zoneinfo import ZoneInfo  # noqa: PLC0415
    d = datetime.fromtimestamp(int(q["timestamp"]), timezone.utc).astimezone(ZoneInfo("America/New_York")).date().isoformat()
    return {"price": float(q["price"]), "prev_close": float(q["previousClose"]), "chg_pct": float(q["changePercentage"]),
            "as_of": d, "src": "FMP"}


# ---------- Checkonchain chart pages (Plotly HTML) ----------
def _decode(arr):
    if isinstance(arr, dict) and "bdata" in arr:
        dt = arr.get("dtype", "f8")
        fmt = {"f8": "d", "f4": "f", "i4": "i", "i2": "h", "i1": "b", "u1": "B", "u2": "H", "u4": "I"}[dt]
        raw = base64.b64decode(arr["bdata"])
        n = len(raw) // struct.calcsize(fmt)
        return list(struct.unpack("<" + fmt * n, raw))
    return arr


def checkonchain(path):
    html = get("https://charts-cdn.checkonchain.com/btconchain/" + path, as_json=False)
    m = re.search(r"Plotly\.newPlot\(\s*['\"][^'\"]+['\"]\s*,\s*(\[.*?\])\s*,\s*\{", html, re.S)
    if not m:
        raise RuntimeError("Checkonchain: no Plotly data in " + path)
    traces = json.loads(m.group(1))
    out = {}
    for t in traces:
        name = t.get("name")
        if name:
            out[name] = (_decode(t.get("x", [])), _decode(t.get("y", [])))
    return out


# ---------- small sources ----------
def fear_greed():
    j = get("https://api.alternative.me/fng/?limit=1")
    d = j["data"][0]
    return int(d["value"]), time.strftime("%Y-%m-%d", time.gmtime(int(d["timestamp"])))


def ebp():
    txt = get("https://www.federalreserve.gov/econres/notes/feds-notes/ebp_csv.csv", as_json=False)
    rows = [r for r in csv.reader(io.StringIO(txt.strip()))][1:]
    return rows[-1], rows[-7]
