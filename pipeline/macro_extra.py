"""Sources and calculations for the Macro page that need more than one FRED series: prices, the Fed's own
pages, Treasury, IMF, BIS, CME, and the quick-look rules. Network calls live in the functions named for
their source; everything returns plain lists and dicts. Nothing here feeds the signal engine."""
import csv
import difflib
import html
import io
import bisect
import json
import math
import os
import re
import time
import urllib.parse
from datetime import date, datetime, timedelta, timezone

import sources as S

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, "state")
_fred = None
_log = None
_px = {}
FED = "https://www.federalreserve.gov"
FD = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"


def init(fred, log):
    global _fred, _log
    _fred, _log = fred, log


def D(s):
    return date.fromisoformat(s[:10])


def today():
    return datetime.now(timezone.utc).date()


def at_or_before(rows, d, tol_days=None):
    d = D(d) if isinstance(d, str) else d
    best = None
    for r in rows:
        if D(r[0]) <= d:
            best = r
        else:
            break
    if best and tol_days is not None and (d - D(best[0])).days > tol_days:
        return None
    return best


def last(rows):
    return rows[-1] if rows else None


def r2(x, n=2):
    return None if x is None or not math.isfinite(x) else round(x, n)


# ---------------------------------------------------------------- prices
TD = {"gold": "XAU/USD", "btc": "BTC/USD", "dbc": "DBC", "acwi": "ACWI", "tlt": "TLT", "tip": "TIP", "ief": "IEF",
      "eur": "EUR/USD", "chf": "USD/CHF", "sgd": "USD/SGD", "jpy": "USD/JPY", "cny": "USD/CNY", "gbp": "GBP/USD"}


def px(key):
    """Daily closes, ascending. S&P 500 comes from the main run's own file; the rest from Twelve Data."""
    if key in _px:
        return _px[key]
    if key == "spx":
        rows = [(d, float(c)) for d, c in json.load(open(os.path.join(STATE, "spx_daily.json")))]
    else:
        rows = S.twelvedata(TD[key], 5000)
        if key == "gold" and rows:  # 5000 days is about 14 years of gold; one more page gives history to 2000
            try:
                more = S.twelvedata(TD[key], 5000, end_date=rows[0][0])
                rows = sorted(dict(more + rows).items())
            except Exception:  # noqa: BLE001
                pass
    rows = [(d, v) for d, v in rows if v]
    if not rows:
        raise RuntimeError(f"no prices for {key}")
    _px[key] = rows
    return rows


def ratio(a, b):
    A, B = px(a), px(b)
    return [(d, v / r[1]) for d, v in A if (r := at_or_before(B, d, 5)) and D(d) >= D(B[0][0])]


def homes_gold(fred):
    g = px("gold")
    out = []
    for d, v in fred("CSUSHPINSA", "2000-01-01"):
        m = [x for _, x in g if _.startswith(d[:7])]
        if m:
            out.append((d, v / (sum(m) / len(m))))
    return out


def net_liquidity(fred):
    """WALCL and WTREGEN are in millions; RRPONTSYD is in billions (daily). Result in trillions, weekly."""
    tga = fred("WTREGEN", "2008-01-01")
    rrp = fred("RRPONTSYD", "2008-01-01")
    out = []
    for d, w in fred("WALCL", "2008-01-01"):
        t = at_or_before(tga, d, 10)
        r = at_or_before(rrp, d, 10)
        if t:
            out.append((d, (w - t[1] - 1000 * (r[1] if r else 0)) / 1e6))
    return out


def _ym(d, k):
    m = int(d[:4]) * 12 + int(d[5:7]) - 1 + k
    return f"{m // 12:04d}-{m % 12 + 1:02d}"


def yoy_m(rows):
    """Monthly yearly change. A single missing month (Oct 2025 CPI, lost to the shutdown) is filled with the
    geometric mean of the months either side, the same rule as macro.yoy and features.Monthly."""
    idx = {d[:7]: v for d, v in rows}
    for k in list(idx):
        nxt, gap = _ym(k, 1), _ym(k, 2)
        if nxt not in idx and gap in idx and idx[k] > 0 and idx[gap] > 0:
            idx[nxt] = math.sqrt(idx[k] * idx[gap])
    return [(d, 100 * (v / idx[f"{int(d[:4]) - 1}{d[4:7]}"] - 1)) for d, v in rows if idx.get(f"{int(d[:4]) - 1}{d[4:7]}")]


def sep_longrun(fred, sid):
    rows = fred(sid, "2012-01-01")
    if not rows:
        raise RuntimeError(f"{sid} empty")
    return rows


def taylor_gap(fred):
    core = yoy_m(fred("PCEPILFE", "1959-01-01"))
    u = fred("UNRATE", "1990-01-01")
    ff = fred("DFF", "1990-01-01")
    lr = sep_longrun(fred, "FEDTARMDLR")
    ulr = sep_longrun(fred, "UNRATEMDLR")
    out = []
    for d, pi in core:
        if D(d) < D(lr[0][0]):
            continue
        uu, rr, ul = at_or_before(u, d, 5), at_or_before(lr, d), at_or_before(ulr, d)
        f = [v for x, v in ff if x.startswith(d[:7])]
        if not (uu and rr and ul and f):
            continue
        rule = (rr[1] - 2) + pi + 0.5 * (pi - 2) + 1.0 * (ul[1] - uu[1])
        out.append((d, sum(f) / len(f) - rule))
    return out


def ebp_series():
    txt = S.get("https://www.federalreserve.gov/econres/notes/feds-notes/ebp_csv.csv", as_json=False)
    rows = list(csv.reader(io.StringIO(txt.strip())))
    head = [h.strip().lower() for h in rows[0]]
    i = head.index("ebp") if "ebp" in head else 2
    return [(r[0][:7] + "-01", float(r[i])) for r in rows[1:] if len(r) > i and r[i] not in ("", "NA")]


def cb_gold():
    """World Gold Council tonnes, carried in the main run's state (gold.cb_tonnes_q). Kept as a quarterly history here."""
    raw = json.load(open(os.path.join(STATE, "raw.json")))
    g = raw.get("gold", {})
    t, q = g.get("cb_tonnes_q"), g.get("cb_quarter")
    if t is None or not q:
        raise RuntimeError("no central bank gold value in state/raw.json")
    m = re.match(r"Q(\d) (\d{4})", q)
    d = f"{m.group(2)}-{3 * int(m.group(1)) - 2:02d}-01"
    p = os.path.join(STATE, "macro_cbgold.json")
    hist = {}
    try:
        hist = json.load(open(p))
    except Exception:  # noqa: BLE001
        pass
    hist.update(CB_GOLD_HISTORY)
    hist[d] = float(t)
    json.dump(dict(sorted(hist.items())), open(p, "w"), indent=0)
    return sorted(hist.items())


# World Gold Council, Gold Demand Trends: central bank net purchases, tonnes per quarter (filled in from the reports).
CB_GOLD_HISTORY = {}


# ---------------------------------------------------------------- US Treasury Fiscal Data (no key)
def fd(path, size=100, sort="-record_date", extra=""):
    j = S.get(f"{FD}{path}?sort={sort}&page%5Bsize%5D={size}{extra}")
    return j["data"]


_dp = None


def debt_penny():
    rows = fd("v2/accounting/od/debt_to_penny", 3000)
    return sorted((r["record_date"], float(r["tot_pub_debt_out_amt"]) / 1e12) for r in rows)


def avg_rate_gap(fred):
    rows = fd("v2/accounting/od/avg_interest_rates", 3000, extra="&filter=security_desc:eq:Total%20Marketable")
    avg = sorted((r["record_date"][:7] + "-01", float(r["avg_interest_rate_amt"])) for r in rows)
    cpi = yoy_m(fred("CPIAUCSL", "1990-01-01"))
    ci = {d[:7]: v for d, v in cpi}
    return [(d, v - ci[d[:7]]) for d, v in avg if d[:7] in ci]


