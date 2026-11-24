"""Builds today's raw.json for the engine from free APIs. Same fields and formulas as the dashboard's
daily task. A source that fails, or a value outside its sanity range, is carried forward from the
previous raw.json and listed in _carried / _failed_checks. Nothing is ever estimated."""
import copy
import json
import math
import sys
import traceback
from datetime import datetime, timedelta, timezone

from pathlib import Path

import features as F
import sources as S

TODAY = (datetime.now(timezone.utc) + timedelta(hours=4)).date().isoformat()  # Asia/Dubai


STATE = Path(__file__).resolve().parent.parent / "state"


def us_closed(d):
    """True once the US cash session for date d (YYYY-MM-DD) has closed, so a same-day bar is final."""
    from zoneinfo import ZoneInfo
    now = datetime.now(ZoneInfo("America/New_York"))
    return d < now.date().isoformat() or (d == now.date().isoformat() and (now.hour, now.minute) >= (16, 20))


def fmp_merge(rows, symbol, b, label):
    """Adds FMP's official closes (finished sessions only) on top of rows; newer source wins per date."""
    if not S.fmp_key() or not rows:
        return rows, False
    start = (datetime.fromisoformat(rows[-1][0]) - timedelta(days=20)).date().isoformat()
    try:
        tail = [(d, v) for d, v in S.fmp_eod(symbol, start) if us_closed(d)]
    except Exception as e:  # noqa: BLE001
        b.log.append({"step": f"FMP {label} unavailable: {str(e)[:120]}", "ok": False})
        return rows, False
    m = dict(rows)
    m.update(tail)
    return sorted(m.items()), bool(tail) and tail[-1][0] > rows[-1][0]


class Builder:
    def __init__(self, prev):
        self.prev = prev or {}
        self.raw = {"date": TODAY, "btc": {}, "gold": {}, "spx": {}, "macro": {}, "themes": {}, "watch": {}}
        self.carried, self.failed, self.log = [], [], []

    def carry(self, sec, keys, flag):
        p = self.prev.get(sec, {})
        for k in keys:
            if k in p and k not in self.raw[sec]:
                self.raw[sec][k] = copy.deepcopy(p[k])
        if flag not in self.carried:
            self.carried.append(flag)

    def step(self, name, fn, sec=None, keys=(), flag=None):
        try:
            fn()
            self.log.append({"step": name, "ok": True})
        except Exception as e:  # noqa: BLE001
            self.log.append({"step": name, "ok": False, "error": f"{type(e).__name__}: {e}"[:300]})
            traceback.print_exc(file=sys.stderr)
            if sec:
                self.carry(sec, keys, flag or f"{sec}.as_of")

    def check(self, sec, key, lo, hi, flag=None):
        v = self.raw[sec].get(key)
        if v is None:
            return
        if not (isinstance(v, (int, float)) and math.isfinite(v) and lo <= v <= hi):
            self.raw[sec].pop(key, None)
            p = self.prev.get(sec, {})
            if key in p:
                self.raw[sec][key] = p[key]
            f = flag or f"{sec}.{key}"
            if f not in self.failed:
                self.failed.append(f)

    def near_prev(self, sec, key, tol):
        v, p = self.raw[sec].get(key), self.prev.get(sec, {}).get(key)
        if v is not None and p:
            if abs(v / p - 1) > tol:
                self.failed.append(f"{sec}.{key} moved {100 * (v / p - 1):+.0f}% vs last run (kept, check)")