def auctions():
    """Bid-to-cover at each new 10-year note auction (reopenings left out): TreasuryDirect for the recent ones, Fiscal Data for the history."""
    rows = fd("v1/accounting/od/auctions_query", 400, sort="-auction_date",
              extra="&filter=security_term:eq:10-Year,security_type:eq:Note")
    out = {r["auction_date"]: float(r["bid_to_cover_ratio"]) for r in rows if r.get("bid_to_cover_ratio") not in (None, "", "null")}
    try:
        for a in _cached_auctions():
            if a["term"] == 10 and a["label"] == "10-Year":
                out[a["date"]] = a["btc"]
    except Exception:  # noqa: BLE001
        pass
    if not out:
        raise RuntimeError("no 10-year auctions")
    return sorted(out.items())


# ---------------------------------------------------------------- other free APIs
def stablecoins():
    j = S.get("https://stablecoins.llama.fi/stablecoincharts/all")
    out = []
    for r in j:
        v = (r.get("totalCirculatingUSD") or {}).get("peggedUSD")
        if v:
            out.append((datetime.fromtimestamp(int(r["date"]), timezone.utc).date().isoformat(), v / 1e9))
    return out


def cofer():
    """IMF COFER: US dollar share of allocated foreign exchange reserves, quarterly."""
    txt = S.get("https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/COFER/+/*?c%5BTIME_PERIOD%5D=ge:1999-Q1&format=csv",
                as_json=False, headers={"Accept": "application/vnd.sdmx.data+csv;version=2.0.0"})
    out = []
    for r in csv.DictReader(io.StringIO(txt)):
        if (r.get("INDICATOR"), r.get("FXR_CURRENCY"), r.get("TYPE_OF_TRANSFORMATION"), r.get("FREQUENCY")) == ("AFXRA", "CI_USD", "SHRO_PT", "Q") and r.get("OBS_VALUE"):
            y, q = r["TIME_PERIOD"].split("-Q")
            out.append((f"{y}-{3 * int(q) - 2:02d}-01", float(r["OBS_VALUE"])))
    if not out:
        raise RuntimeError("COFER: no dollar share rows")
    return sorted(out)


def _xls_rows(url):
    import xlrd  # noqa: PLC0415
    req = __import__("urllib.request").request.Request(url, headers=S.UA)
    with __import__("urllib.request").request.urlopen(req, timeout=90) as r:
        data = r.read()
    return xlrd.open_workbook(file_contents=data)


def gpr():
    wb = _xls_rows("https://www.matteoiacoviello.com/gpr_files/data_gpr_export.xls")
    sh = wb.sheet_by_index(0)
    head = [str(c.value).strip().lower() for c in sh.row(0)]
    im, ig = head.index("month"), head.index("gpr")
    out = []
    import xlrd  # noqa: PLC0415
    for i in range(1, sh.nrows):
        m, g = sh.cell(i, im), sh.cell(i, ig)
        if g.ctype == xlrd.XL_CELL_NUMBER and m.ctype in (xlrd.XL_CELL_DATE, xlrd.XL_CELL_NUMBER):
            d = xlrd.xldate_as_datetime(m.value, wb.datemode).date().replace(day=1)
            out.append((d.isoformat(), float(g.value)))
    return out


_cape = None


def cape():
    """Shiller CAPE from ie_data.xls: real price over the 10-year average of real earnings, computed from the
    P, E and CPI columns so it doesn't depend on where the sheet puts its CAPE column."""
    global _cape
    if _cape:
        return _cape
    page = S.get("https://shillerdata.com/", as_json=False)
    m = re.search(r'(//img1\.wsimg\.com/[^"\']*/ie_data\.xls[^"\']*)', page)
    if not m:
        raise RuntimeError("Shiller data link not found")
    wb = _xls_rows("https:" + html.unescape(m.group(1)))
    sh = wb.sheet_by_name("Data")
    hr = next(i for i in range(15) if {"P", "E", "CPI"} <= {str(c.value).strip() for c in sh.row(i)})
    head = [str(c.value).strip() for c in sh.row(hr)]
    ip, ie, ic = head.index("P"), head.index("E"), head.index("CPI")
    rows = []
    for i in range(hr + 1, sh.nrows):
        dv = sh.cell(i, 0).value
        if not isinstance(dv, float):
            continue
        y, mo = int(dv), int(round((dv - int(dv)) * 100))
        if not 1 <= mo <= 12:
            continue
        p, e, c = sh.cell(i, ip).value, sh.cell(i, ie).value, sh.cell(i, ic).value
        rows.append((f"{y:04d}-{mo:02d}-01", p if isinstance(p, float) else None, e if isinstance(e, float) else None, c if isinstance(c, float) else None))
    cpi_now = next(c for _, _, _, c in reversed(rows) if c)
    out = []
    for k in range(119, len(rows)):
        d, p, _, c = rows[k]
        win = rows[k - 119:k + 1]
        if not (p and c) or any(not (w[2] and w[3]) for w in win):
            continue
        avg_e = sum(w[2] * cpi_now / w[3] for w in win) / 120
        out.append((d, (p * cpi_now / c) / avg_e))
    if not out:
        raise RuntimeError("Shiller: no CAPE rows")
    _cape = out
    return out


def ecy(fred):
    c = cape()
    ry = fred("DFII10", "2003-01-01")
    out = []
    for d, v in c:
        m = [x for t, x in ry if t.startswith(d[:7])]
        if m:
            out.append((d, 100 / v - sum(m) / len(m)))
    return out


def fed_share(fred):
    """Treasuries held by the Fed (TREAST, millions) over debt held by the public (Treasury, daily)."""
    rows = fd("v2/accounting/od/debt_to_penny", 3000)
    pub = sorted((r["record_date"], float(r["debt_held_public_amt"]) / 1e6) for r in rows)
    out = []
    for d, v in fred("TREAST", "2003-01-01"):
        p = at_or_before(pub, d, 10)
        if p:
            out.append((d, 100 * v / p[1]))
    return out


# ---------------------------------------------------------------- Federal Reserve pages
def strip(s):
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).replace("\xa0", " ").strip()


_cal = None


def fed_calendar():
    global _cal
    if _cal is None:
        _cal = S.get(FED + "/monetarypolicy/fomccalendars.htm", as_json=False)
    return _cal


MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August", "September",
                                       "October", "November", "December"], 1)}


def meetings():
    """FOMC meeting end dates from the Fed's calendar page, with a flag for meetings with projections (*)."""
    h = fed_calendar()
    out = []
    for ym in re.finditer(r"(\d{4}) FOMC Meetings", h):
        year = int(ym.group(1))
        end = h.find("FOMC Meetings", ym.end())
        block = h[ym.end(): end if end > 0 else len(h)]
        for m in re.finditer(r'fomc-meeting__month[^>]*>\s*<strong>([^<]+)</strong>.*?fomc-meeting__date[^>]*>([^<]+)<', block, re.S):
            mon, dates = m.group(1).strip(), m.group(2).strip()
            last_mon = mon.split("/")[-1]
            mi = MONTHS.get(last_mon) or next((v for k, v in MONTHS.items() if k.startswith(last_mon[:3])), None)
            dd = re.findall(r"\d+", dates)
            if not mi or not dd:
                continue
            try:
                out.append({"date": date(year, mi, int(dd[-1])).isoformat(), "label": f"{mon} {dates.replace('*', '').strip()}",
                            "sep": "*" in dates, "notation_vote": "notation" in dates.lower()})
            except ValueError:
                continue
    return sorted({m["date"]: m for m in out}.values(), key=lambda m: m["date"])


def _cells(row):
    return [strip(c) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)]