def build(prev):
    b = Builder(prev)
    R = b.raw
    st = {}

    # ---------------- S&P 500 ----------------
    def spx():
        # Full history from Yahoo; if Yahoo refuses (it rate-limits cloud runners), extend the stored
        # history with FRED's official S&P 500 closes. Never estimate a close.
        hist_path = STATE / "spx_daily.json"
        stored = json.loads(hist_path.read_text()) if hist_path.exists() else []
        try:
            rows = S.yahoo_daily("^GSPC", -700000000)
            src = "Yahoo ^GSPC"
        except Exception as e:  # noqa: BLE001
            if len(stored) < 15000:
                raise
            last = stored[-1][0]
            start = (datetime.fromisoformat(last) - timedelta(days=20)).date().isoformat()
            tail = [(d, v) for d, v in S.fred("SP500", start) if v is not None]
            if not tail:
                raise RuntimeError(f"Yahoo failed ({e}) and FRED SP500 returned nothing")
            m = {d: v for d, v in stored}
            for d, v in tail:
                m[d] = v
            rows = sorted(m.items())
            src = "FRED SP500 (Yahoo unavailable)"
            b.log.append({"step": "S&P 500 fallback: FRED SP500 closes (Yahoo refused: " + str(e)[:100] + ")", "ok": True})
        rows, newer = fmp_merge(rows, "^GSPC", b, "S&P 500")
        if newer:
            src += " + FMP latest close"
        hist_path.write_text(json.dumps([[d, round(c, 4)] for d, c in rows], separators=(",", ":")))
        st["spx_rows"] = rows
        R["spx"]["px_src"] = src
        a = F.analyse(rows, "1950-01-01")
        s = R["spx"]
        s.update({k: a[k] for k in ("rsi_w", "dd_ath", "trend_state", "ma40w", "close_w", "os_active", "vol26", "analog")})
        s["as_of"] = rows[-1][0]
        s["price"] = round(rows[-1][1], 2)
        s["dma200"] = round(sum(c for _, c in rows[-200:]) / 200, 2)
        s["closes"] = [[d, round(c, 2)] for d, c in rows[-760:]]
    b.step("S&P 500 daily (Yahoo ^GSPC)", spx, "spx", ["as_of", "price", "dma200", "rsi_w", "dd_ath", "trend_state", "ma40w", "close_w", "os_active", "vol26", "analog"], "spx.as_of")

    def vix():
        # FRED posts VIX a day late; Cboe's history file is often not updated by the morning run.
        # FMP (when FMP_API_KEY is set) has the official close the same evening. Merge, newest source wins per date.
        def merged(fred_id, cboe_id, start):
            m = {d: x for d, x in S.fred(fred_id, start) if x is not None}
            try:
                for d, x in S.cboe_history(cboe_id):
                    if d >= start:
                        m[d] = x
            except Exception as e:  # noqa: BLE001
                b.log.append({"step": f"Cboe {cboe_id} unavailable, FRED only: {str(e)[:100]}", "ok": False})
            return sorted(m.items())
        v, _ = fmp_merge(merged("VIXCLS", "VIX", "2019-01-01"), "^VIX", b, "VIX")
        v3 = merged("VXVCLS", "VIX3M", "2025-01-01")
        lv, l3 = v[-1], v3[-1]
        st["vix_rows"] = v
        R["spx"]["vix_y"] = lv[1]
        R["spx"]["vix"] = lv[1]
        R["spx"]["vix_as_of"] = lv[0]
        if lv[0] == l3[0]:
            R["spx"]["vix3m"] = l3[1]
        else:
            b.failed.append(f"spx.vix3m (VIX {lv[0]} vs VIX3M {l3[0]})")
    b.step("VIX and VIX3M (Cboe, FRED)", vix, "spx", ["vix", "vix_y", "vix3m"], "spx.vix_y")

    def vrp():
        if "spx_rows" not in st or "vix_rows" not in st:
            raise RuntimeError("needs S&P and VIX")
        r = F.vrp([x for x in st["spx_rows"] if x[0] >= "2019-06-01"], st["vix_rows"])
        if r["weeks"] < 120:
            raise RuntimeError("fewer than 120 weeks")
        R["spx"].update({"vrp": r["vrp"], "vrp_p80": r["vrp_p80"], "rv22": r["rv22"]})
    b.step("Variance risk premium", vrp, "spx", ["vrp", "vrp_p80", "rv22"], "spx.vrp")

    def skew():
        try:
            rows = S.yahoo_daily("^SKEW", 1700000000)
        except Exception:  # noqa: BLE001
            rows = S.cboe_history("SKEW")
        R["spx"]["skew"] = round(rows[-1][1], 2)
    b.step("SKEW (Yahoo)", skew, "spx", ["skew"], "spx.skew")

    def cot_spx():
        c = F.cot_stats(S.cftc("13874A"))
        if c["weeks"] < 150:
            raise RuntimeError("short COT history")
        R["spx"].update({"cot_z": c["z"], "cot_net_pct": c["pct"], "cot_as_of": c["as_of"]})
    b.step("S&P futures positioning (CFTC 13874A)", cot_spx, "spx", ["cot_z", "cot_net_pct", "cot_as_of"], "spx.cot_as_of")

    def fred_spx():
        yr = (datetime.now(timezone.utc).date() - timedelta(days=365)).isoformat()
        curve = S.fred("T10Y3M", "2024-01-01")
        baa = S.fred("BAA10Y", "2025-01-01")
        hy = S.fred("BAMLH0A0HYM2", "2024-06-01")
        un = S.fred("UNRATE", "2024-01-01")
        lc, lb, lh = F.last_obs(curve), F.last_obs(baa), F.last_obs(hy)
        R["spx"].update({"curve": lc[1], "curve_min12m": F.min_since(curve, yr), "curve_as_of": lc[0], "baa": lb[1], "baa_as_of": lb[0],
                         "hy": lh[1], "hy_min12m": F.min_since(hy, yr), "hy_as_of": lh[0]})
        U = F.Monthly(un, "UNRATE")
        ul = U.last
        vals = [U.at(F._back(ul, k)) for k in range(12)]
        R["spx"]["un_rise"] = round(U.m[ul] - min(x for x in vals if x is not None), 2)
        R["spx"]["un_as_of"] = ul + "-01"
        st.setdefault("filled", []).extend(U.filled)
    b.step("Curve, credit, unemployment (FRED)", fred_spx, "spx", ["curve", "curve_min12m", "curve_as_of", "baa", "baa_as_of", "hy", "hy_min12m", "hy_as_of", "un_rise", "un_as_of"], "spx.curve_as_of")

    # ---------------- macro ----------------
    def macro():
        yr = (datetime.now(timezone.utc).date() - timedelta(days=365)).isoformat()
        m = R["macro"]
        ry = S.fred("DFII10", "2024-06-01")
        lr = F.last_obs(ry)
        m.update({"ry10": lr[1], "ry10_min12m": F.min_since(ry, yr), "ry_as_of": lr[0]})
        cpi = F.Monthly(S.fred("CPIAUCNS", "2023-01-01"), "CPI")
        m.update({"cpi_yoy": cpi.yoy(0), "cpi_yoy_3m": cpi.yoy(3), "cpi_as_of": cpi.last + "-01"})
        ff = F.Monthly(S.fred("FEDFUNDS", "2024-01-01"), "FEDFUNDS")
        m.update({"ff_now": ff.m[ff.last], "ff_6m_ago": ff.at(F._back(ff.last, 6)), "ff_as_of": ff.last + "-01"})
        oil = F.Monthly(S.fred("WTISPLC", "2024-01-01"), "OIL")
        m.update({"oil_yoy": oil.yoy(0), "oil_as_of": oil.last + "-01"})
        per = F.Monthly(S.fred("PERMIT", "2024-01-01"), "PERMIT")
        m.update({"permits_yoy": per.yoy(0), "permits_as_of": per.last + "-01"})
        for key, sid in (("be10", "T10YIE"), ("y2", "DGS2"), ("dff", "DFF")):
            m[key] = F.last_obs(S.fred(sid, "2026-01-01"))[1]
        for k in ("cpi_yoy", "cpi_yoy_3m", "oil_yoy", "permits_yoy", "ff_6m_ago"):
            if m.get(k) is None:
                m.pop(k, None)
                b.carry("macro", [k], f"macro.{k}")
        st.setdefault("filled", []).extend(cpi.filled + ff.filled + oil.filled + per.filled)
    b.step("Macro (FRED)", macro, "macro", ["ry10", "ry10_min12m", "ry_as_of", "cpi_yoy", "cpi_yoy_3m", "cpi_as_of", "ff_now", "ff_6m_ago", "ff_as_of", "oil_yoy", "oil_as_of", "permits_yoy", "permits_as_of", "be10", "y2", "dff"], "macro.cpi_as_of")

    def ebp():
        last, six = S.ebp()
        R["macro"].update({"ebp": float(last[2]), "ebp_6m": float(six[2]), "ebp_prob": float(last[3]), "ebp_as_of": last[0]})
    b.step("Excess bond premium (Federal Reserve)", ebp, "macro", ["ebp", "ebp_6m", "ebp_prob", "ebp_as_of"], "macro.ebp_as_of")

    # ---------------- gold (spot) ----------------
    def gold():
        a = S.twelvedata("XAU/USD", 5000)
        first = a[0][0]
        b2 = S.twelvedata("XAU/USD", 5000, end_date=first)
        rows = sorted({d: c for d, c in b2 + a}.items())
        rows = [(d, c) for d, c in rows if datetime.fromisoformat(d).weekday() < 5]
        st["gold_rows"] = rows
        g = R["gold"]
        an = F.analyse([r for r in rows if r[0] >= "2000-01-01"], "2001-01-01")
        g.update({k: an[k] for k in ("rsi_w", "dd_ath", "trend_state", "ma40w", "close_w", "os_active", "vol26", "analog")})
        g["as_of"] = rows[-1][0]
        g["price"] = round(rows[-1][1], 2)
        g["dma200"] = round(sum(c for _, c in rows[-200:]) / 200, 2)
    b.step("Gold spot (Twelve Data XAU/USD)", gold, "gold", ["as_of", "price", "dma200", "rsi_w", "dd_ath", "trend_state", "ma40w", "close_w", "os_active", "vol26", "analog"], "gold.as_of")

    def silver():
        rows = [(d, c) for d, c in S.twelvedata("XAG/USD", 800) if datetime.fromisoformat(d).weekday() < 5]
        st["silver_rows"] = rows
        if "gold_rows" in st:
            gd = dict(st["gold_rows"])
            d = rows[-1][0]
            if d in gd:
                v = round(gd[d] / rows[-1][1], 2)
                R["gold"].update({"gsr": v, "gsr_spot": v, "gsr_src": "Twelve Data (XAU/USD, XAG/USD spot)"})
            else:
                b.failed.append("gold.gsr (gold and silver dates differ)")
    b.step("Silver spot (Twelve Data XAG/USD)", silver, "gold", ["gsr", "gsr_spot", "gsr_src"], "gold.gsr")

    def gold_macro():
        try:
            dx = S.yahoo_daily("DX-Y.NYB", 1500000000)
        except Exception:  # noqa: BLE001
            dx = [(d, v) for d, v in S.fred("DTWEXBGS", "2018-01-01") if v is not None]
            b.log.append({"step": "Dollar index fallback: FRED broad dollar index (DTWEXBGS)", "ok": True})
        R["gold"].update(F.gold_macro(st["gold_rows"], dx))
    b.step("Gold regime and dollar", gold_macro, "gold", ["bear_regime", "disl", "dxy_52w", "ratio10m"], "gold.disl")

    def cot_gold():
        c = F.cot_stats(S.cftc("088691"))
        R["gold"].update({"cot_net": c["net"], "cot_as_of": c["as_of"]})
        if c["weeks"] >= 150:
            R["gold"]["cot_z"] = c["z"]
    b.step("Gold positioning (CFTC 088691)", cot_gold, "gold", ["cot_net", "cot_z", "cot_as_of"], "gold.cot_as_of")
    b.carry("gold", ["cb_tonnes_q", "cb_quarter"], "gold.cb_quarter")

    # ---------------- Bitcoin ----------------
    def btc_weekly():
        try:
            rows = S.yahoo_daily("BTC-USD", 1400000000)
        except Exception:  # noqa: BLE001
            cm = S.coinmetrics("btc", ["PriceUSD"], "2014-09-01")
            rows = [(r["time"][:10], float(r["PriceUSD"])) for r in cm if r.get("PriceUSD")]
        a = F.analyse(rows, "2015-01-01")
        R["btc"].update({k: a[k] for k in ("rsi_w", "dd_ath", "trend_state", "ma40w", "close_w", "os_active", "vol26", "analog")})
    b.step("Bitcoin weekly (Yahoo BTC-USD)", btc_weekly, "btc", ["rsi_w", "dd_ath", "trend_state", "ma40w", "close_w", "os_active", "vol26", "analog"], "btc.rsi_w")

    def btc_chain():
        cm = S.coinmetrics("btc", ["PriceUSD", "IssTotUSD", "CapMVRVCur", "CapRealUSD", "SplyCur", "HashRate"], "2010-07-18")
        rows = [{"d": r["time"][:10], "price": float(r["PriceUSD"]), "iss": float(r["IssTotUSD"]) if r.get("IssTotUSD") else None,
                 "mvrv": float(r["CapMVRVCur"]) if r.get("CapMVRVCur") else None, "capreal": float(r["CapRealUSD"]) if r.get("CapRealUSD") else None,
                 "sply": float(r["SplyCur"]) if r.get("SplyCur") else None, "hr": float(r["HashRate"]) if r.get("HashRate") else None}
                for r in cm if r.get("PriceUSD")]
        while rows and (rows[-1]["mvrv"] is None or rows[-1]["hr"] is None):
            rows.pop()
        oc = F.btc_onchain(rows)
        oc["halving_days"] = (datetime.fromisoformat(TODAY) - datetime(2024, 4, 20)).days
        R["btc"].update(oc)
        R["btc"]["chain_src"] = "Coin Metrics"
        for m in getattr(S.coinmetrics, "missing", []):
            b.log.append({"step": "Coin Metrics refused " + m[:160], "ok": False})
        # Checkonchain hash ribbon, which the live dashboard used; Coin Metrics stays the fallback
        try:
            t = S.checkonchain("mining/hashribbons/hashribbons_dark.html")
            x30, y30 = t["HR 30D-SMA"]
            x60, y60 = t["HR 60D-SMA"]
            m60 = {str(d)[:10]: v for d, v in zip(x60, y60) if v is not None}
            pairs = [(str(d)[:10], v, m60.get(str(d)[:10])) for d, v in zip(x30, y30) if v is not None and m60.get(str(d)[:10]) is not None]
            last_below = max((i for i, p in enumerate(pairs) if p[1] < p[2]), default=None)
            n = len(pairs) - 1
            gap = (datetime.fromisoformat(pairs[n][0]) - datetime.fromisoformat(pairs[last_below][0])).days if last_below is not None else None
            if pairs[n][1] < pairs[n][2]:
                hs, hd = "capitulation", None
            elif gap is not None and gap <= 365:
                hs, hd = "recovered", gap
            else:
                hs, hd = "none", None
            if (hs, hd) != (R["btc"]["hr_state"], R["btc"]["hr_days_since_recovery"]):
                b.log.append({"step": f"Hash ribbon: Checkonchain {hs}/{hd} vs Coin Metrics {R['btc']['hr_state']}/{R['btc']['hr_days_since_recovery']} (Checkonchain used)", "ok": True})
            R["btc"]["hr_state"], R["btc"]["hr_days_since_recovery"] = hs, hd
            R["btc"]["hr_src"] = "Checkonchain"
        except Exception as e:  # noqa: BLE001
            b.log.append({"step": f"Checkonchain hash ribbon unavailable, Coin Metrics used: {e}"[:200], "ok": False})
            R["btc"]["hr_src"] = "Coin Metrics"
    b.step("Bitcoin on-chain (Coin Metrics)", btc_chain, "btc", ["as_of", "price", "wma200", "dma200", "pi_ratio", "mvrv", "puell", "realized_price", "hr_state", "hr_days_since_recovery", "halving_days"], "btc.as_of")

    def fng():
        v, d = S.fear_greed()
        R["btc"].update({"fng": v, "fng_as_of": d})
    b.step("Fear & Greed (alternative.me)", fng, "btc", ["fng", "fng_as_of"], "btc.fng_as_of")

    # ---------------- megatrend funds and watch ----------------
    def fund(sym):
        try:
            return S.yahoo_daily(sym, 1450000000, adjusted=True)
        except Exception:  # noqa: BLE001
            return S.twelvedata(sym, 2600)

    def themes():
        o = {s: F.weekly_fund(fund(s)) for s in ("KOID", "URNM", "QTUM", "XBI", "SOXX", "URA")}
        st["fund_daily"] = {}
        T = R["themes"]
        T["as_of"] = max(v["as_of"] for v in o.values())
        for key, show, test in (("robotics", "KOID", "SOXX"), ("nuclear", "URNM", "URA"), ("quantum", "QTUM", "QTUM"), ("biotech", "XBI", "XBI")):
            s, t = o[show], o[test]
            T[key] = {"as_of": s["as_of"], "show": show, "show_price": s["price"], "show_ma40": s["ma40"], "show_dd": s["dd2y"], "rsi_w": t["rsi_w"], "dd2y": t["dd2y"]}
    b.step("Megatrend funds (Yahoo)", themes, "themes", ["as_of", "robotics", "nuclear", "quantum", "biotech"], "themes.as_of")

    def watch():
        spy = [r for r in fund("SPY") if r[0] >= "2023-06-01"]
        soxx = [r for r in fund("SOXX") if r[0] >= "2023-06-01"]
        sil = st.get("silver_rows")
        if not sil:
            raise RuntimeError("needs silver")
        R["watch"].update(F.watch_stats(spy, soxx, sil))
        R["watch"]["as_of"] = TODAY
    b.step("Watch signals", watch, "watch", ["as_of", "spy_dd52", "soxx_rel_vs13hi", "soxx_spy_26", "silver_26"], "watch.as_of")

    # ---------------- checks (same ranges as the dashboard's daily task) ----------------
    for sec, key, lo, hi in [("btc", "mvrv", .5, 5), ("btc", "puell", .2, 6), ("btc", "pi_ratio", .2, 1.5), ("btc", "rsi_w", 0, 100), ("btc", "dd_ath", -1, 0),
                             ("gold", "rsi_w", 0, 100), ("gold", "dd_ath", -1, 0), ("gold", "disl", .5, 1.6), ("gold", "ratio10m", .5, 1.6), ("gold", "gsr", 30, 150),
                             ("gold", "dxy_52w", -.3, .3), ("gold", "cot_z", -5, 5), ("spx", "rsi_w", 0, 100), ("spx", "dd_ath", -1, 0), ("spx", "vix_y", 9, 90),
                             ("spx", "vix3m", 9, 90), ("spx", "vrp", -3000, 5000), ("spx", "vrp_p80", 0, 3000), ("spx", "rv22", 3, 150), ("spx", "cot_z", -5, 5),
                             ("spx", "baa", .5, 8), ("spx", "curve", -5, 5), ("spx", "hy", 2, 20), ("spx", "un_rise", 0, 12), ("macro", "cpi_yoy", -.05, .2),
                             ("macro", "oil_yoy", -.8, 3), ("macro", "permits_yoy", -.6, 1), ("macro", "be10", 0, 6), ("macro", "y2", 0, 15), ("macro", "dff", 0, 15),
                             ("macro", "ebp", -2, 5), ("spx", "vol26", .02, 3), ("gold", "vol26", .02, 3), ("btc", "vol26", .02, 3)]:
        b.check(sec, key, lo, hi)
    if R["spx"].get("vix_as_of") and R["spx"].get("as_of") and R["spx"]["vix_as_of"] < R["spx"]["as_of"]:
        b.failed.append(f"spx.vix stale (VIX {R['spx']['vix_as_of']} vs S&P {R['spx']['as_of']})")
    for sec, key, tol in (("btc", "price", .15), ("gold", "price", .15), ("spx", "price", .15)):
        b.near_prev(sec, key, tol)
    if R["spx"].get("vix_y") and R["spx"].get("vix3m") and not (.6 <= R["spx"]["vix_y"] / R["spx"]["vix3m"] <= 1.6):
        b.failed.append("spx.vix3m ratio out of range")
    if "closes" in R["spx"] and not F.spx_daily_ok(R["spx"]["closes"]):
        R["spx"].pop("closes")
        b.failed.append("spx.closes")
    R["_carried"], R["_failed_checks"] = b.carried, b.failed
    if st.get("filled"):
        R["_filled"] = sorted(set(st["filled"]))
    return R, b.log


QUOTES = {"spx": ("fmp", "^GSPC"), "gold": ("td", "XAU/USD"), "btc": ("td", "BTC/USD"), "robotics": ("td", "KOID"),
          "nuclear": ("td", "URNM"), "quantum": ("td", "QTUM"), "biotech": ("td", "XBI")}


def quotes():
    """Display only, never an engine input: the latest price with the source's own 1-day change and date."""
    out, log = {}, []
    for key, (src, sym) in QUOTES.items():
        try:
            if src == "fmp":
                if not S.fmp_key():
                    raise RuntimeError("FMP_API_KEY not set")
                out[key] = S.fmp_quote(sym)
            else:
                out[key] = S.twelvedata_quote(sym)
            out[key]["sym"] = sym
        except Exception as e:  # noqa: BLE001
            log.append({"step": f"Latest quote {sym} unavailable: {str(e)[:120]}", "ok": False})
    log.append({"step": f"Latest quotes ({len(out)} of {len(QUOTES)})", "ok": len(out) == len(QUOTES)})
    return out, log


if __name__ == "__main__":
    prev = json.load(open(sys.argv[1])) if len(sys.argv) > 1 else {}
    raw, log = build(prev)
    json.dump(raw, open(sys.argv[2] if len(sys.argv) > 2 else "raw.json", "w"))
    print(json.dumps(log, indent=1))