def sep(d):
    h = S.get(f"{FED}/monetarypolicy/fomcprojtabl{d}.htm", as_json=False)
    tables = re.findall(r"<table.*?</table>", h, re.S)
    dots, years = None, None
    for t in tables:
        rows = re.findall(r"<tr.*?</tr>", t, re.S)
        if not rows:
            continue
        head = _cells(rows[0])
        if head and head[0].startswith("Midpoint of target range"):
            years = head[1:]
            dots = {y: [] for y in years}
            for r in rows[1:]:
                c = _cells(r)
                if len(c) != len(years) + 1:
                    continue
                rate = float(c[0])
                for y, n in zip(years, c[1:]):
                    if n.strip().isdigit():
                        dots[y].append([rate, int(n)])
            break
    if not dots:
        raise RuntimeError(f"SEP {d}: dot table not found")
    # Table 1: medians and the previous round's medians
    med = {}
    t1 = tables[0]
    var = None
    for r in re.findall(r"<tr.*?</tr>", t1, re.S):
        c = _cells(r)
        if len(c) < 6:
            continue
        name = re.sub(r"\s*\d+$", "", c[0]).strip()
        vals = [x if x else None for x in c[1:6]]
        if name in ("Change in real GDP", "Unemployment rate", "PCE inflation", "Core PCE inflation", "Federal funds rate"):
            var = name
            med[var] = {"now": vals, "prev": None}
        elif var and name.endswith("projection") and med[var]["prev"] is None:
            med[var]["prev"] = vals
    return {"date": f"{d[:4]}-{d[4:6]}-{d[6:]}", "years": years, "dots": dots, "medians": med,
            "url": f"{FED}/monetarypolicy/fomcprojtabl{d}.htm"}


def statement_paras(d):
    """Paragraphs of an FOMC statement, from the vote line to the last paragraph before the media contact."""
    h = S.get(f"{FED}/newsevents/pressreleases/monetary{d}a.htm", as_json=False)
    i = h.find('id="article"')
    body = h[i: i + 60000]
    out = []
    for p in re.findall(r"<p>(.*?)</p>", body, re.S):
        p = strip(p).replace("\u2013", "-").replace("\u2014", "-")
        if not p:
            continue
        if p.startswith("For media inquiries") or p.startswith("Implementation Note"):
            break
        out.append(p)
    return out


def word_diff(a, b):
    """Word-level diff of two statements: [[op, text]] where op is '=', '+' or '-'."""
    A, B = " ¶ ".join(a).split(" "), " ¶ ".join(b).split(" ")
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, A, B, autojunk=False).get_opcodes():
        if tag == "equal":
            out.append(["=", " ".join(B[j1:j2])])
        else:
            if i2 > i1:
                out.append(["-", " ".join(A[i1:i2])])
            if j2 > j1:
                out.append(["+", " ".join(B[j1:j2])])
    return out


def rss(url, n=8):
    x = S.get(url, as_json=False)
    items = []
    for it in re.findall(r"<item>(.*?)</item>", x, re.S):
        g = lambda tag: strip(re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", (re.search(f"<{tag}>(.*?)</{tag}>", it, re.S) or [None, ""])[1], flags=re.S))
        try:
            dt = datetime.strptime(g("pubDate")[:16], "%a, %d %b %Y").date().isoformat()
        except ValueError:
            dt = None
        items.append({"title": g("title"), "url": g("link"), "desc": g("description"), "date": dt})
    return items[:n]


def release_next(rid, name):
    k = os.environ["FRED_API_KEY"]
    j = S.get(f"https://api.stlouisfed.org/fred/release/dates?release_id={rid}&api_key={k}&file_type=json"
              f"&include_release_dates_with_no_data=true&sort_order=desc&limit=24")
    ds = sorted(r["date"] for r in j["release_dates"])
    t = today().isoformat()
    past = [d for d in ds if d < t]
    fut = [d for d in ds if d >= t]
    return {"name": name, "next": fut[0] if fut else None, "last": past[-1] if past else None}


# ---------------------------------------------------------------- specials (each returns a dict for macro.json)
def sp_regime(by):
    cpi = _fred("CPIAUCNS", "1913-01-01")
    y = yoy_m(cpi)
    core = yoy_m(_fred("PCEPILFE", "1959-01-01"))
    m2 = yoy_m(_fred("M2SL", "1959-01-01"))
    falls, cur = [], None
    for d, v in m2:
        if v < 0:
            cur = cur or {"start": d, "min": v}
            cur["end"], cur["min"] = d, min(cur["min"], v)
        elif cur:
            falls.append(cur)
            cur = None
    if cur:
        falls.append(cur)
    return {"cpi": [[d[:7], round(v, 2)] for d, v in y], "core_pce": [[d[:7], round(v, 2)] for d, v in core],
            "m2_falls": [{k: (round(v, 1) if isinstance(v, float) else v) for k, v in f.items()} for f in falls]}


def target_history():
    up = _fred("DFEDTARU", "2008-12-16")
    lo = _fred("DFEDTARL", "2008-12-16")
    li = dict(lo)
    moves, prev = [], None
    for d, u in up:
        if prev is not None and u != prev:
            moves.append({"date": d, "chg": round(u - prev, 3)})
        prev = u
    return up[-1][0], li.get(up[-1][0]), up[-1][1], moves


def sp_fed(by):
    d, lo, hi, moves = target_history()
    t = today()
    last_move = moves[-1] if moves else None
    cuts12 = sum(1 for m in moves if D(m["date"]) >= t - timedelta(days=365) and m["chg"] < 0)
    hikes12 = sum(1 for m in moves if D(m["date"]) >= t - timedelta(days=365) and m["chg"] > 0)
    cut3 = any(m["chg"] < 0 and D(m["date"]) >= t - timedelta(days=92) for m in moves)
    hike6 = any(m["chg"] > 0 and D(m["date"]) >= t - timedelta(days=183) for m in moves)
    ms = meetings()
    nxt = [m for m in ms if m["date"] >= t.isoformat()][:4]
    seps = sorted(set(re.findall(r"fomcprojtabl(\d{8})\.htm", fed_calendar())))
    cur = sep(seps[-1])
    prev = sep(seps[-2]) if len(seps) > 1 else None
    yields = {}
    for sid, lab in (("DGS1MO", "1 month"), ("DGS3MO", "3 months"), ("DGS6MO", "6 months"), ("DGS1", "1 year"), ("DGS2", "2 years")):
        r = last(_fred(sid, "2025-01-01"))
        if r:
            yields[lab] = {"date": r[0], "value": r[1]}
    return {"as_of": d, "target": [lo, hi], "mid": (lo + hi) / 2 if lo is not None else None, "last_move": last_move,
            "moves": moves[-16:], "cuts_12m": cuts12, "hikes_12m": hikes12, "cut_3m": cut3, "hike_6m": hike6,
            "next_meetings": nxt, "sep": cur, "sep_prev": prev, "yields": yields}


def sp_statement(by):
    stm = sorted(set(re.findall(r"/newsevents/pressreleases/monetary(\d{8})a\.htm", fed_calendar())))
    a, b = statement_paras(stm[-2]), statement_paras(stm[-1])
    vote = next((p for p in b if "vote" in p.lower() and len(p) < 200), None)
    dissent = next((p for p in b if p.startswith("Voting against")), None)
    body_a = [p for p in a if p != next((q for q in a if "vote" in q.lower() and len(q) < 200), None)]
    body_b = [p for p in b if p != vote]
    return {"date": f"{stm[-1][:4]}-{stm[-1][4:6]}-{stm[-1][6:]}", "prev_date": f"{stm[-2][:4]}-{stm[-2][4:6]}-{stm[-2][6:]}",
            "url": f"{FED}/newsevents/pressreleases/monetary{stm[-1]}a.htm", "vote": vote, "dissent": dissent,
            "diff": word_diff(body_a, body_b)}


def sp_calendar(by):
    rel = [(10, "CPI"), (54, "PCE inflation (personal income)"), (50, "Jobs report"), (53, "GDP"), (192, "Job openings (JOLTS)"),
           (180, "Jobless claims"), (20, "Fed balance sheet (H.4.1)"), (21, "Money supply (H.6)")]
    out = []
    for rid, name in rel:
        try:
            out.append(release_next(rid, name))
        except Exception as e:  # noqa: BLE001
            _log(f"release dates {name}", False, e)
        time.sleep(0.3)
    return {"releases": out, "meetings": [m for m in meetings() if m["date"] >= today().isoformat()][:8]}


def sp_feeds(by):
    sp = rss(FED + "/feeds/speeches.xml", 10)
    pr = [x for x in rss(FED + "/feeds/press_monetary.xml", 20) if re.search(r"Minutes of the Federal Open|FOMC statement|Beige Book|projections", x["title"], re.I)]
    return {"speeches": sp, "releases": pr[:6]}


NC_MEASURES = [("cpi", "CPI", "CPI Inflation", "Actual CPI Inflation"), ("core_cpi", "Core CPI", "Core CPI Inflation", "Actual Core CPI Inflation"),
               ("pce", "PCE", "PCE Inflation", "Actual PCE Inflation"), ("core_pce", "Core PCE", "Core PCE Inflation", "Actual Core PCE Inflation")]


def _nc_charts(kind):
    """Cleveland Fed nowcast file: one chart per target month. Data points line up with the categories that are not
    vertical lines; each nowcast series runs daily until the release, and the 'Actual' series holds the first
    published value on its release day."""
    out = {}
    for ch in S.get(f"https://www.clevelandfed.org/-/media/files/webcharts/inflationnowcasting/nowcast_{kind}.json"):
        sub = ch["chart"].get("subcaption", "")
        m = re.match(r"(\d{4})-(\d{1,2})$", sub)
        if not m:
            continue
        y, mo = int(m.group(1)), int(m.group(2))
        labels = [x.get("label", "") for x in ch.get("categories", [{}])[0].get("category", []) if not x.get("vline")]

        def when(lab, y=y, mo=mo):
            mm, dd = int(lab[:2]), int(lab[3:5])
            return date(y + (1 if mm < mo else 0), mm, dd).isoformat()
        ser = {}
        for ds in ch.get("dataset", []):
            pts = []
            for k, x in enumerate(ds.get("data", [])):
                v = x.get("value")
                if v not in ("", None) and k < len(labels) and re.match(r"\d\d/\d\d", labels[k]):
                    pts.append((when(labels[k]), float(v)))
            ser[ds.get("seriesname", "")] = pts
        out[f"{y:04d}-{mo:02d}"] = {"series": ser, "updated": ch["chart"].get("_comment", "")[:10]}
    return out


def sp_nowcast(by):
    """Next release: the nowcast for the earliest month not yet published. Track record: the last nowcast before each
    release against the first published value, for the last 24 releases."""
    files = {"m": _nc_charts("month"), "y": _nc_charts("year")}
    dates = {}
    for rid, key in ((10, "cpi"), (54, "pce")):
        try:
            dates[key] = release_next(rid, key)
        except Exception as e:  # noqa: BLE001
            _log(f"nowcast release dates {key}", False, e)
    res = {"measures": [], "updated": None}
    for key, name, nser, aser in NC_MEASURES:
        hist, pending = [], []
        for month in sorted(files["m"]):
            row = {"month": month}
            for unit, f in files.items():
                ch = f.get(month)
                if not ch:
                    continue
                res["updated"] = max(res["updated"] or "", ch["updated"])
                act, now = ch["series"].get(aser, []), ch["series"].get(nser, [])
                if act:
                    rel = act[-1][0]
                    before = [v for d, v in now if d < rel]
                    row.update({"released": rel, "actual_" + unit: round(act[-1][1], 3)})
                    if before:
                        row["nowcast_" + unit] = round(before[-1], 3)
                elif now:
                    row.update({"nowcast_" + unit: round(now[-1][1], 3), "as_of": now[-1][0]})
            if "released" in row:
                hist.append(row)
            elif any(k.startswith("nowcast_") for k in row):
                pending.append(row)
        grp = "cpi" if "CPI" in name else "pce"
        # a month that was never published (Oct 2025 CPI, lost to the shutdown) is not "next": only months after the last release
        pending = [r for r in pending if not hist or r["month"] > hist[-1]["month"]]
        nxt = pending[0] if pending else None
        if nxt:
            nxt["release"] = (dates.get(grp) or {}).get("next")
        res["measures"].append({"key": key, "name": name, "group": grp, "next": nxt, "after": pending[1:2],
                                "history": hist[-24:]})
    if not any(m["history"] for m in res["measures"]):
        raise RuntimeError("nowcast file had no releases")
    return res


BIS = [("US", "United States"), ("XM", "Euro area"), ("GB", "United Kingdom"), ("JP", "Japan"), ("CN", "China"), ("CH", "Switzerland"),
       ("CA", "Canada"), ("AU", "Australia"), ("IN", "India"), ("BR", "Brazil"), ("KR", "South Korea"), ("MX", "Mexico"), ("SA", "Saudi Arabia"),
       ("AE", "UAE"), ("TR", "Turkey"), ("SG", "Singapore")]


def sp_world(by):
    codes = "+".join(c for c, _ in BIS if c != "SG")
    start = (today() - timedelta(days=500)).strftime("%Y-%m")
    txt = S.get(f"https://stats.bis.org/api/v1/data/WS_CBPOL/M.{codes}/all?startPeriod={start}&format=csv", as_json=False)
    series = {}
    for r in csv.DictReader(io.StringIO(txt)):
        if r.get("OBS_VALUE") not in (None, "", "NaN"):
            series.setdefault(r["REF_AREA"], []).append((r["TIME_PERIOD"], float(r["OBS_VALUE"])))
    rows = []
    for c, name in BIS:
        s = sorted(series.get(c, []))
        if not s:
            continue
        d, v = s[-1]
        ya = next((x for x in reversed(s) if x[0] <= f"{int(d[:4]) - 1}{d[4:]}"), None)
        rows.append({"code": c, "name": name, "rate": v, "as_of": d, "chg_12m": None if not ya else round(v - ya[1], 2)})
    cut = sum(1 for r in rows if r["chg_12m"] is not None and r["chg_12m"] < -0.001)
    hike = sum(1 for r in rows if r["chg_12m"] is not None and r["chg_12m"] > 0.001)
    return {"rows": rows, "cutting": cut, "hiking": hike, "holding": len(rows) - cut - hike}


TREND = [("spx", "US stocks (S&P 500)"), ("acwi", "Global stocks (ACWI)"), ("tlt", "Long Treasuries (TLT)"), ("ief", "10-year Treasuries (IEF)"),
         ("tip", "Inflation-linked bonds (TIP)"), ("dbc", "Commodities (DBC)"), ("gold", "Gold"), ("btc", "Bitcoin"), ("dollar", "Dollar (broad index)")]


def weekly(rows):
    m = {}
    for d, v in rows:
        x = D(d)
        m[(x + timedelta(days=(4 - x.weekday()) % 7)).isoformat()] = v
    return sorted(m.items())


def sp_trend(by):
    out = []
    for k, name in TREND:
        try:
            rows = _fred("DTWEXBGS", "2006-01-01") if k == "dollar" else px(k)
            w = weekly(rows)
            if len(w) < 45:
                continue
            ma = [sum(v for _, v in w[i - 39:i + 1]) / 40 for i in range(39, len(w))]
            ws = w[39:]
            up = ws[-1][1] > ma[-1]
            n = 0
            for (d, v), a in zip(reversed(ws), reversed(ma)):
                if (v > a) != up:
                    break
                n += 1
            out.append({"key": k, "name": name, "up": up, "pct": round(100 * (ws[-1][1] / ma[-1] - 1), 1), "weeks": n, "as_of": rows[-1][0]})
        except Exception as e:  # noqa: BLE001
            _log(f"trend {k}", False, e)
    return {"rows": out, "up": sum(1 for r in out if r["up"]), "n": len(out)}


FX = [("eur", "Euro", False), ("gbp", "British pound", False), ("chf", "Swiss franc", True), ("sgd", "Singapore dollar", True),
      ("jpy", "Japanese yen", True), ("cny", "Chinese yuan", True)]


def sp_fx(by):
    g = px("gold")
    rows = []
    for k, name, inv in FX:
        try:
            r = px(k)
            usd = [(d, (1 / v if inv else v)) for d, v in r]  # dollars per unit of currency
            d, v = usd[-1]
            ya = at_or_before(usd, D(d) - timedelta(days=365), 7)
            gg, gy = at_or_before(g, d, 5), at_or_before(g, D(d) - timedelta(days=365), 7)
            vs_usd = 100 * (v / ya[1] - 1) if ya else None
            vs_gold = 100 * ((v / gg[1]) / (ya[1] / gy[1]) - 1) if ya and gg and gy else None
            rows.append({"key": k, "name": name, "as_of": d, "usd_per": round(v, 5), "vs_usd_1y": r2(vs_usd, 1), "vs_gold_1y": r2(vs_gold, 1)})
        except Exception as e:  # noqa: BLE001
            _log(f"fx {k}", False, e)
    gy = at_or_before(g, D(g[-1][0]) - timedelta(days=365), 7)
    rows.append({"key": "usd", "name": "US dollar", "as_of": g[-1][0], "usd_per": 1, "vs_usd_1y": 0.0,
                 "vs_gold_1y": r2(100 * (gy[1] / g[-1][1] - 1), 1) if gy else None})
    rows.append({"key": "aed", "name": "UAE dirham (pegged at 3.6725 per dollar)", "as_of": g[-1][0], "usd_per": round(1 / 3.6725, 5), "vs_usd_1y": 0.0,
                 "vs_gold_1y": rows[-1]["vs_gold_1y"]})
    return {"rows": rows}


def drawdown(rows):
    peak, pd_ = rows[0][1], rows[0][0]
    for d, v in rows:
        if v > peak:
            peak, pd_ = v, d
    d, v = rows[-1]
    return {"as_of": d, "close": v, "high": peak, "high_date": pd_, "dd": round(100 * (v / peak - 1), 2)}


def deploy_share(dd, ladder):
    share = 0
    for fall, pct in ladder:
        if -dd >= fall:
            share = pct
    return share


def sp_ladder(by, rules=None):
    from macro import RULES  # noqa: PLC0415
    out = []
    for k, name in (("spx", "S&P 500"), ("acwi", "Global stocks (ACWI ETF, price)")):
        try:
            x = drawdown(px(k))
            x.update({"key": k, "name": name, "deploy": deploy_share(x["dd"], RULES["ladder"])})
            nxt = next(((f, p) for f, p in RULES["ladder"] if -x["dd"] < f), None)
            x["next"] = None if not nxt else {"fall": nxt[0], "deploy": nxt[1], "level": round(x["high"] * (1 - nxt[0] / 100), 2)}
            out.append(x)
        except Exception as e:  # noqa: BLE001
            _log(f"ladder {k}", False, e)
    return {"rows": out, "ladder": RULES["ladder"]}


def sp_units(by):
    g = px("gold")
    rows = []
    for k, name in (("acwi", "Global stocks (ACWI, price)"), ("spx", "S&P 500 (price)"), ("btc", "Bitcoin"), ("gold", "Gold")):
        try:
            p = px(k)
            d, v = p[-1]
            gg = at_or_before(g, d, 5)
            r = {"key": k, "name": name, "as_of": d}
            for yrs in (1, 5, 10):
                a = at_or_before(p, D(d) - timedelta(days=round(365.25 * yrs)), 10)
                ga = at_or_before(g, D(d) - timedelta(days=round(365.25 * yrs)), 10)
                if a:
                    r[f"usd_{yrs}"] = r2(100 * (v / a[1] - 1), 1)
                    if ga and gg:
                        r[f"gold_{yrs}"] = r2(100 * ((v / gg[1]) / (a[1] / ga[1]) - 1), 1)
            rows.append(r)
        except Exception as e:  # noqa: BLE001
            _log(f"units {k}", False, e)
    return {"rows": rows}


# ---------------------------------------------------------------- Treasury watch
# The quarterly refunding is announced in a press release; update this after each one (dates and lines copied from the statement).
REFUNDING = {
    "last": "2026-11-04", "next": "2027-02-03",
    "url": "https://home.treasury.gov/news/press-releases/sb0678",
    "lines": [
        "Coupon and FRN auction sizes unchanged for November 2026 to January 2027.",
        "Treasury anticipates maintaining nominal coupon and FRN auction sizes for the next several quarters.",
        "Buybacks this quarter: up to $70 billion of off-the-run securities for liquidity support and up to $25 billion in the 1-month to 2-year bucket for cash management.",
        "The 7-year note becomes a quarterly new issue from March 2027.",
    ],
    "tga_peak_bn": 1025,
}
TERMS = [2, 3, 5, 7, 10, 20, 30]


def _num(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _term(s):
    """'10-Year' -> 10; reopenings such as '9-Year 10-Month' -> 10."""
    y = re.search(r"(\d+)-Year", s or "")
    m = re.search(r"(\d+)-Month", s or "")
    if not y:
        return None
    t = int(y.group(1)) + (1 if m and int(m.group(1)) > 0 else 0)
    return t if t in TERMS else None


_auc = []


def _cached_auctions():
    if not _auc:
        _auc.extend(coupon_auctions())
    return _auc


def td_auctions():
    """TreasuryDirect's auction results service: same day, while Fiscal Data's copy runs weeks behind."""
    out = []
    for typ in ("Note", "Bond"):
        rows = S.get(f"https://www.treasurydirect.gov/TA_WS/securities/auctioned?format=json&type={typ}&days=1500")
        for r in rows:
            if str(r.get("tips", "")).lower() == "yes" or str(r.get("floatingRate", "")).lower() == "yes":
                continue
            t = _term(r.get("securityTerm"))
            btc = _num(r.get("bidToCoverRatio"))
            tot = _num(r.get("competitiveAccepted")) or _num(r.get("totalAccepted"))
            if t is None or btc is None or not tot:
                continue
            ind_, dlr = _num(r.get("indirectBidderAccepted")), _num(r.get("primaryDealerAccepted"))
            out.append({"date": str(r.get("auctionDate"))[:10], "term": t, "label": r.get("securityTerm"),
                        "size_bn": r2((_num(r.get("offeringAmount")) or 0) / 1e9, 1), "btc": r2(btc, 2),
                        "indirect": r2(100 * ind_ / tot, 1) if ind_ is not None else None,
                        "dealers": r2(100 * dlr / tot, 1) if dlr is not None else None, "yield": r2(_num(r.get("highYield")), 3)})
    if not out:
        raise RuntimeError("no TreasuryDirect auctions")
    return sorted({(a["date"], a["term"]): a for a in out}.values(), key=lambda a: a["date"])


def coupon_auctions():
    """Coupon auctions from TreasuryDirect, or from Fiscal Data when TreasuryDirect fails."""
    try:
        return td_auctions()
    except Exception as e:  # noqa: BLE001
        _log("auctions from TreasuryDirect (falling back to Fiscal Data)", False, e)
    return fd_auctions()


def fd_auctions():
    rows = fd("v1/accounting/od/auctions_query", 900, sort="-auction_date",
              extra="&filter=security_type:in:(Note,Bond),auction_date:gte:" + (today() - timedelta(days=4 * 365)).isoformat())
    out = []
    for r in rows:
        if str(r.get("inflation_index_security", "")).lower() in ("yes", "y", "true"):
            continue  # TIPS have their own demand pattern
        if str(r.get("floating_rate", "")).lower() in ("yes", "y", "true"):
            continue
        t = _term(r.get("security_term"))
        btc, tot = _num(r.get("bid_to_cover_ratio")), _num(r.get("comp_accepted")) or _num(r.get("total_accepted"))
        if t is None or btc is None or not tot:
            continue
        ind_, dlr = _num(r.get("indirect_bidder_accepted")), _num(r.get("primary_dealer_accepted"))
        out.append({"date": r["auction_date"], "term": t, "label": r.get("security_term"), "size_bn": r2((_num(r.get("offering_amt")) or 0) / 1e9, 1),
                    "btc": r2(btc, 2), "indirect": r2(100 * ind_ / tot, 1) if ind_ is not None else None,
                    "dealers": r2(100 * dlr / tot, 1) if dlr is not None else None, "yield": r2(_num(r.get("high_yield")), 3)})
    if not out:
        raise RuntimeError("no coupon auctions")
    return sorted(out, key=lambda a: a["date"])


def _avg(xs):
    xs = [x for x in xs if x is not None]
    return r2(sum(xs) / len(xs), 2) if xs else None


def sp_treasury(by):
    out = {"refunding": REFUNDING}
    try:
        A = _cached_auctions()
        latest = []
        for t in TERMS:
            a = [x for x in A if x["term"] == t]
            if not a:
                continue
            cur, prev = a[-1], a[-7:-1]
            latest.append({**cur, "btc_avg": _avg([x["btc"] for x in prev]), "indirect_avg": _avg([x["indirect"] for x in prev]),
                           "dealers_avg": _avg([x["dealers"] for x in prev]), "n_prev": len(prev)})
        out["auctions"] = {"latest": latest, "recent": A[-12:][::-1]}
    except Exception as e:  # noqa: BLE001
        _log("treasury auctions", False, e)
    try:
        rows = fd("v1/accounting/od/buybacks_operations", 40, sort="-operation_date")
        ops = [{"date": r["operation_date"], "type": r.get("operation_type"), "bucket": r.get("maturity_bucket"), "sec": r.get("security_type"),
                "offered_bn": r2((_num(r.get("total_par_amt_offered")) or 0) / 1e9, 2), "accepted_bn": r2((_num(r.get("total_par_amt_accepted")) or 0) / 1e9, 2)}
               for r in rows]
        q0 = today().replace(day=1, month=3 * ((today().month - 1) // 3) + 1)  # calendar quarter start
        last_ref = D(REFUNDING["last"])
        out["buybacks"] = {"recent": ops[:8], "since_refunding_bn": r2(sum(o["accepted_bn"] or 0 for o in ops if D(o["date"]) > last_ref), 1),
                           "since": REFUNDING["last"], "quarter_start": q0.isoformat()}
    except Exception as e:  # noqa: BLE001
        _log("treasury buybacks", False, e)
    try:
        lim = debt_limit_rows()
        d, used, cap = lim[-1]
        out["debt_limit"] = {"as_of": d, "subject_tn": r2(used, 3), "limit_tn": r2(cap, 3), "headroom_tn": r2(cap - used, 3)}
    except Exception as e:  # noqa: BLE001
        _log("treasury debt limit", False, e)
    return out


def bill_share():
    rows = fd("v1/debt/mspd/mspd_table_1", 5000, extra="&filter=record_date:gte:2005-01-01,security_type_desc:in:(Marketable,Total%20Marketable)")
    bills, tot = {}, {}
    for r in rows:
        v = _num(r.get("total_mil_amt"))
        if v is None:
            continue
        if r.get("security_type_desc") == "Total Marketable":
            tot[r["record_date"]] = v
        elif r.get("security_type_desc") == "Marketable" and r.get("security_class_desc") == "Bills":
            bills[r["record_date"]] = v
    out = sorted((d, 100 * bills[d] / tot[d]) for d in bills if tot.get(d))
    if not out:
        raise RuntimeError("no bill share")
    return out


def tga():
    rows = fd("v1/accounting/dts/operating_cash_balance", 2000,
              extra="&filter=record_date:gte:2021-10-01,account_type:eq:Treasury%20General%20Account%20(TGA)%20Closing%20Balance")
    out = []
    for r in rows:
        v = _num(r.get("close_today_bal")) or _num(r.get("open_today_bal"))  # the closing row keeps its balance in the opening column since 2022
        if v is not None:
            out.append((r["record_date"], v / 1000))  # millions -> billions
    if not out:
        raise RuntimeError("no TGA balance")
    return sorted(out)


def debt_limit_rows():
    """(date, debt subject to limit $tn, statutory limit $tn) from the Daily Treasury Statement, table III-C."""
    rows = fd("v1/accounting/dts/debt_subject_to_limit", 3000, extra="&filter=record_date:gte:2025-07-01")
    by_d = {}
    for r in rows:
        v = _num(r.get("close_today_bal"))
        if v is None:
            continue
        x = by_d.setdefault(r["record_date"], {"plus": 0.0, "minus": 0.0, "limit": None})
        cat = r.get("debt_catg") or ""
        if cat == "Statutory Debt Limit":
            x["limit"] = v
        elif cat in ("Debt Held by the Public", "Intragovernmental Holdings", "Other Debt Subject to Limit"):
            x["plus"] += v
        elif cat == "Debt Not Subject to Limit":
            x["minus"] += abs(v)
    out = sorted((d, (x["plus"] - x["minus"]) / 1e6, x["limit"] / 1e6) for d, x in by_d.items() if x["limit"] and x["plus"])
    if not out:
        raise RuntimeError("no debt limit rows")
    return out


def debt_headroom():
    return [(d, cap - used) for d, used, cap in debt_limit_rows()]


def foreign_share(fred):
    return combine_q(fred("FDHBFIN", "1970-01-01"), fred("FYGFDPUN", "1970-01-01"), lambda a, b: 100 * a * 1000 / b)


def combine_q(a, b, f):
    bi = dict(b)
    return [(d, f(v, bi[d])) for d, v in a if bi.get(d)]


# ---------------------------------------------------------------- front page: cross-asset table
# key, name, source, series, how changes are shown ("pct": % change, "bp": basis points, "pts": points), range window in years
CROSS = [("spx", "S&P 500", "px", "spx", "pct", 1), ("acwi", "Global stocks (ACWI)", "px", "acwi", "pct", 1),
         ("y10", "10-year Treasury yield", "fred", "DGS10", "bp", 10), ("curve", "Yield curve (10-year minus 2-year)", "fred", "T10Y2Y", "bp", 10),
         ("real10", "Real 10-year yield", "fred", "DFII10", "bp", 10), ("hy", "High-yield spread", "fred", "BAMLH0A0HYM2", "bp", 10),
         ("dollar", "Dollar (broad index)", "fred", "DTWEXBGS", "pct", 10), ("gold", "Gold", "px", "gold", "pct", 1),
         ("btc", "Bitcoin", "px", "btc", "pct", 1), ("vix", "VIX", "fred", "VIXCLS", "pts", 10), ("oil", "Oil (WTI)", "fred", "DCOILWTICO", "pct", 10)]


def _at(rows, dates, d, tol):
    """Last row on or before date d, within tol days (rows ascending, dates = parallel list of date objects)."""
    k = bisect.bisect_right(dates, d) - 1
    if k < 0 or (d - dates[k]).days > tol:
        return None
    return rows[k]


def _chg(kind, a, b):
    if a is None or b is None:
        return None
    if kind == "pct":
        return 100 * (a / b - 1) if b else None
    return 100 * (a - b) if kind == "bp" else a - b


def move_stats(rows, kind, days=30, years=10):
    """Size of the latest change over `days` next to the same change measured each week over `years`:
    rank = share of past changes at least as big (0.05 = bigger than 95% of them); sd = their standard deviation."""
    dates = [D(d) for d, _ in rows]
    end = dates[-1]
    hist = []
    t = end
    while t >= end - timedelta(days=round(365.25 * years)):
        a = _at(rows, dates, t, 6)
        b = _at(rows, dates, t - timedelta(days=days), 8)
        x = _chg(kind, a[1], b[1]) if a and b else None
        if x is not None:
            hist.append(x)
        t -= timedelta(days=7)
    if len(hist) < 30:
        return None
    cur = hist[0]
    mu = sum(hist) / len(hist)
    sd = math.sqrt(sum((x - mu) ** 2 for x in hist) / len(hist))
    return {"rank": round(sum(1 for x in hist if abs(x) >= abs(cur)) / len(hist), 3), "sd": r2(sd, 3)}


def sp_cross(by):
    out = []
    for key, name, src, sid, kind, yrs in CROSS:
        try:
            rows = px(sid) if src == "px" else _fred(sid, "2005-01-01")
            rows = [(d, v) for d, v in rows if v is not None]
            dates = [D(d) for d, _ in rows]
            d, v = rows[-1]
            end = dates[-1]
            r = {"key": key, "name": name, "kind": kind, "as_of": d, "value": r2(v, 4), "window": yrs}
            for lab, days, tol in (("w1", 7, 4), ("m1", 30, 6), ("y1", 365, 10)):
                b = _at(rows, dates, end - timedelta(days=days), tol)
                r[lab] = r2(_chg(kind, v, b[1]) if b else None, 2)
            win = [x for dd, (_, x) in zip(dates, rows) if dd >= end - timedelta(days=round(365.25 * yrs))]
            r["lo"], r["hi"] = r2(min(win), 4), r2(max(win), 4)
            r["pctile"] = round(sum(1 for x in win if x <= v) / len(win), 3)
            r["from"] = rows[next(k for k, dd in enumerate(dates) if dd >= end - timedelta(days=round(365.25 * yrs)))][0]
            m = move_stats(rows, kind)
            if m:
                r["m1_rank"] = m["rank"]
            q = move_stats(rows, kind, days=91)
            if q:
                r["sd3m"] = q["sd"]
            r["spark"] = [[a, r2(b, 4)] for a, b in weekly([x for x, dd in zip(rows, dates) if dd >= end - timedelta(days=366)])]
            out.append(r)
        except Exception as e:  # noqa: BLE001
            _log(f"cross {key}", False, e)
    return {"rows": out}


# ---------------------------------------------------------------- stocks and bonds: do bonds still cushion a stock fall?
def stock_bond(days=126):
    """Correlation of daily S&P 500 and long Treasury (TLT) price returns (dividends left out, which barely moves a daily correlation) over the
    last `days` trading days, sampled at each month end and on the latest day."""
    a, b = dict(px("spx")), dict(px("tlt"))
    ds = sorted(set(a) & set(b))
    ra, rb, dd = [], [], []
    for p_, q in zip(ds, ds[1:]):
        ra.append(a[q] / a[p_] - 1)
        rb.append(b[q] / b[p_] - 1)
        dd.append(q)
    out = []
    for i in range(days, len(dd) + 1):
        if i < len(dd) and dd[i][:7] == dd[i - 1][:7]:
            continue  # keep month ends and the last day
        x, y = ra[i - days:i], rb[i - days:i]
        mx, my = sum(x) / days, sum(y) / days
        sxy = sum((u - mx) * (w - my) for u, w in zip(x, y))
        sxx = sum((u - mx) ** 2 for u in x)
        syy = sum((w - my) ** 2 for w in y)
        if sxx and syy:
            out.append((dd[i - 1], sxy / math.sqrt(sxx * syy)))
    return out


# ---------------------------------------------------------------- tripwires: how far each written rule is from switching
def _sd_spark(i):
    sk = [r for r in (i or {}).get("spark") or [] if r[1] is not None]
    if len(sk) < 20:
        return None
    step = 13 if i.get("freq") in ("d", "w") else 3 if i.get("freq") == "m" else 1
    ch = [sk[k][1] - sk[k - step][1] for k in range(step, len(sk))]
    if len(ch) < 10:
        return None
    mu = sum(ch) / len(ch)
    return math.sqrt(sum((x - mu) ** 2 for x in ch) / len(ch))


def tripwires(by, sp, vix):
    """One row per written threshold: the reading now, the line, and the gap in units of a typical 3-month move."""
    rows = []
    cross = {r["key"]: r for r in ((sp.get("cross") or {}).get("rows") or [])}

    def add(key, name, now, line, above, unit, sd, means, src):
        if now is None:
            return
        crossed = now >= line if above else now <= line
        gap = abs(line - now)
        rows.append({"key": key, "name": name, "now": r2(now, 3), "line": line, "above": above, "unit": unit, "crossed": crossed,
                     "gap": r2(gap, 3), "moves": r2(gap / sd, 2) if sd else None, "means": means, "src": src})

    from macro import RULES  # noqa: PLC0415
    for r in ((sp.get("ladder") or {}).get("rows") or []):
        if not r.get("next"):
            continue
        sd = (cross.get(r["key"]) or {}).get("sd3m")
        gap_pct = 100 * (1 - r["next"]["level"] / r["close"])
        rows.append({"key": "ladder_" + r["key"], "name": f"Dip rule: {r['name'].split(' (')[0]} {r['next']['fall']}% below its high",
                     "now": r2(r["dd"], 2), "line": -r["next"]["fall"], "above": False, "unit": "%", "crossed": False,
                     "gap": r2(gap_pct, 2), "moves": r2(gap_pct / sd, 2) if sd else None, "level": r["next"]["level"],
                     "means": f"Invest {r['next']['deploy']}% of the buffer.", "src": "Dip rule"})
    add("vix", "VIX at 30", vix, 30, True, "pts", (cross.get("vix") or {}).get("sd3m"), "Financial stress: our stress rule switches on.", "Stress rule")
    hy = by.get("hy") or {}
    add("hy", "High-yield spread at 6%", hy.get("value"), 6, True, "%", _sd_spark(hy), "Financial stress: our stress rule switches on.", "Stress rule")
    fsi = by.get("stlfsi") or {}
    add("stlfsi", "St. Louis Fed financial stress index at 1", fsi.get("value"), 1, True, "", _sd_spark(fsi), "Financial stress: our stress rule switches on.", "Stress rule")
    sahm = by.get("sahm") or {}
    add("sahm", "Sahm rule at 0.5", sahm.get("value"), 0.5, True, "pts", _sd_spark(sahm), "Growth label turns to recession warning.", "Growth rule")
    core = by.get("core_pce") or {}
    add("core35", "Core PCE inflation at 3.5%", core.get("value"), 3.5, True, "%", _sd_spark(core), "Regime turns to inflation crisis risk.", "Regime rule")
    add("core3", "Core PCE inflation at 3%", core.get("value"), 3.0, True, "%", _sd_spark(core),
        "Above it, a sell-off counts as an inflation sell-off and the Fed has less room to rescue, so we deploy more gradually.", "Sell-off rule")
    cpi = by.get("cpi") or {}
    add("cpi5", "CPI inflation at 5%", cpi.get("value"), 5, True, "%", _sd_spark(cpi), "Regime turns to inflation crisis risk.", "Regime rule")
    sb = by.get("stock_bond") or {}
    add("stock_bond", "Stocks and bonds moving together", sb.get("value"), 0, True, "", _sd_spark(sb),
        "Bonds stop cushioning a stock fall, which is when scarce assets matter most.", "Context, not a rule")
    rows.sort(key=lambda r: (not r["crossed"], r["moves"] if r["moves"] is not None else 99))
    return rows


SPECIALS = [("regime", sp_regime), ("fed", sp_fed), ("statement", sp_statement), ("calendar", sp_calendar), ("feeds", sp_feeds),
            ("nowcast", sp_nowcast), ("world", sp_world), ("trend", sp_trend), ("fx", sp_fx), ("ladder", sp_ladder), ("units", sp_units), ("cross", sp_cross), ("treasury", sp_treasury)]


# ---------------------------------------------------------------- quick look: labels from the written rules, then plain sentences
def v(by, k):
    x = by.get(k) or {}
    return x.get("value")


def fmt(x, n=1, unit="%"):
    return "n/a" if x is None else f"{x:.{n}f}{unit}"


def quick_look(by, sp, RULES):
    core, core3, cpi = v(by, "core_pce"), v(by, "core_pce_3m"), v(by, "cpi")
    band = next((lab for lo, hi, lab in RULES["inflation_bands"] if (lo is None or core >= lo) and (hi is None or core < hi)), None) if core is not None else None
    direction = None
    if core is not None and core3 is not None:
        direction = "rising" if core3 > core + 0.3 else "falling" if core3 < core - 0.3 else "steady"
    fed = sp.get("fed") or {}
    lr = fed.get("sep", {}).get("medians", {}).get("Federal funds rate", {}).get("now", [None] * 5) if fed else [None] * 5
    try:
        neutral_nom = float(lr[4])
    except (TypeError, ValueError, IndexError):
        neutral_nom = None
    real = v(by, "real_policy")
    stance = None
    if real is not None and neutral_nom is not None:
        n_real = neutral_nom - 2
        stance = "tight" if real > n_real + 0.5 else "loose" if real < n_real - 0.5 else "neutral"
    move = "cutting" if fed.get("cut_3m") else "hiking" if fed.get("hike_6m") else "on hold"
    sahm, pay, gdpn = v(by, "sahm"), v(by, "payrolls"), v(by, "gdpnow")
    growth = None
    if sahm is not None:
        growth = "recession warning" if sahm >= 0.5 else "slowing" if (pay is not None and pay < 50) or (gdpn is not None and gdpn < 1) else "expanding"
    fsi, hy = v(by, "stlfsi"), v(by, "hy")
    vix = None
    try:
        vix = json.load(open(os.path.join(ROOT, "site", "data", "latest.json")))["kpis"]["vix"]
    except Exception:  # noqa: BLE001
        pass
    stress = (fsi is not None and fsi > 1) or (hy is not None and hy > 6) or (vix is not None and vix >= 30)
    if (core is not None and core >= 3.5) or (cpi is not None and cpi >= 5):
        state = "Inflation crisis risk"
    elif stress:
        state = "Financial stress"
    else:
        state = "Normal times"
    lad = (sp.get("ladder") or {}).get("rows") or []
    spx = next((r for r in lad if r["key"] == "spx"), None)
    selloff = {"active": False, "label": None}
    if spx and spx["dd"] <= -10:
        if core is not None and core < 3 and stress:
            lab = "Panic"
        elif core is not None and core >= 3 and not fed.get("cut_3m"):
            lab = "Inflation sell-off"
        else:
            lab = "Ordinary correction"
        selloff = {"active": True, "label": lab}
    room = None
    if core is not None:
        room = "yes" if core < 3 else "limited"
    pieces = {"inflation": band, "inflation_dir": direction, "policy": stance, "fed_move": move, "growth": growth, "stress": stress,
              "state": state, "selloff": selloff, "rescue_room": room, "vix": vix}

    ins = []
    if core is not None:
        ins.append(f"Core PCE inflation is {fmt(core, 2)}, {fmt(core - 2, 1, ' points')} {'above' if core >= 2 else 'below'} the Fed's 2% target"
                   + (f", and it ran at {fmt(core3, 1)} annualized over the last 3 months ({direction})." if core3 is not None else "."))
    if fed.get("target") and fed["target"][0] is not None:
        t = fed["target"]
        lm = fed.get("last_move")
        s = f"The Fed's target range is {t[0]:.2f} to {t[1]:.2f}%"
        if lm:
            s += f"; its last move was a {'cut' if lm['chg'] < 0 else 'hike'} of {abs(lm['chg']) * 100:.0f} basis points on {D(lm['date']).strftime('%-d %b %Y')}"
        ins.append(s + ".")
    try:
        m = fed["sep"]["medians"]["Federal funds rate"]["now"]
        yrs = fed["sep"]["years"]
        mp = by.get("mkt_path", {}).get("value")
        s = f"Fed officials' median expects {m[0]}% at the end of {yrs[0]} and {m[1]}% at the end of {yrs[1]} (projections of {D(fed['sep']['date']).strftime('%-d %b %Y')})"
        if mp is not None:
            s += f". The 2-year Treasury yield is {abs(mp):.2f} points {'above' if mp >= 0 else 'below'} fed funds, so markets lean toward {'hikes' if mp > 0.15 else 'cuts' if mp < -0.15 else 'little change'}"
        ins.append(s + ".")
    except Exception:  # noqa: BLE001
        pass
    rt = v(by, "real_tbill")
    if rt is not None:
        ins.append(f"A 3-month Treasury bill pays {fmt(rt, 2, ' points')} {'more' if rt >= 0 else 'less'} than inflation, so cash is {'beating' if rt >= 0 else 'losing to'} prices.")
    m2, bc = v(by, "m2"), v(by, "bank_credit")
    if m2 is not None:
        ins.append(f"The money supply grew {fmt(m2)} over the past year" + (f", and bank credit {fmt(bc)}." if bc is not None else "."))
    nl = by.get("net_liq") or {}
    if nl.get("value") is not None and nl.get("spark"):
        sk = nl["spark"]
        b = next((x for x in reversed(sk) if D(x[0]) <= D(sk[-1][0]) - timedelta(days=90)), None)
        if b:
            ch = 1000 * (sk[-1][1] - b[1])
            ins.append(f"Fed net liquidity is {fmt(nl['value'], 2, ' trillion dollars')}, {'up' if ch >= 0 else 'down'} {abs(ch):.0f} billion over 3 months.")
    ir, idf = v(by, "interest_receipts"), v(by, "interest_defense")
    if ir is not None:
        ins.append(f"Interest takes {fmt(ir, 0)} of federal tax receipts" + (f" and is {idf:.2f} times defense spending." if idf is not None else "."))
    if spx:
        ins.append(f"The S&P 500 is {abs(spx['dd']):.1f}% below its high of {spx['high']:,.0f} ({D(spx['high_date']).strftime('%-d %b %Y')}). Our dip rule says {spx['deploy']}% of the buffer should be invested.")
    sg = by.get("spx_gold") or {}
    if sg.get("value") is not None and sg.get("year_ago"):
        ch = 100 * (sg["value"] / sg["year_ago"] - 1)
        ins.append(f"Priced in gold, the S&P 500 is {'up' if ch >= 0 else 'down'} {abs(ch):.0f}% over 12 months.")
    tr = sp.get("trend") or {}
    if tr.get("rows"):
        ups = [r["name"].split(" (")[0] for r in tr["rows"] if r["up"]]
        ins.append(f"{tr['up']} of {tr['n']} asset classes are above their 40-week average" + (f": {', '.join(ups)}." if ups else "."))
    wr = sp.get("world") or {}
    if wr.get("rows"):
        ins.append(f"Of {len(wr['rows'])} major central banks, {wr['cutting']} cut rates over the past year, {wr['hiking']} raised them and {wr['holding']} held.")

    head = f"{state}. Inflation is {(band or 'n/a').lower()}" + (f" and {direction}" if direction else "") + \
           f", the Fed is {move}" + (f" with policy {stance}" if stance else "") + (f", and growth is {growth}" if growth else "") + "."
    if selloff["active"]:
        head += f" Stocks are in a sell-off: {selloff['label'].lower()}."
    return {"headline": head, "pieces": pieces, "insights": ins}
