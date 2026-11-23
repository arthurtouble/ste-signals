import re
"""v12 (2026-11-23): round 6 method upgrade (270-test correction, pooled cross-market test, walk-forward test of the cash-in rule).
v11 (2026-11-23): round 5 + gold retest (pre-registered). Gold/silver ratio Edge -> Weak; gold odds table rebuilt on spot
since 1982 and switched to the count (fixed v9 rule); S&P RSI thrust (bottom, Weak) and curve-inverted-in-past-year (top, Weak)
added outside the count; S&P cash-in step waits for a follow-through day or a 10% rebound inside a correction.

Compute top/bottom signal rows (signal set v8 = frozen v7 + pre-registered additions, 2026-11-18).

Usage: python3 compute_signals.py raw.json out_dir [previous_signals.json]
Writes out_dir/signals.json (rows + this code + inputs), out_dir/history_row.json
(one wide row for the daily history) and out_dir/changes.json (status changes
versus the previous signals file, for the change log).

v8: signal set frozen. Additions only through pre-registered single tests:
variance risk premium (passed, added; not in the count, which was measured
without it); excess bond premium (failed, context only). Odds are shrunk
toward the base rate by episode count, with 80% ranges. Adds valuation
anchors (CAPE expected return; gold real price; Bitcoin cost basis), a
"what's priced in" block and a one-page view per asset.
v7: independent audit. Every signal re-checked with a second, stricter test
(one vote per episode, t-test across episodes, with and without the best
episode) and stricter publication lags. Demoted to context for failing it:
oil shock, permits, gold Fed-hiking, gold real fed funds. Demoted Edge -> Weak:
futures positioning, unemployment spike, CPI. Bitcoin's long-term-holder and
late-cycle signals were on in the same weeks as the 200-week signal (92 of 97
weeks), so they are no longer counted as separate confirmation.
v6: full audit. Headline is now CONFLUENCE: how many tested signals are on at
once, with the historical odds for that count (see CONF). Trigger changes after
re-testing: VIX 30, weekly RSI 30, positioning z -1.5. New: unemployment spike
(S&P bottom), oil +60% y/y and permits -15% y/y (S&P top), Fed hiking and flat
curve (gold bullish), real fed funds >= 3% (gold top), hash-ribbon stress and
late-cycle window (BTC bottom), Pi-cycle ratio and the 70-82 week halving
window (BTC top). Dropped to context after failing the all-weeks test on longer
history: Baa spread, curve re-steepening, gold dollar rally.
v5: adds the rotation test (every in-signal week, overlap-robust) and
history-adjusted grading for Bitcoin (must beat its own halving cycle's
average in every cycle it fired in). New: BTC Mayer Multiple and Puell tops,
BTC 200-week band and LTH-MVRV bottoms, gold/silver ratio and inverted curve
for gold, gold 10-month trend regime. Edge (history-adjusted) weighs the same
as Edge.
v4: every signal was re-tested against the asset's own base rate with
random-entry p-values and a first-half / second-half split (see the evidence
dataset). Weights follow the grade: Edge 3, Weak 1.5, Insufficient 1.
Signals graded "No edge" are shown as context only. Scores measure how close
the tested signals are to firing; they are not probabilities (walk-forward
models built from these signals did not beat the base rate).
"""
import json, sys, os

def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

WEIGHTS = {"Edge": 3.0, "Edge (history-adjusted)": 3.0, "Weak": 1.5, "Watch": 1.0, "Insufficient": 0.5}

# Base rates and horizons used in the odds rows (from the evidence dataset).
BASE = {
    "BTC": {"h": "52 weeks", "hit": 0.71, "med": 86, "since": "2011", "skill": "+0.01 (52 wk), -0.10 (13 wk)"},
    "Gold": {"h": "26 weeks", "hit": 0.575, "med": 2, "since": "1982 (spot)", "skill": "-0.13 (26 wk), -0.10 (13 wk)"},
    "S&P 500": {"h": "26 weeks", "hit": 0.74, "med": 6, "since": "1990", "skill": "-0.05 (13 wk), -0.32 (52 wk)"},
}

def hash_ribbon_progress(state, days_since_recovery):
    if state == "capitulation":
        return 0.5
    if days_since_recovery is None:
        return 0.0
    if days_since_recovery <= 60:
        return 1.0
    if days_since_recovery <= 120:
        return 0.5
    return 0.0

def halving_progress(days):
    if days <= 600:
        return clamp((days - 400) / 125.0)
    return clamp(1 - (days - 600) / 100.0)

def build(raw):
    rows = []
    def add(asset, side, sid, name, grade, value, value_text, trigger, progress,
            source, as_of, note="", horizon=""):
        if value is None:
            return
        scored = side in ("bottom", "top") and progress is not None and grade in WEIGHTS
        fired = progress >= 0.999 if progress is not None else False
        if side == "regime":
            status = "uptrend" if value >= 1 else "downtrend"
        elif side == "confirm":
            status = "fired" if fired else "not yet"
        elif not scored:
            status = "context"
        else:
            status = "fired" if fired else "near" if progress >= 0.6 else "not yet"
        rows.append({
            "asset": asset, "side": side, "signal_id": sid, "signal": name,
            "confidence": grade, "horizon": horizon,
            "weight": WEIGHTS.get(grade, 0.0) if scored else 0.0,
            "value": round(value, 4) if isinstance(value, float) else value,
            "value_text": value_text, "trigger": trigger,
            "progress": None if (progress is None or side not in ("bottom", "top", "confirm")) else round(progress, 3),
            "status": status, "source": source, "as_of": as_of, "note": note,
        })
    r = raw
    # ---------- Bitcoin (all graded Insufficient: only 4-5 independent cycles) ----------
    b = r.get("btc", {})
    if "mvrv" in b:
        add("BTC", "bottom", "btc_mvrv", "MVRV (price vs realized price)", "Insufficient", b["mvrv"],
            f"{b['mvrv']:.2f}", "below 1.00", clamp((1.8 - b["mvrv"]) / 0.8),
            "Checkonchain", b.get("as_of"), "4 of 5 first touches were higher a year later vs a 71% base; too few cycles to test.", "52 weeks")
    if "puell" in b:
        add("BTC", "bottom", "btc_puell", "Puell Multiple (miner revenue)", "Insufficient", b["puell"],
            f"{b['puell']:.2f}", "below 0.50", clamp((1.2 - b["puell"]) / 0.7),
            "Checkonchain", b.get("as_of"), "4 of 5 episodes higher a year later vs a 71% base.", "52 weeks")
    if "price" in b and "wma200" in b:
        ratio = b["price"] / b["wma200"]
        add("BTC", "bottom", "btc_200wma", "Price near 200-week average", "Edge (history-adjusted)", ratio,
            f"{ratio:.2f}x (200WMA ${b['wma200']:,.0f})", "1.10x or lower", clamp((1.6 - ratio) / 0.5),
            "Checkonchain price; 200WMA computed", b.get("as_of"), "Higher a year later in every case, 3 of 3 cycles (all-weeks p 0.03).", "52 weeks")
    if "lth_mvrv" in b:
        add("BTC", "bottom", "btc_lth", "Long-term holders near cost (LTH-MVRV)", "Weak", float(b["lth_mvrv"]),
            f"{b['lth_mvrv']:.2f}", "1.50 or lower", clamp((2.5 - b["lth_mvrv"]) / 1.0), "Checkonchain", b.get("as_of"),
            "93% higher a year later vs 69% (p 0.02), but 2 of 3 cycles.", "52 weeks")
    if "rsi_w" in b:
        add("BTC", "bottom", "btc_rsiw", "Weekly RSI(14)", "Insufficient", float(b["rsi_w"]),
            f"{b['rsi_w']:.1f}", "below 30", clamp((50 - b["rsi_w"]) / 20), "Yahoo Finance daily closes", b.get("as_of"),
            "Fired Jan 2015, Dec 2018, Jun 2022, Feb 2026; 4 of 4 higher a year later vs a 72% base.", "52 weeks")
    if "halving_days" in b:
        add("BTC", "top", "btc_halving", "Days since halving", "Insufficient", float(b["halving_days"]),
            f"{b['halving_days']} days", "525-546 days", halving_progress(b["halving_days"]),
            "Calendar (halving 2024-04-20)", b.get("as_of"), "Three cycles; not testable.", "-")
    mayer = b.get("mayer") or (b["price"] / b["dma200"] if "price" in b and "dma200" in b else None)
    if mayer:
        add("BTC", "top", "btc_mayer", "Mayer Multiple (price / 200-day average)", "Edge (history-adjusted)", float(mayer),
            f"{mayer:.2f}", "2.4 or higher", clamp((mayer - 1.2) / 1.2), "Checkonchain / FMP", b.get("as_of"),
            "Worse than its cycle's average in all 4 cycles it fired in (52-wk p 0.02).", "52 weeks")
    if "puell" in b:
        add("BTC", "top", "btc_puell_top", "Puell Multiple high", "Edge (history-adjusted)", b["puell"],
            f"{b['puell']:.2f}", "3.0 or higher", clamp((b["puell"] - 1.0) / 2.0), "Checkonchain", b.get("as_of"),
            "4 of 4 cycles (52-wk p 0.02).", "52 weeks")
    if "mvrv" in b:
        add("BTC", "top", "btc_mvrv_top", "MVRV high", "Weak", b["mvrv"], f"{b['mvrv']:.2f}", "3.0 or higher",
            clamp((b["mvrv"] - 1.5) / 1.5), "Checkonchain", b.get("as_of"), "4 of 4 cycles at 52 weeks, p 0.10.", "52 weeks")
    if "price" in b and "dma200" in b:
        ratio = b["price"] / b["dma200"]
        add("BTC", "regime", "btc_trend", "Price vs 200-day average", "Regime", ratio,
            f"{(ratio-1)*100:+.1f}% vs 200-day average", "above the average = uptrend", None, "FMP", b.get("as_of"))
    if "dd_ath" in b:
        add("BTC", "context", "btc_dd", "Drawdown from all-time high", "Context", float(b["dd_ath"]),
            f"{b['dd_ath']*100:.0f}%", "cycle lows were -77% to -86% (2015-2022)", None, "Yahoo Finance", b.get("as_of"))
    if "realized_price" in b:
        add("BTC", "context", "btc_realized", "Realized price (holders' average cost)", "Context", b["realized_price"],
            f"${b['realized_price']:,.0f}", "price below it = MVRV < 1", None, "Checkonchain", b.get("as_of"))
    if "fng" in b:
        add("BTC", "context", "btc_fng", "Crypto Fear & Greed", "Not tested", float(b["fng"]),
            f"{b['fng']:.0f}", "10 or lower = local low", None, "alternative.me", b.get("fng_as_of", b.get("as_of")),
            "Unscored: fires many times inside each cycle.")
    if "funding_30d" in b:
        f = b["funding_30d"]
        add("BTC", "context", "btc_funding", "Perp funding, 30-day avg (annualised)", "Not tested", f,
            f"{f*100:.1f}%", "below 0% = shorts paying", None, "Checkonchain", b.get("as_of"), "Unscored.")
    if "funding_7d" in b:
        f7 = b["funding_7d"]
        add("BTC", "context", "btc_leverage", "Perp funding, 7-day avg (leverage heat)", "Not tested", f7,
            f"{f7*100:.1f}%", "above 15% = crowded longs", None, "Checkonchain", b.get("as_of"), "Unscored.")
    if "hr_state" in b:
        txt = "miner capitulation" if b["hr_state"] == "capitulation" else (
            f"recovered {b['hr_days_since_recovery']}d ago" if b.get("hr_days_since_recovery") is not None else "no capitulation")
        add("BTC", "context", "btc_hashribbon", "Hash Ribbons", "Not tested", float(hash_ribbon_progress(b["hr_state"], b.get("hr_days_since_recovery"))),
            txt, "recovery after capitulation", None, "Checkonchain", b.get("as_of"), "Unscored: lagging, fires mid-cycle.")
    if "etf_flow_4w_btc" in b:
        add("BTC", "context", "btc_etf", "Spot ETF net flow, last 4 weeks", "Not tested", b["etf_flow_4w_btc"],
            f"{b['etf_flow_4w_btc']:,.0f} BTC", "extreme outflows = contrarian", None, "Checkonchain", b.get("as_of"),
            "Less than one cycle of history.")
    # ---------- Gold ----------
    g = r.get("gold", {})
    if "ratio40" not in g and g.get("close_w") and g.get("ma40w"):
        g["ratio40"] = round(g["close_w"] / g["ma40w"], 4)
    if "price" in g and "dma200" in g:
        ratio = g["price"] / g["dma200"]
        add("Gold", "regime", "gold_trend", "Price vs 200-day average", "Regime", ratio,
            f"{(ratio-1)*100:+.1f}% vs 200-day average", "above the average = uptrend", None, "FMP (weekday closes)", g.get("as_of"))
    if "ratio40" in g:
        add("Gold", "top", "gold_stretch", "Stretch above 40-week average", "Weak", float(g["ratio40"]),
            f"{g['ratio40']:.2f}x", "1.25x or more", clamp((g["ratio40"] - 1.0) / 0.25), "Yahoo Finance (GC=F)", g.get("as_of"),
            "Since 2000: lower 26 weeks later 3 of 4 times (p 0.001-0.015), but it failed in the 1970s gold bull.", "26 weeks")
    if "ratio10m" in g:
        add("Gold", "regime", "gold_trend10m", "Trend: price vs 10-month average", "Edge", 1.0 if g["ratio10m"] >= 1 else 0.0,
            f"{(g['ratio10m']-1)*100:+.1f}% vs 10-month average ({'above' if g['ratio10m'] >= 1 else 'below'})", "above = the stronger state", None, "Yahoo Finance (GC=F month-ends)", g.get("as_of"),
            "Since 1971, gold did better above its 10-month average (p 0.015 at 1-6 months, every era).")
    if "gsr" in g:
        add("Gold", "bottom", "gold_gsr", "Gold/silver ratio high", "Edge", float(g["gsr"]),
            f"{g['gsr']:.1f}", "80 or higher (while on)", clamp((g["gsr"] - 60) / 20), "Yahoo Finance (GC=F / SI=F)", g.get("as_of"),
            "While the ratio was 80+, gold was higher 13 weeks later 80% of the time vs 63% (p 0.001, every third of 2000-2026).", "13 weeks")
    if "curve" in r.get("spx", {}):
        cv = r["spx"]["curve"]
        add("Gold", "bottom", "gold_curve", "Yield curve inverted (10y-3m)", "Edge", float(cv),
            f"{cv:+.2f}%", "below 0", 1.0 if cv < 0 else clamp((0.5 - cv) / 0.5), "FRED (T10Y3M)", r["spx"].get("curve_as_of"),
            "Since 1982 gold was higher 12 months after inverted-curve months 93% of the time vs 59% (p 0.002).", "12 months")
    mc = r.get("macro", {})
    if "ry10" in mc and "ry10_min12m" in mc:
        rise = mc["ry10"] - mc["ry10_min12m"]
        add("Gold", "context", "gold_realyield", "Real-yield shock: 10-yr TIPS above 12-month low", "No edge", rise,
            f"{mc['ry10']:.2f}% (+{rise*100:.0f} bp from {mc['ry10_min12m']:.2f}%)", "+75 bp or more", None, "FRED (DFII10)", mc.get("ry_as_of"),
            "Episode test looked good (3 of 4), but every-month test p 0.47: no edge. Scored in v4, context from v5.", "6 months")
    if "disl" in g and "bear_regime" in g:
        bear = bool(g["bear_regime"])
        add("Gold", "bottom", "gold_disl", "Dislocation: price vs 200-day average in a bear trend", "Weak", float(g["disl"]),
            f"{g['disl']:.3f}x ({'bear trend' if bear else 'no bear trend'})", "0.92x or lower while 50-day < 200-day",
            clamp((1.0 - g["disl"]) / 0.08) if bear else 0.0, "Yahoo Finance (GC=F)", g.get("as_of"),
            "9 episodes since 2001; higher 13 weeks later 89% vs a 64% base (p 0.09).", "13 weeks")
    if "dxy_52w" in g:
        add("Gold", "bottom", "gold_usd", "Dollar rally: DXY change over 52 weeks", "Weak", float(g["dxy_52w"]),
            f"{g['dxy_52w']*100:+.1f}%", "+8% or more", clamp(g["dxy_52w"] / 0.08), "Yahoo Finance (DX-Y.NYB)", g.get("as_of"),
            "9 episodes since 2000; higher 26 weeks later 78% vs a 70% base, median +12% vs +6% (p 0.09).", "26 weeks")
    if "disl" in g and "dxy_52w" in g and "bear_regime" in g:
        both = bool(g["bear_regime"]) and g["disl"] <= 0.92 and g["dxy_52w"] >= 0.08
        add("Gold", "confirm", "gold_combo", "Dislocation + dollar rally together (confirmation)", "Insufficient", 1.0 if both else 0.0,
            "both met" if both else ("dislocation only" if (g["bear_regime"] and g["disl"] <= 0.92) else ("dollar only" if g["dxy_52w"] >= 0.08 else "neither")),
            "both conditions at once", 1.0 if both else 0.0, "Yahoo Finance", g.get("as_of"),
            "Oct 2008, Jul 2015, Sep 2022: higher 26 weeks later every time (median +17%), but 3 cases cannot be tested.", "26 weeks")
    if "cot_net" in g:
        z = g.get("cot_z")
        add("Gold", "context", "gold_cot", "Speculators net long (COMEX, non-commercial)", "No edge", float(g["cot_net"]),
            f"{g['cot_net']:,.0f} contracts" + (f" (z {z:+.1f})" if z is not None else ""), "z-score -1.5 or lower = washout", None,
            "CFTC", g.get("cot_as_of"), "Tested: no edge at 13 or 52 weeks (p 0.79 / 0.20). Was scored before v4.")
    if "rsi_w" in g:
        add("Gold", "context", "gold_rsiw", "Weekly RSI(14)", "Insufficient", float(g["rsi_w"]), f"{g['rsi_w']:.1f}",
            "below 30", None, "Yahoo Finance (GC=F)", g.get("as_of"), "Only 2 readings below 30 since 2000.")
    if "dd_ath" in g:
        add("Gold", "context", "gold_dd", "Drawdown from all-time high", "Context", float(g["dd_ath"]),
            f"{g['dd_ath']*100:.0f}%", "2011-15 bear fell -45%", None, "Yahoo Finance (GC=F)", g.get("as_of"))
    if "cb_tonnes_q" in g:
        add("Gold", "context", "gold_cb", "Central-bank buying, latest quarter", "Not tested", float(g["cb_tonnes_q"]),
            f"{g['cb_tonnes_q']:.0f} t ({g.get('cb_quarter','')})", "floor, not a timer", None, "World Gold Council", g.get("cb_quarter"))
    # ---------- S&P 500 ----------
    s = r.get("spx", {})
    if "vix" in s:
        add("S&P 500", "bottom", "spx_vix", "VIX spike", "Edge", s["vix"], f"{s['vix']:.1f}", "35 or higher",
            clamp((s["vix"] - 20) / 15), "FMP", s.get("as_of"),
            "9 episodes since 1990; higher 26 weeks later 89% vs a 74% base, median +19% vs +6% (p < 0.01).", "26 weeks")
    if "vix3m" in s and s["vix3m"] and ("vix_y" in s or "vix" in s):
        ts = s.get("vix_y", s.get("vix")) / s["vix3m"]  # same-source pair (Yahoo) when available
        add("S&P 500", "bottom", "spx_vixts", "VIX term structure (VIX / 3-month VIX)", "Weak", ts, f"{ts:.2f}", "1.00 or higher (inverted)",
            clamp((ts - 0.85) / 0.15), "Yahoo Finance (^VIX, ^VIX3M)", s.get("as_of"),
            "First triggers: 86% higher at 26 weeks vs 74% (p 0.017), but the all-weeks test is not significant (p 0.33). Last fired the week of Nov 8, 2026.", "26 weeks")
    if "rsi_w" in s:
        add("S&P 500", "bottom", "spx_rsiw", "Weekly RSI(14)", "Edge", float(s["rsi_w"]), f"{s['rsi_w']:.1f}",
            "below 25", clamp((50 - s["rsi_w"]) / 25), "Yahoo Finance daily closes", s.get("as_of"),
            "10 episodes since 1950; higher a year later 92% vs 75% (all-weeks p 0.002; first triggers p 0.04).", "52 weeks")
    if "dd_ath" in s:
        add("S&P 500", "bottom", "spx_dd", "Drawdown from all-time high", "Weak", float(s["dd_ath"]),
            f"{s['dd_ath']*100:.1f}%", "-20% or worse", clamp(-s["dd_ath"] / 0.20), "Yahoo Finance daily closes", s.get("as_of"),
            "13 episodes since 1950; higher a year later 85% vs 74% (p 0.11); -15% and -25% p < 0.04.", "52 weeks")
    if "cot_z" in s:
        add("S&P 500", "bottom", "spx_cot", "Speculators short E-mini (z-score, 3 yr)", "Edge", float(s["cot_z"]),
            f"z {s['cot_z']:+.2f}" + (f" (net {s['cot_net_pct']*100:+.1f}% of OI)" if "cot_net_pct" in s else ""), "-2.0 or lower",
            clamp(-s["cot_z"] / 2.0), "CFTC", s.get("cot_as_of"),
            "8 episodes since 1999; higher a year later 88% vs 75% (p 0.02; all-weeks p 0.02, every third).", "52 weeks")
    if "baa" in s:
        add("S&P 500", "bottom", "spx_baa", "Credit stress: Baa minus 10-yr Treasury", "Weak", s["baa"], f"{s['baa']:.2f}%",
            "3.0% or higher", clamp((s["baa"] - 1.5) / 1.5), "FRED (BAA10Y)", s.get("baa_as_of"),
            "8 episodes since 1986; median 6-month gain +11% vs +6% (p 0.05), hit rate not better than base.", "6 months")
    if "cpi_yoy" in mc:
        rising = "cpi_yoy_3m" in mc and mc["cpi_yoy"] > mc["cpi_yoy_3m"]
        add("S&P 500", "top", "spx_cpi", "Inflation high and rising (CPI y/y)", "Edge", float(mc["cpi_yoy"]),
            f"{mc['cpi_yoy']*100:.1f}%" + (f" ({'up' if rising else 'not up'} from {mc['cpi_yoy_3m']*100:.1f}% 3 months earlier)" if "cpi_yoy_3m" in mc else ""),
            "5% or higher and rising", clamp((mc["cpi_yoy"] - 0.03) / 0.02) * (1.0 if rising else 0.5), "FRED (CPIAUCNS, as published)", mc.get("cpi_as_of"),
            "19 episodes since 1914; S&P lower 6 months later 63% of the time vs a 33% base, median -5% vs +5% (p 0.002).", "6 months")
    if "curve" in s and "curve_min12m" in s:
        resteep = s["curve"] > 0 and s["curve_min12m"] < 0
        inverted = s["curve"] < 0
        add("S&P 500", "top", "spx_curve", "Yield curve re-steepens after inversion (10y-3m)", "Weak", float(s["curve"]),
            f"{s['curve']:+.2f}% (12-month low {s['curve_min12m']:+.2f}%)", "back above 0 within 12 months of an inversion",
            1.0 if resteep else (0.6 if inverted else 0.0), "FRED (T10Y3M)", s.get("curve_as_of"),
            "6 episodes since 1982; S&P lower 6 months later 4 of 6 times vs a 24% base (p 0.03).", "6 months")
    if "ff_now" in mc and "ff_6m_ago" in mc:
        ch = mc["ff_now"] - mc["ff_6m_ago"]
        add("S&P 500", "context", "spx_fedhike", "Fast Fed hiking: fed funds change over 6 months", "No edge", ch,
            f"{mc['ff_now']:.2f}% ({ch*100:+.0f} bp)", "+100 bp or more", None, "FRED (FEDFUNDS)", mc.get("ff_as_of"),
            "First triggers p 0.03 at 3 months, but every-month test p 0.21. Scored in v4, context from v5.", "3 months")
        add("Gold", "context", "gold_fed", "Macro: Fed funds rate, change over 6 months", "Weak", ch,
            f"{mc['ff_now']:.2f}% ({ch*100:+.0f} bp)", "first hike after a pause", None, "FRED (FEDFUNDS)", mc.get("ff_as_of"),
            "Contrarian: gold rose 3 months after 7 of 8 first hikes since 1971 (p 0.05). First cuts: no edge.")
        add("BTC", "context", "btc_fed", "Macro: Fed funds rate, change over 6 months", "Insufficient", ch,
            f"{mc['ff_now']:.2f}% ({ch*100:+.0f} bp)", "hiking / cutting", None, "FRED (FEDFUNDS)", mc.get("ff_as_of"),
            "Two Fed cycles in Bitcoin's history; cannot be tested.")
    if "hy" in s and "hy_min12m" in s:
        w = s["hy"] - s["hy_min12m"]
        add("S&P 500", "context", "spx_hy_widening", "High-yield spread (level, change from 12-month low)", "No edge", s["hy"],
            f"{s['hy']:.2f}% (+{w*100:.0f} bp from {s['hy_min12m']:.2f}%)", "widening +100 bp", None, "FRED (ICE BofA)",
            s.get("hy_as_of"), "Tested on the Baa spread since 1986: widening had no edge as a top signal (p 0.20). Was scored before v4.")
    if "aaii_bears" in s:
        add("S&P 500", "context", "spx_aaii", "AAII bears", "Not tested", s["aaii_bears"], f"{s['aaii_bears']:.1f}%",
            "50% or higher", None, "AAII", s.get("aaii_as_of"), "Full history is members-only, so it could not be retested; unscored.")
    if "zbt_ema" in s:
        days = s.get("zbt_days_since")
        fired = days is not None and days <= 90
        add("S&P 500", "confirm", "spx_zbt", "Zweig Breadth Thrust (confirmation)", "Not retested", float(s["zbt_ema"]),
            f"EMA {s['zbt_ema']:.2f}; last thrust on this source's stock universe {s.get('zbt_last','-')} (on classic NYSE data: {s.get('zbt_nyse_last','2025-04-24')})", "thrust in last 90 days",
            1.0 if fired else 0.0, "thetrading.tools (US common stocks since 2016)", s.get("zbt_as_of"),
            "Not retested here (needs NYSE breadth history). External record: 18 signals since WWII, never lower 12 months later.", "12 months")
    if "price" in s and "dma200" in s:
        ratio = s["price"] / s["dma200"]
        add("S&P 500", "regime", "spx_trend", "Price vs 200-day average", "Regime", ratio,
            f"{(ratio-1)*100:+.2f}% vs 200-day average", "above the average = uptrend", None, "FMP", s.get("as_of"))
    if "skew" in s:
        add("S&P 500", "context", "spx_skew", "CBOE SKEW", "No edge", float(s["skew"]), f"{s['skew']:.0f}", "-", None,
            "Yahoo Finance (^SKEW)", s.get("as_of"), "Tested: high SKEW was followed by better than usual returns, not a top.")
    # ---------- Model allocation: $10M example portfolio, 50% asset / 50% cash ----------
    PORT = 10_000_000
    for key, asset, d in (("btc", "BTC", b), ("gold", "Gold", g), ("spx", "S&P 500", s)):
        if "trend_state" not in d or "ma40w" not in d:
            continue
        up = int(d["trend_state"]) == 1
        overlay = key == "btc" and bool(d.get("os_active"))
        wt = 0.75 if overlay else (0.5 if up else 0.25)
        amt = PORT * wt
        ma = d["ma40w"]
        rule_txt = ("oversold overlay active (weekly RSI < 30 in last 26 weeks)" if overlay
                    else ("uptrend: hold 50%" if up else "downtrend: hold 25%"))
        flip = (f"cut to 25% on a weekly close below {ma*0.98:,.0f}" if up
                else f"back to 50% on a weekly close above {ma*1.02:,.0f}")
        if key == "btc" and not overlay:
            flip += "; 75% if weekly RSI closes below 30"
        vol = d.get("vol26")
        risk = {}
        if vol:
            risk = {"vol26": vol, "sleeve_vol": round(wt * vol, 4),
                    "wk_loss_95": round(1.645 * vol / 52 ** 0.5 * amt, -3)}
        rows.append({
            "asset": asset, "side": "model", "signal_id": key + "_model", "signal": "Model allocation (banded trend rule)",
            "confidence": "Rule", "weight": 0.0, "value": wt,
            "value_text": f"{wt*100:.0f}%: ${amt/1e6:.2f}M in {asset}, ${(PORT-amt)/1e6:.2f}M cash",
            "trigger": flip, "progress": None, "status": rule_txt,
            "change_usd": amt - PORT * 0.5, "asset_usd": amt, "cash_usd": PORT - amt,
            "ma40w": round(ma, 2), "close_w": d.get("close_w"), **risk,
            "source": "Yahoo Finance weekly closes", "as_of": d.get("as_of"),
            "note": "Mechanical model output for a hypothetical $10M 50/50 portfolio; not a recommendation.",
        })
        bs = BASE[asset]
        an = d.get("analog")
        txt = (f"Base rate: higher over {bs['h']} {bs['hit']*100:.0f}% of the time since {bs['since']} (median {bs['med']:+d}%). "
               f"A walk-forward model of these signals did not beat it (Brier skill {bs['skill']}), so this is the best estimate.")
        if an:
            txt += (f" Similar past readings (descriptive, untested): 1-yr median {an['med52']:+.0f}%, {an['pos52']}% higher, "
                    f"{an['episodes']} episodes.")
        rows.append({
            "asset": asset, "side": "odds", "signal_id": key + "_odds", "signal": "Odds",
            "confidence": "History", "weight": 0.0, "value": bs["hit"], "value_text": txt,
            "trigger": f"base rate over {bs['h']}", "progress": None, "status": "history", "analog": an,
            "source": "Yahoo Finance weekly closes", "as_of": d.get("as_of"), "note": "Descriptive history, not a forecast.",
        })
    return rows


# ---------------- v6 overrides and confluence ----------------
def mk(asset, side, sid, name, grade, value, value_text, trigger, progress, source, as_of, note="", horizon=""):
    scored = side in ("bottom", "top") and progress is not None and grade in WEIGHTS
    fired = progress is not None and progress >= 0.999
    status = ("context" if not scored else "fired" if fired else "near" if progress >= 0.6 else "not yet")
    return {"asset": asset, "side": side, "signal_id": sid, "signal": name, "confidence": grade, "horizon": horizon,
            "weight": WEIGHTS.get(grade, 0.0) if scored else 0.0,
            "value": round(value, 4) if isinstance(value, float) else value, "value_text": value_text, "trigger": trigger,
            "progress": None if (progress is None or side not in ("bottom", "top")) else round(progress, 3),
            "status": status, "source": source, "as_of": as_of, "note": note}

EHA = "Edge (history-adjusted)"

def v6(rows, raw):
    b, g, s, mc = raw.get("btc", {}), raw.get("gold", {}), raw.get("spx", {}), raw.get("macro", {})
    drop = {"btc_halving", "btc_hashribbon", "gold_usd", "gold_curve", "gold_combo", "gold_fed", "spx_vix", "spx_rsiw",
            "spx_cot", "spx_baa", "spx_curve"}
    old = {r["signal_id"]: r for r in rows}
    rows = [r for r in rows if r["signal_id"] not in drop]
    A = rows.append
    # ---- Bitcoin
    if "halving_days" in b:
        dys = b["halving_days"]
        pr = 1.0 if 490 <= dys <= 574 else clamp((dys - 400) / 90.0) if dys < 490 else clamp(1 - (dys - 574) / 60.0)
        A(mk("BTC", "top", "btc_halving", "Halving window (weeks 70-82 after the halving)", EHA, float(dys), f"{dys} days (week {dys // 7})",
             "days 490-574", pr, "Calendar (halving 2024-04-20)", b.get("as_of"),
             "All 4 cycles topped in this window; lower a year later 98% of window weeks vs 31% (p 0.002). A calendar pattern: 4 cycles.", "52 weeks"))
        A(mk("BTC", "bottom", "btc_latecyc", "Late-cycle window (105+ weeks after the halving)", "Weak", float(dys), f"week {dys // 7}",
             "day 735 onward", clamp((dys - 600) / 135.0), "Calendar", b.get("as_of"),
             "Higher a year later 96% vs 69% (hit-rate p 0.002) but size of gain not significant; 2 of 3 cycles.", "52 weeks"))
    if "hr_state" in b:
        dsr = b.get("hr_days_since_recovery")
        on = b["hr_state"] == "capitulation" or (dsr is not None and dsr <= 56)
        txt = "miner capitulation" if b["hr_state"] == "capitulation" else (f"recovered {dsr}d ago" if dsr is not None else "no capitulation")
        A(mk("BTC", "bottom", "btc_hash", "Hash-ribbon stress (30-day hashrate below 60-day, or recovered within 8 weeks)", "Weak", 1.0 if on else 0.0,
             txt, "capitulation or recovery within 56 days", 1.0 if on else 0.0, "Checkonchain", b.get("as_of"),
             "8-9 episodes since 2011; higher a year later 84% vs 71%, p 0.001-0.04; 4 of 5 cycles.", "52 weeks"))
    if "pi_ratio" in b:
        A(mk("BTC", "top", "btc_pi", "Pi-cycle ratio (111-day avg / 2 x 350-day avg)", EHA, float(b["pi_ratio"]), f"{b['pi_ratio']:.2f}",
             "0.95 or higher", clamp((b["pi_ratio"] - 0.6) / 0.35), "Checkonchain price", b.get("as_of"),
             "Lower a year later 65% vs 29% (p 0.02-0.045), 4 of 4 cycles it fired in.", "52 weeks"))
    # ---- Gold
    if "dxy_52w" in g:
        A(mk("Gold", "context", "gold_usd", "Dollar rally: DXY change over 52 weeks", "No edge", float(g["dxy_52w"]), f"{g['dxy_52w']*100:+.1f}%",
             "+8% or more", None, "Yahoo Finance (DX-Y.NYB)", g.get("as_of"), "All-weeks test p 0.27-0.34: no edge. Scored before v6."))
    if "curve" in s:
        cv = s["curve"]
        A(mk("Gold", "bottom", "gold_curve", "Yield curve flat or inverted (10y-3m)", "Edge", float(cv), f"{cv:+.2f}%", "below +0.50%",
             1.0 if cv < 0.5 else clamp((1.5 - cv) / 1.0), "FRED (T10Y3M)", s.get("curve_as_of"),
             "Since 1971 (monthly): gold higher 6 months later 72% vs 58% (p 0.003-0.009), every third of the history. Weekly since 2001: p 0.001.", "6-12 months"))
    if "ff_now" in mc and "ff_6m_ago" in mc:
        ch = mc["ff_now"] - mc["ff_6m_ago"]
        A(mk("Gold", "bottom", "gold_hike", "Fed hiking: fed funds change over 6 months", "Weak", ch, f"{mc['ff_now']:.2f}% ({ch*100:+.0f} bp)",
             "+75 bp or more", clamp(ch / 0.75), "FRED (FEDFUNDS)", mc.get("ff_as_of"),
             "Contrarian. Since 1971 gold was higher 12 months into hiking 72% vs 61% (p 0.02-0.03, every third); hit rate alone not significant.", "6-12 months"))
        if "cpi_yoy" in mc:
            real = mc["ff_now"] - mc["cpi_yoy"] * 100
            A(mk("Gold", "top", "gold_realhi", "Real fed funds rate (fed funds minus CPI inflation)", "Weak", real, ("0.0%" if abs(real) < 0.05 else f"{real:+.1f}%"),
                 "+3% or higher", clamp(real / 3.0), "FRED", mc.get("ff_as_of"),
                 "Since 1971: gold lower 3 months later 59% vs 45% (p 0.03-0.05), 8 episodes, 2 of 2 eras with data.", "3-12 months"))
    # ---- S&P 500
    vxc = s.get("vix_y", s.get("vix"))  # official daily close (the signal was tested on closes, not overnight quotes)
    if vxc is not None:
        A(mk("S&P 500", "bottom", "spx_vix", "VIX spike", "Edge", float(vxc), f"{vxc:.1f} (close)", "30 or higher", clamp((vxc - 15) / 15),
             "Cboe close via Yahoo" if "vix_y" in s else "FMP", s.get("as_of"), "15 episodes since 1990; while on, median outperformance at 13, 26 and 52 weeks, p 0.001 each, every third. 35+ is stronger still.", "26-52 weeks"))
    if "rsi_w" in s:
        A(mk("S&P 500", "bottom", "spx_rsiw", "Weekly RSI(14)", "Edge", float(s["rsi_w"]), f"{s['rsi_w']:.1f}", "below 30", clamp((50 - s["rsi_w"]) / 20),
             "Yahoo Finance daily closes", s.get("as_of"), "14 episodes since 1950; higher a year later 94% vs 75% (all-weeks p 0.003). Below 25: 92%, p 0.005.", "52 weeks"))
    if "cot_z" in s:
        A(mk("S&P 500", "bottom", "spx_cot", "Speculators short E-mini (z-score, 3 yr)", "Edge", float(s["cot_z"]),
             f"z {s['cot_z']:+.2f}" + (f" (net {s['cot_net_pct']*100:+.1f}% of OI)" if "cot_net_pct" in s else ""), "-1.5 or lower",
             clamp(-s["cot_z"] / 1.5), "CFTC", s.get("cot_as_of"), "9 episodes since 2000; higher a year later 93% vs 77% (p 0.024), every third.", "52 weeks"))
    if "un_rise" in s:
        A(mk("S&P 500", "bottom", "spx_unhi", "Unemployment spike (rate minus its 12-month low)", "Edge", float(s["un_rise"]), f"+{s['un_rise']:.1f} pts",
             "+1.5 points or more", clamp(s["un_rise"] / 1.5), "FRED (UNRATE)", s.get("un_as_of"),
             "10 recessions since 1955; S&P higher 6 months later 80% vs 70% (p 0.001), every third. Bad news already in the price.", "6 months"))
    if "baa" in s:
        A(mk("S&P 500", "context", "spx_baa", "Credit stress: Baa minus 10-yr Treasury", "No edge", float(s["baa"]), f"{s['baa']:.2f}%", "3.0% or higher", None,
             "FRED (BAA10Y)", s.get("baa_as_of"), "All-weeks test p 0.7: no edge. Scored in v4-v5."))
    if "curve" in s and "curve_min12m" in s:
        A(mk("S&P 500", "context", "spx_curve", "Yield curve (10y-3m)", "No edge", float(s["curve"]), f"{s['curve']:+.2f}% (12-month low {s['curve_min12m']:+.2f}%)",
             "re-steepening after inversion", None, "FRED (T10Y3M)", s.get("curve_as_of"),
             "Looked significant since 1982, but on 1955-2026 data: p 0.5. Scored in v4-v5; context from v6."))
    if "oil_yoy" in mc:
        A(mk("S&P 500", "top", "spx_oil", "Oil price shock (WTI, year over year)", "Weak", float(mc["oil_yoy"]), f"{mc['oil_yoy']*100:+.0f}%", "+60% or more",
             clamp(mc["oil_yoy"] / 0.6), "FRED (WTISPLC, monthly)", mc.get("oil_as_of"),
             "12 episodes since 1955; S&P lower 6 months later 46% vs 30% (p 0.02-0.03); 2 of 3 eras.", "3-12 months"))
    if "permits_yoy" in mc:
        A(mk("S&P 500", "top", "spx_permits", "Building permits falling (year over year)", "Weak", float(mc["permits_yoy"]), f"{mc['permits_yoy']*100:+.0f}%", "-15% or worse",
             clamp(-mc["permits_yoy"] / 0.15), "FRED (PERMIT)", mc.get("permits_as_of"),
             "15 episodes since 1961; S&P lower 3 months later 43% vs 33% (p 0.04), every third; no edge beyond 3 months.", "3 months"))
    for r in rows:
        r["conf"] = r["signal_id"] in CONF_IDS and r["side"] in ("bottom", "top")
    return rows

CONF_IDS = {"btc_200wma", "btc_hash", "btc_halving", "btc_mayer", "btc_puell_top", "btc_pi", "btc_mvrv_top",
            "gold_gsr", "gold_curve", "gold_disl", "gold_stretch",
            "spx_vix", "spx_rsiw", "spx_cot", "spx_unhi", "spx_cpi"}

# Historical odds by number of signals on at once. Each bucket: (weeks, separate episodes, hit rate, median return %).
CONF = {
    ("S&P 500", "bottom"): {"h": "52 weeks", "since": "1990", "unit": "weeks", "stat": "median", "dir": "higher", "base": (0.81, 11.9),
        "b": {0: (1502, 3, 0.79, 10.9), 1: (287, 16, 0.83, 13.6), 2: (72, 6, 0.92, 27.9), 3: (12, 4, 1.00, 38.0)},
        "note": "Audit: with 2 or more on, all 6 episodes (2001, 2008, 2011, 2020, 2022, 2025) beat the average year, t 5.6. One signal alone: no reliable edge."},
    ("Gold", "bottom"): {"h": "26 weeks", "since": "1982 (spot)", "unit": "weeks", "stat": "median", "dir": "higher", "base": (0.575, 1.8),
        "b": {0: (1528, 7, 0.53, 0.8), 1: (538, 15, 0.54, 0.6), 2: (221, 2, 0.96, 15.5)},
        "note": "v12: counts the gold/silver ratio and the yield curve (dislocation moved to Watch). Both on: 2 past spells (Dec 2018-Aug 2020, Jul 2022-Nov 2025), 96% of those weeks higher 26 weeks later. One on: no edge (54% vs 58%)."},
    ("BTC", "bottom"): {"h": "52 weeks", "since": "2014", "unit": "weeks", "stat": "median", "dir": "higher", "base": (0.70, 66),
        "b": {0: (369, 3, 0.62, 36), 1: (176, 7, 0.77, 99), 2: (53, 5, 1.00, 113)},
        "note": "Audit: two independent signals only (200-week zone, miner stress). 200-week zone: 4 past episodes, all beat their cycle's average (t 1.9). Not statistically proven; 4 cycles is all there is."},
    ("BTC", "top"): {"h": "52 weeks", "since": "2014", "unit": "weeks", "stat": "median", "dir": "lower", "base": (0.31, 63),
        "b": {0: (535, 1, 0.23, 83), 1: (52, 4, 0.87, -38), 2: (8, 2, 1.00, -35), 3: (7, 1, 1.00, -73)},
        "note": "v12 (Coin Metrics rebuild since 2014; MVRV top moved to Watch): with 1 or more on, Bitcoin was lower a year later 87-100% of the time vs 31%. 4 cycles only."},
}


# ---------------- v11 (2026-11-23): round 5 + gold retest, pre-registered 2026-11-23 09:50 Dubai ----------------
def _rsi(c, n=14):
    out = [None] * len(c); g = l = 0.0
    for i in range(1, len(c)):
        ch = c[i] - c[i - 1]; u = max(ch, 0.0); d = max(-ch, 0.0)
        if i <= n:
            g += u; l += d
            if i == n:
                g /= n; l /= n
        else:
            g = (g * (n - 1) + u) / n; l = (l * (n - 1) + d) / n
        if i >= n:
            out[i] = 100 - 100 / (1 + g / (l or 1e-12))
    return out

def spx_pacing(closes):
    """Correction state and the two pacing confirmations (P2 follow-through day, P3 10% off the low) from daily S&P closes."""
    if not closes or len(closes) < 300:
        return None
    d = [x[0] for x in closes]; c = [float(x[1]) for x in closes]; n = len(c)
    hi = [max(c[max(0, i - 251):i + 1]) for i in range(n)]
    state = False; start = None
    for i in range(251, n):
        if not state and c[i] / hi[i] - 1 <= -0.10:
            state, start = True, i
        elif state and c[i] >= hi[i]:
            state, start = False, None
    rs = _rsi(c)
    last30 = None; fire = None
    for i in range(n):
        if rs[i] is not None and rs[i] < 30:
            last30 = i
        if rs[i] is not None and rs[i] > 60 and last30 is not None and i - last30 <= 20:
            fire = i; last30 = None
    out = {"as_of": d[-1], "close": c[-1], "dd52": c[-1] / hi[-1] - 1, "in_corr": state, "rsi": rs[-1],
           "rsi_low_days_ago": (n - 1 - last30) if last30 is not None else None,
           "thrust_date": d[fire] if fire is not None else None, "thrust_days_ago": (n - 1 - fire) if fire is not None else None}
    if state:
        clow = None; att = None; p2 = p3 = None
        for i in range(start, n):
            if clow is None or c[i] < clow:
                clow, lowd, att = c[i], d[i], None
            elif att is None:
                if c[i] > c[i - 1]:
                    att = {"low": clow, "day": 1}
            else:
                if c[i] < att["low"]:
                    att = None
                else:
                    att["day"] += 1
                    if att["day"] >= 4 and c[i] / c[i - 1] - 1 >= 0.0125 and p2 is None:
                        p2 = d[i]
            if p3 is None and c[i] >= clow * 1.10:
                p3 = d[i]
        out.update(corr_start=d[start], low=clow, low_date=lowd, off_low=c[-1] / clow - 1, attempt_day=att["day"] if att else 0,
                   ftd=p2, rebound10=p3, confirmed=bool(p2 or p3))
    return out

PACE_NOTE = ("Pacing study, 46 S&P corrections since 1928 (pre-registered): buying at -10% was followed by a lower close in the same "
             "correction 83% of the time (1928-89) and 75% (1990-2026). Waiting for a follow-through day cut that to 63% and 50%; "
             "waiting for a 10% rebound off the low cut it to 30% and 25%, at no cost in median 52-week return (+10.3% vs +5.8%; +15.5% vs +16.8%). "
             "Both passed the fixed rule, so the S&P cash-in step waits for the first of them. Rebound with fading VIX: context only (1990+). "
             "VIX back below VIX3M: failed.")

def v11(rows, raw):
    g = raw.get("gold", {}); s = raw.get("spx", {})
    for r in rows:
        sid = r["signal_id"]
        if sid == "gold_gsr":
            r.update(confidence="Weak", weight=WEIGHTS["Weak"],
                     note="Retest on spot since 1980 (v11): 2001-2026 replicated (5 of 5 episodes, t 3.0, p 0.002), but 1980-2000, which these rules never saw, had the wrong sign (2 of 4, t -1.0). Downgraded Edge to Weak by the pre-registered rule.")
        elif sid == "gold_disl":
            r["note"] = "Retest on spot since 1980 (v11): 1980-2000 right sign (5 of 6 episodes, t 2.0); all years 14 episodes, t 2.4, but the every-week test p 0.49. Weak."
        elif sid == "gold_stretch":
            r["note"] = "Retest on spot since 1980 (v11): one 1980-2000 episode, right sign; 4 of 4 since 2001. Weak (it failed in the 1970s)."
        if sid == "gold_gsr" and g.get("gsr_spot"):
            r["source"] = g.get("gsr_src") or "spot gold and silver"
            if g.get("gsr_fut"):
                r["value_text"] += f" (futures {g['gsr_fut']:.1f})"
    pc = spx_pacing(s.get("closes"))
    if pc:
        tv = 1.0 if (pc["thrust_days_ago"] is not None and pc["thrust_days_ago"] <= 4) else (0.6 if pc["rsi_low_days_ago"] is not None and pc["rsi_low_days_ago"] <= 20 else 0.0)
        rows.append(mk("S&P 500", "bottom", "spx_rsithrust", "RSI thrust: daily RSI from below 30 to above 60 within 20 days", "Weak", float(pc["rsi"]),
                       f"RSI {pc['rsi']:.0f}" + (f"; thrust fired {pc['thrust_date']}" if tv == 1.0 else ("; below 30 in the last 20 days, armed" if tv == 0.6 else "")),
                       "RSI < 30, then > 60 within 20 days", tv, "Yahoo Finance (^GSPC daily)", pc["as_of"],
                       "Round 5: 43 episodes since 1928, right sign in both halves; 1990+ strong (p 0.006, t 2.5) but 1928-89 flat (t 0.1). Weak. Not in the aligned count.", "52 weeks"))
        if pc["in_corr"]:
            st = ("confirmed: " + ", ".join(x for x in [f"follow-through day {pc['ftd']}" if pc["ftd"] else "", f"10% off the low {pc['rebound10']}" if pc["rebound10"] else ""] if x)) if pc["confirmed"] else "waiting"
            vt = (f"In a correction since {pc['corr_start']}; low {pc['low']:.0f} on {pc['low_date']}, now {pc['off_low']*100:+.1f}% off it. "
                  f"Follow-through day: {pc['ftd'] or ('rally day ' + str(pc['attempt_day']) + ', needs day 4+ with +1.25%' if pc['attempt_day'] else 'no rally attempt yet')}. "
                  f"10% rebound: {pc['rebound10'] or 'needs ' + format(pc['low']*1.10, '.0f')}.")
        else:
            st = "not in a correction"; vt = f"S&P {pc['dd52']*100:+.1f}% from its 52-week high: no correction, nothing to confirm."
        rows.append({"asset": "S&P 500", "side": "pacing", "signal_id": "spx_pacing", "signal": "Confirmation before buying", "confidence": "Weak", "weight": 0.0,
                     "value": 1.0 if pc.get("confirmed") else 0.0, "value_text": vt, "trigger": "first of: follow-through day, or a close 10% above the correction low",
                     "progress": None, "status": st, "source": "Yahoo Finance (^GSPC daily)", "as_of": pc["as_of"], "note": PACE_NOTE, "pace": pc})
    if "curve_min12m" in s:
        m = float(s["curve_min12m"])
        rows.append(mk("S&P 500", "top", "spx_curveinv", "Yield curve inverted in the past year (10y-3m)", "Weak", m,
                       f"lowest {m:+.2f}% in the past 12 months", "below 0 at any point in the past 12 months", 1.0 if m < 0 else clamp((0.5 - m) / 0.5),
                       "FRED (T10Y3M)", s.get("curve_as_of"),
                       "Round 5: a 20% fall within a year followed 24% of weeks vs 12% (p 0.004, 6 of 10 spells, since 1954); 52-week return +4.9% vs +7.9%. Missed the t >= 2 bar (t 1.4). Weak.", "52 weeks"))
    return rows


# ---------------- v12 (2026-11-23): round 6 method upgrade, pre-registered 2026-11-23 10:50 Dubai ----------------
# A) family-wide correction (m = 270 tests, Benjamini-Hochberg q and the Harvey-Liu-Zhu t >= 3 bar). Values: exhaustive
#    circular-shift p, BH q, spell t. Edge kept only with q <= 0.10 and t >= 3 (Bitcoin: q <= 0.10, every cycle right);
#    Weak with q > 0.50 -> Watch (weight 1, out of the count).
R6 = {
    "spx_vix": ("Edge", "p 0.001, q 0.06, t 3.5, 11 of 15 spells; held across 17 stock markets (top-decile VIX: +6.5% over 26 weeks, t 3.3, both eras)."),
    "spx_vrp": ("Edge", "p 0.0006, q 0.06, t 3.4, 9 of 10 spells."),
    "spx_rsiw": ("Weak", "p 0.003 but q 0.11 after 270 tests (t 4.1, 12 of 14). Across 17 markets weekly RSI carried no pooled information (t 1.8). Edge -> Weak."),
    "spx_vixts": ("Watch", "p 0.33, q 0.99; wrong sign in 2006-2016. Weak -> Watch."),
    "spx_dd": ("Weak", "p 0.03, q 0.29, t 4.0; no pooled information across 17 markets."),
    "spx_unhi": ("Weak", "p 0.005, q 0.14, t 1.5."),
    "spx_cpi": ("Weak", "p 0.03, q 0.29, t 1.8."),
    "spx_cot": ("Weak", "p 0.02, q 0.29 (not recomputed)."),
    "spx_rsithrust": ("Weak", "p 0.04, q 0.31, t 0.8."),
    "spx_curveinv": ("Weak", "as a return signal p 0.06, q 0.37 (stronger for the chance of a 20% fall, p 0.004)."),
    "gold_gsr": ("Weak", "since 1980 p 0.06, q 0.35, t 0.0."),
    "gold_disl": ("Watch", "every-week p 0.48, q 1.0. Weak -> Watch (out of the count)."),
    "gold_curve": ("Weak", "p 0.009, q 0.23, t 1.0."),
    "gold_stretch": ("Weak", "p 0.0004, q 0.06, t 7.2 (5 of 5 since 1980), but it failed in the 1970s; kept Weak."),
    "btc_200wma": ("Weak", "cycle-adjusted p 0.35, q 1.0 (4 of 4 cycles right). Edge -> Weak."),
    "btc_mayer": ("Weak", "p 0.03, q 0.29, 4 of 4 cycles. Edge -> Weak."),
    "btc_puell_top": ("Weak", "p 0.08, q 0.43, 4 of 4 cycles. Edge -> Weak."),
    "btc_halving": ("Weak", "p 0.02, q 0.29, t 3.9, 4 of 4 cycles. Edge -> Weak."),
    "btc_pi": ("Weak", "p 0.01, q 0.29, t 3.0, 4 of 4 cycles. Edge -> Weak."),
    "btc_mvrv_top": ("Watch", "p 0.15, q 0.61. Weak -> Watch (out of the count)."),
    "btc_hash": ("Weak", "p 0.03, q 0.29, 5 of 7 spells."),
    "robotics_vix": ("Weak", "SOXX p 0.009, q 0.23, t 2.6. Edge -> Weak."),
    "robotics_rsiw": ("Watch", "p 0.23, q 0.79. Weak -> Watch (out of the count)."),
    "robotics_dd": ("Weak", "p 0.02, q 0.29, 3 of 4 spells."),
    "nuclear_vix": ("Weak", "p 0.10, q 0.47."),
    "quantum_vix": ("Weak", "p 0.03, q 0.29, 5 spells. Edge -> Weak."),
    "biotech_vix": ("Watch", "p 0.14, q 0.60. Weak -> Watch (out of the count)."),
    "biotech_rsiw": ("Weak", "p 0.10, q 0.47, t 3.1."),
    "zec_mvrv_top": ("Weak", "p 0.06, q 0.38."),
    "zec_mayer": ("Weak", "p 0.08, q 0.44."),
}

def v12(rows):
    for r in rows:
        g = R6.get(r["signal_id"])
        if not g or r["side"] not in ("bottom", "top") or "r6_from" in r:
            continue
        grade, txt = g
        old = r.get("confidence")
        r["confidence"] = grade
        r["weight"] = WEIGHTS[grade] if r.get("progress") is not None else 0.0
        if grade == "Watch":
            r["conf"] = False
            r["watch"] = True
        r["note"] = ("Round 6 (270-test correction): " + txt + (" " if r.get("note") else "") + (r.get("note") or ""))
        r["r6_from"] = old
    return rows


def audit7(rows):
    """Apply the v7 audit: demote signals that failed the episode-level test."""
    ctx = {"spx_oil": "Audit: 7 of 11 episodes beat average, t 0.9; the result rested on 1987 and 2008. No reliable edge.",
           "spx_permits": "Audit: 6 of 15 episodes, t 1.2; rested on 1987. No reliable edge.",
           "gold_hike": "Audit: 6 of 13 episodes, t 0.0; the earlier result came from the 1970s alone. No edge.",
           "gold_realhi": "Audit: 5 of 8 episodes, t -0.6. No edge.",
           "btc_lth": "Audit: on in the same weeks as the 200-week signal (92 of 97); alone 2 of 4 episodes beat the cycle average. Not counted separately.",
           "btc_latecyc": "Audit: covers every week the 200-week signal was on; alone 2 of 3 cycles. Not counted separately."}
    weak = {"spx_cot": "Audit: with a stricter release lag, 6 of 9 episodes beat average (t 0.4). Weak on its own; kept in the count, which passed as a set.",
            "spx_unhi": "Audit: 8 of 10 recessions beat average, t 0.9-1.1 (2001 failed badly). Weak on its own.",
            "spx_cpi": "Audit: since 1914, 14 of 19 episodes (t 2.0); since 1955, 6 of 9 (t 1.0). Weak.",
            "gold_curve": "Audit: since 1971, 5 of 8 episodes beat average (t 0.9); since 2001, 3 of 3. Weak."}
    notes = {"spx_vix": "Audit: 11 of 15 episodes beat average at 26 weeks (t 3.5), and it held in all 16 other stock markets. At 52 weeks it is not reliable (March 2008). The strongest signal here.",
             "spx_rsiw": "Audit: 12 of 14 episodes since 1950 beat the average year (t 4.1). Abroad it only works since 2008.",
             "gold_gsr": "Audit: 5 of 5 episodes beat average (t 3.5); also worked on silver and platinum.",
             "gold_disl": "Audit: 7 of 9 episodes beat average at 13 weeks (t 2.0).",
             "gold_stretch": "Audit: 4 of 4 episodes since 2001 (t 5.9), but it failed in the 1970s and on silver and platinum.",
             "btc_200wma": "Audit: 4 past episodes (2015, 2018, 2020, 2022), all higher a year later and all above their cycle's average (t 1.9).",
             "btc_hash": "Audit: 6 of 8 episodes beat their cycle's average (t 1.6); May 2025 failed.",
             "btc_halving": "Audit: 4 of 4 cycles (t 3.9). Neighbouring windows show the same pattern fading smoothly, so it is not a knife-edge fit. Still a calendar rule with 4 observations.",
             "btc_mayer": "Audit: 4 of 4 episodes did worse than the cycle average (t 2.1), but price was lower a year later in only 2: it fires early.",
             "btc_puell_top": "Audit: 4 of 4 (t 2.5); lower a year later in 3.", "btc_pi": "Audit: 4 of 4 (t 3.0); lower a year later in 2: fires early.",
             "btc_mvrv_top": "Audit: 3 of 4 episodes (t 0.7). Weak.",
             "gold_trend10m": "Audit: the average gain comes from a few long runs; only 6 of 16 spells above the average beat the norm. A regime description, not a timing signal."}
    for r in rows:
        sid = r["signal_id"]
        if sid in ctx:
            r.update(side="context", confidence="Overlap" if sid.startswith("btc_l") else "No edge", weight=0.0, progress=None, status="context", conf=False, note=ctx[sid])
        elif sid in weak:
            r.update(confidence="Weak", weight=WEIGHTS["Weak"], note=weak[sid])
        elif sid in notes:
            r["note"] = notes[sid]
        if sid == "spx_vix":
            r["horizon"] = "26 weeks"
        r["conf"] = sid in CONF_IDS and r["side"] in ("bottom", "top")
    return rows


# ---------------- v8: honest odds, anchors, priced-in, briefs ----------------
PRIOR_EP = 4.0  # prior strength, in episodes, pulling small samples toward the base rate

def _betainc_q(a, b, q):
    """Quantile of Beta(a, b) by bisection on a numerically integrated CDF."""
    import math
    n = 2000
    xs = [(i + 0.5) / n for i in range(n)]
    lg = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    pdf = [math.exp(lg + (a - 1) * math.log(x) + (b - 1) * math.log(1 - x)) for x in xs]
    tot = sum(pdf); acc = 0.0
    for x, p in zip(xs, pdf):
        acc += p / tot
        if acc >= q:
            return x
    return 1.0

def eff_n(count, weeks, episodes, horizon):
    """Effective independent observations: episodes when signals are on; for the 'none on' bucket, non-overlapping windows."""
    if count == 0 and weeks:
        hw = float(str(horizon).split()[0]) * (4.33 if "month" in str(horizon) else 1.0)
        return max(episodes or 0, weeks / hw)
    return episodes

def shrink(hit, episodes, base):
    if episodes is None or hit is None:
        return None
    e = float(episodes)
    a = hit * e + base * PRIOR_EP
    b = (1 - hit) * e + (1 - base) * PRIOR_EP
    return {"est": round(a / (a + b), 3), "lo": round(_betainc_q(a, b, 0.1), 3), "hi": round(_betainc_q(a, b, 0.9), 3), "eff_n": round(e, 1)}

CAPE_FIT = (0.260, -0.071, 0.044)  # 10-yr real total return per year = a + b*ln(CAPE); residual sd. Shiller data 1881-2013 starts, R2 0.29; beat the historical mean out of sample after 1960.

# ---- Headline odds (v9, 2026-11-19). Rebuilt weekly histories with today's rules (S&P 1990-, gold 2001-, BTC 2014-) showed
# the 0-100 proximity score predicts forward returns for gold and Bitcoin but not for the S&P, where the count of signals
# on does. Rule fixed before building: each asset uses the predictor with the higher later-half rank correlation with
# forward returns (S&P and themes: count; gold and BTC: score). Score buckets are made monotone (pool-adjacent-violators,
# episode-weighted), buckets with fewer than 4 episodes are merged into the one below, then shrunk like the count tables.
SCORECAL = {
    ("BTC", "bottom"): {"h": "52 weeks", "since": "2014", "base": 0.694, "dir": "higher",
                        "rows": [(0, 20, 289, 4, 0.616), (20, 40, 137, 6, 0.533), (40, 60, 78, 7, 0.897), (60, 80, 36, 3, 1.00), (80, 101, 62, 5, 0.984)]},
    ("BTC", "top"): {"h": "52 weeks", "since": "2014", "base": 0.306, "dir": "lower",
                     "rows": [(0, 20, 442, 3, 0.201), (20, 40, 94, 8, 0.649), (40, 60, 29, 2, 0.379), (60, 80, 24, 2, 0.542), (80, 101, 13, 1, 0.769)]},
}

def _calib_rows(rows):
    # merge buckets with < 4 episodes into the one below (weeks-weighted hit), then pool adjacent violators (episode-weighted)
    R = [list(r) for r in rows]
    i = len(R) - 1
    while i > 0:
        if R[i][3] < 4:
            lo, hi = R[i - 1][0], R[i][1]
            w = R[i - 1][2] + R[i][2]
            hit = (R[i - 1][4] * R[i - 1][2] + R[i][4] * R[i][2]) / w
            R[i - 1] = [lo, hi, w, R[i - 1][3] + R[i][3], hit]
            del R[i]
        i -= 1
    blocks = [[r[0], r[1], r[2], r[3], r[4]] for r in R]
    changed = True
    while changed:
        changed = False
        for j in range(len(blocks) - 1):
            if blocks[j][4] > blocks[j + 1][4]:
                a, b = blocks[j], blocks[j + 1]
                e = a[3] + b[3]
                blocks[j] = [a[0], b[1], a[2] + b[2], e, (a[4] * a[3] + b[4] * b[3]) / e]
                del blocks[j + 1]
                changed = True
                break
    return blocks

def headline(rows):
    """Adds one 'head' row per asset and side: calibrated odds for today's reading, the method used and its basis."""
    out = []
    sc = {(r["asset"], r["side"]): r for r in scores_rows(rows)}
    for c in [r for r in rows if r["side"] == "confluence"]:
        key = (c["asset"], c["cside"])
        h = None
        if key in SCORECAL and sc.get(key) and sc[key]["score"] is not None:
            cal = SCORECAL[key]
            v = sc[key]["score"]
            for lo, hi, wk, ep, hit in _calib_rows(cal["rows"]):
                if lo <= v < hi or (hi >= 100 and v >= lo):
                    eff = ep if lo > 0 else max(ep, wk / float(cal["h"].split()[0]))
                    a = shrink(hit, eff, cal["base"])
                    h = {"method": "score", "est": a["est"], "lo": a["lo"], "hi": a["hi"], "base": cal["base"], "horizon": cal["h"], "dir": cal["dir"],
                         "basis": f"score {v:.0f}: past weeks scoring {lo}-{min(hi, 100)} ({wk} weeks, {ep} episodes since {cal['since']}) were {cal['dir']} {cal['h']} later {hit*100:.0f}% of the time"}
                    break
        elif c.get("adj"):
            a = c["adj"]
            h = {"method": "count", "est": a["est"], "lo": a["lo"], "hi": a["hi"], "base": c.get("base_hit"), "horizon": c.get("horizon"),
                 "dir": "lower" if c["cside"] == "top" else "higher",
                 "basis": (f"{c['value']} of {c['n']} signals on: past periods with this count were {'lower' if c['cside'] == 'top' else 'higher'} {c.get('horizon')} later {c['hit']*100:.0f}% of the time (" + (f"{c.get('episodes')} episodes" if c['value'] else f"{c.get('weeks')} weeks") + ")")}
        out.append({"asset": c["asset"], "side": "head", "cside": c["cside"], "signal_id": "head_" + c["signal_id"][5:], "signal": "Headline odds",
                    "confidence": "", "weight": 0.0, "value": h["est"] if h else None, "value_text": h["basis"] if h else "unproven: no odds",
                    "head": h, "trigger": "", "progress": None, "status": "", "source": "computed", "as_of": c.get("as_of"), "note": ""})
    return out

def scores_rows(rows):
    out = []
    for asset in ("BTC", "Gold", "S&P 500", "ZEC", "Robotics", "Nuclear", "Quantum", "Biotech"):
        for side in ("bottom", "top"):
            sel = [x for x in rows if x["asset"] == asset and x["side"] == side and x["progress"] is not None and x["weight"] > 0]
            w = sum(x["weight"] for x in sel)
            out.append({"asset": asset, "side": side, "score": round(100 * sum(x["weight"] * x["progress"] for x in sel) / w, 1) if w else None})
    return out


def v8(rows, raw):
    import math
    b, g, s, mc = raw.get("btc", {}), raw.get("gold", {}), raw.get("spx", {}), raw.get("macro", {})
    A = rows.append
    if "vrp" in s and "vrp_p80" in s and s["vrp_p80"]:
        A(mk("S&P 500", "bottom", "spx_vrp", "Variance risk premium (VIX squared minus realized variance)", "Edge", float(s["vrp"]),
             f"{s['vrp']:.0f} (top-20% threshold {s['vrp_p80']:.0f}; realized vol {s.get('rv22', 0):.1f}%)", "top 20% of the past 3 years",
             clamp(s["vrp"] / s["vrp_p80"]), "Yahoo Finance (^VIX, ^GSPC daily)", s.get("as_of"),
             "Pre-registered test (Nov 18, 2026), run once: 29 episodes since 1993, 25 beat average over 13 weeks (t 5.1); higher 79% vs 70%; both halves positive. "
             "Logic: investors overpaying for crash insurance is a premium that gets earned later (Bollerslev, Tauchen and Zhou). Not part of the aligned count, which was measured without it.", "13 weeks"))
        rows[-1]["conf"] = False
    if "ebp" in mc:
        ch = mc["ebp"] - mc.get("ebp_6m", mc["ebp"])
        A(mk("S&P 500", "context", "spx_ebp", "Excess bond premium (Federal Reserve)", "No edge", float(mc["ebp"]),
             f"{mc['ebp']:+.2f} ({ch:+.2f} in 6 months); recession probability {mc.get('ebp_prob', 0)*100:.0f}%", "+0.4 rise in 6 months", None,
             "Federal Reserve (Gilchrist-Zakrajsek)", mc.get("ebp_as_of"),
             "Pre-registered test (Nov 18, 2026), run once: FAILED. After 0.4-point jumps the S&P did not do worse (8 of 21 episodes went the expected way). Shown as recession-risk context only."))
    # ---- valuation anchors
    if "cape" in s:
        a0, b0, sd = CAPE_FIT
        e = a0 + b0 * math.log(s["cape"])
        A({"asset": "S&P 500", "side": "anchor", "signal_id": "spx_cape", "signal": "Valuation: Shiller CAPE", "confidence": "Long-horizon",
           "weight": 0.0, "value": s["cape"], "value_text": f"CAPE {s['cape']:.1f} (median since 1881: 16)",
           "expected": round(e, 4), "lo": round(e - 1.28 * sd, 4), "hi": round(e + 1.28 * sd, 4),
           "trigger": f"implied 10-year real return {e*100:+.1f}% a year (80% range {(e-1.28*sd)*100:+.1f}% to {(e+1.28*sd)*100:+.1f}%)",
           "progress": None, "status": "context", "source": "multpl.com; fit on Shiller data", "as_of": s.get("cape_as_of"),
           "note": "Valuation predicts 10-year returns (R2 0.29 since 1881; beat the historical average out of sample after 1960), not the next year. Every month with CAPE 30+ was followed by a negative 10-year real return 60% of the time."})
    if "price" in g:
        A({"asset": "Gold", "side": "anchor", "signal_id": "gold_real", "signal": "Valuation: inflation-adjusted gold price", "confidence": "Long-horizon",
           "weight": 0.0, "value": g["price"], "value_text": f"${g['price']:,.0f} in today's dollars vs a 1971-2026 median of about $1,120 (average about $1,360)",
           "expected": None, "lo": None, "hi": None,
           "trigger": "higher than 98% of months since 1971 (measured Nov 2026)", "progress": None, "status": "context", "source": "Yahoo / datasets/gold-prices; FRED CPI", "as_of": g.get("as_of"),
           "note": "Erb & Harvey's 'golden dilemma': a high real gold price has meant low long-run returns. Our replication found the relationship but it did not beat a simple average out of sample, and today's level is beyond the historical range, so no return number is given."})
    if "price" in b and "realized_price" in b:
        r = b["price"] / b["realized_price"]
        A({"asset": "BTC", "side": "anchor", "signal_id": "btc_cost", "signal": "Valuation: price vs holders' average cost (realized price)", "confidence": "Structural",
           "weight": 0.0, "value": round(r, 3), "value_text": f"{(r-1)*100:+.0f}% above the average cost of all coins (${b['realized_price']:,.0f})",
           "expected": None, "lo": None, "hi": None, "trigger": "cycle lows: at or below cost (MVRV 1.0 or less)", "progress": None, "status": "context",
           "source": "Checkonchain", "as_of": b.get("as_of"),
           "note": "Below the average cost, most holders are under water and forced or discouraged sellers dominate; every completed cycle low reached it. 200-week average: " + (f"${b['wma200']:,.0f}." if "wma200" in b else "-")})
    # ---- what's priced in
    P = []
    if "be10" in mc and "cpi_yoy" in mc:
        P.append(("S&P 500", "inflation", f"Markets expect {mc['be10']:.2f}% a year inflation over 10 years (TIPS breakeven) vs {mc['cpi_yoy']*100:.1f}% now: a slowdown is priced in."))
    if "y2" in mc and "dff" in mc:
        gap = mc["y2"] - mc["dff"]
        P.append(("S&P 500", "Fed", f"2-year Treasury {mc['y2']:.2f}% vs fed funds {mc['dff']:.2f}%: the {abs(gap)*100:.0f} bp gap points to further {'hikes' if gap > 0 else 'cuts'} over two years (part of it is term premium, so treat it as an upper bound)."))
    vxc = s.get("vix_y", s.get("vix"))
    if vxc is not None and "rv22" in s:
        P.append(("S&P 500", "volatility", f"Options price {vxc:.1f}% volatility vs {s['rv22']:.1f}% realized over the past month: {'a normal' if s.get('vrp', 0) < s.get('vrp_p80', 1e9) else 'an unusually large'} insurance premium."))
    if "ry10" in mc:
        P.append(("Gold", "real rates", f"10-year real yield {mc['ry10']:.2f}%: " + ("the highest opportunity cost of holding gold since 2008" if mc['ry10'] >= 2.5 else "a positive opportunity cost of holding gold" if mc['ry10'] > 0 else "no opportunity cost of holding gold") + "; the old link between real yields and gold has been weak since 2022."))
    if "be10" in mc:
        P.append(("Gold", "inflation", f"Breakeven inflation {mc['be10']:.2f}%: markets are not paying up for inflation protection."))
    if "funding_30d" in b:
        P.append(("BTC", "leverage", f"Perpetual futures funding {b['funding_30d']*100:.1f}% a year (30-day): " + ("longs paying, mild optimism." if b["funding_30d"] > 0.03 else "neutral to negative, little leverage.")))
    if "etf_flow_4w_btc" in b:
        P.append(("BTC", "flows", f"Spot ETFs {'sold' if b['etf_flow_4w_btc'] < 0 else 'bought'} a net {abs(b['etf_flow_4w_btc']):,.0f} BTC over 4 weeks."))
    for i, (asset, k, txt) in enumerate(P):
        A({"asset": asset, "side": "priced", "signal_id": f"priced_{asset}_{k}".replace(" ", "").replace("&", "").lower(), "signal": k, "confidence": "",
           "weight": 0.0, "value": None, "value_text": txt, "trigger": "", "progress": None, "status": "context", "source": "FRED / Yahoo / Checkonchain",
           "as_of": raw.get("date"), "note": ""})
    return rows

def briefs(rows):
    """One short line per point. Long explanations live in tooltips and the Evidence tab."""
    out = []
    by = lambda a, side: [r for r in rows if r["asset"] == a and r["side"] == side]
    pct = lambda x: f"{int(x * 100 + 0.5)}%"
    hz = lambda h: str(h).replace(" weeks", " wk")
    for asset in ("BTC", "Gold", "S&P 500", "ZEC", "Robotics", "Nuclear", "Quantum", "Biotech"):
        conf = {r["cside"]: r for r in by(asset, "confluence")}
        reg = next((r for r in rows if r["asset"] == asset and r["side"] == "regime"), None)
        lines = []
        for side in ("bottom", "top"):
            c = conf.get(side)
            if not c:
                continue
            k, n = c["value"], c.get("n") or 0
            word = "higher" if side == "bottom" else "lower"
            hd = next((r.get("head") for r in rows if r["side"] == "head" and r["asset"] == asset and r["cside"] == side), None)
            if hd:
                lines.append(f"{side.capitalize()} {k}/{n} on · {pct(hd['est'])} {hd['dir']} in {hz(hd['horizon'])} (normal {pct(hd['base'])})")
            elif c and c.get("adj"):
                lines.append(f"{side.capitalize()} {k}/{n} on · {pct(c['adj']['est'])} {word} in {hz(c['horizon'])} (normal {pct(c['base_hit'])})")
            else:
                lines.append(f"{side.capitalize()} {k}/{n} on · " + ("unproven, no odds" if asset == "ZEC" else "no odds table"))
        wt = [r for r in by(asset, "bottom") + by(asset, "top") if r.get("watch") and r["status"] in ("fired", "near")]
        if wt:
            lines.append("Watch: " + "; ".join(f"{r['signal']} ({'on' if r['status'] == 'fired' else 'near'})" for r in wt))
        if asset in ("Robotics", "Nuclear", "Quantum", "Biotech"):
            ctx = []
            for r in rows:
                if r["asset"] != asset or r.get("conf") or r.get("watch") or r["side"] not in ("context", "bottom"):
                    continue
                if r["signal_id"].endswith("_rsiw") and r["value"] is not None and r["value"] < 30:
                    ctx.append(f"RSI {r['value_text']}")
                if r["signal_id"].endswith("_dd") and r["value"] is not None and r["value"] <= -0.40:
                    ctx.append(f"drawdown {r['value_text']}")
            if ctx:
                lines.append("Oversold, but no edge for this theme: " + ", ".join(ctx))
        if reg:
            mdl = next((r for r in rows if r["asset"] == asset and r["side"] == "model"), None)
            base = "200-day" if "200-day" in reg["value_text"] else "40-week"
            v = reg["value"]
            tv = (v - 1) * 100
            lines.append((f"Trend {tv:+.1f}% vs {base} avg" if abs(tv) < 1 else f"Trend {tv:+.0f}% vs {base} avg") + (f" · model {mdl['status'].split(':')[0]}" if mdl else ""))
        for a in by(asset, "anchor"):
            lines.append("Value: " + a["value_text"].split(";")[0])
        pr = [p["value_text"].split(":")[0].rstrip(".") for p in by(asset, "priced")]
        if pr:
            lines.append("Priced in: " + "; ".join(pr))
        near = [r for r in by(asset, "bottom") + by(asset, "top") if r.get("conf") and r["status"] in ("near", "not yet") and (r.get("progress") or 0) >= 0.5]
        if near:
            lines.append("Closest: " + "; ".join(f"{r['signal']} {r['value_text']} (trigger {r['trigger']})" for r in near[:2]))
        out.append({"asset": asset, "side": "brief", "signal_id": "brief_" + asset.replace(" ", "").replace("&", "").lower(), "signal": "Brief",
                    "confidence": "", "weight": 0.0, "value": None, "value_text": " · ".join(lines), "lines": lines, "trigger": "", "progress": None,
                    "status": "", "source": "computed", "as_of": max((str(r.get("as_of")) for r in rows if r["asset"] == asset and re.match(r"^\d{4}-\d{2}-\d{2}$", str(r.get("as_of") or ""))), default=None),
                    "note": "Descriptive, not a recommendation."})
    return out

def confluence(rows):
    out = []
    for asset in ("BTC", "Gold", "S&P 500", "Robotics", "Nuclear", "Quantum", "Biotech"):
        for side in ("bottom", "top"):
            sel = [r for r in rows if r["asset"] == asset and r["side"] == side and r.get("conf")]
            if not sel:
                continue
            on = [r for r in sel if r["status"] == "fired"]
            k, n = len(on), len(sel)
            t = CONF.get((asset, side))
            row = {"asset": asset, "side": "confluence", "cside": side, "signal_id": f"conf_{asset}_{side}".replace(" ", "").replace("&", "").lower(),
                   "signal": "Signals aligned", "confidence": "", "weight": 0.0, "value": k, "n": n, "progress": None, "status": f"{k} of {n}",
                   "on": [r["signal"] for r in on], "source": "computed", "as_of": max((r["as_of"] or "" for r in sel), default=None), "trigger": "", "note": ""}
            if t:
                cap = max(t["b"])
                bk = t["b"][min(k, cap)]
                row.update(hit=bk[2], ret=bk[3], weeks=bk[0], episodes=bk[1], base_hit=t["base"][0], base_ret=t["base"][1], horizon=t["h"], note=t["note"],
                           adj=shrink(bk[2], eff_n(min(k, cap), bk[0], bk[1], t["h"]), t["base"][0]))
                aj = row["adj"]
                row["value_text"] = (f"{k} of {n} on." + (f" Adjusted odds {aj['est']*100:.0f}% (80% range {aj['lo']*100:.0f}-{aj['hi']*100:.0f}%)." if aj else "") + f" With {str(cap) + (' or more' if cap < n else '') if k >= cap else k} on, {asset} was {t['dir']} after {t['h']} {bk[2]*100:.0f}% of the time "
                                     f"vs {t['base'][0]*100:.0f}% normally ({t['stat']} {bk[3]:+.0f}% vs {t['base'][1]:+.0f}%; {bk[0]} {t['unit']}"
                                     + (f", {bk[1]} episodes" if bk[1] else "") + f", since {t['since']}).")
                for c, v in t["b"].items():
                    out.append({"asset": asset, "side": "conftab", "cside": side, "signal_id": row["signal_id"] + f"_{c}", "signal": f"{c}{'+' if (c == cap and cap < n) else ''} on",
                                "count": c, "current": c == min(k, cap), "weeks": v[0], "episodes": v[1], "hit": v[2], "ret": v[3], "base_hit": t["base"][0],
                                "base_ret": t["base"][1], "horizon": t["h"], "unit": t["unit"], "stat": t["stat"], "dir": t["dir"], "since": t["since"],
                                "adj": shrink(v[2], eff_n(c, v[0], v[1], t["h"]), t["base"][0]),
                                "confidence": "", "weight": 0.0, "value": v[2], "value_text": "", "trigger": "", "progress": None, "status": "", "source": "backtest",
                                "as_of": None, "note": t["note"]})
            else:
                row["value_text"] = f"{k} of {n} on. No reliable odds table for this side (see Evidence)."
            out.append(row)
    return out


ZEC_HALVING = "2024-11-23"

def zec_rows(raw):
    """Zcash (added 2026-11-19; pre-registered rules, see Evidence). No Zcash signal reached Edge, so there is no odds table."""
    z = raw.get("zec", {})
    out = []
    if "price" not in z:
        return out
    src = "Coin Metrics (community)"
    a = z.get("as_of")
    P = lambda *x, **k: out.append(mk(*x, **k))
    P("ZEC", "context", "zec_price", "Daily close", "Context", float(z["price"]), f"${z['price']:,.2f}", "", None, src, a)
    if "w200" in z:
        r = z["w200"]
        P("ZEC", "bottom", "zec_200wma", "Price near 200-week average", "Insufficient", float(r), f"{r:.2f}x the 200-week average",
          "1.10x or lower", clamp((1.6 - r) / 0.5), src, a,
          "All-weeks test p 0.04 (26 wk), right sign in all 3 cycles, but it stays on for years, so only 1 independent episode.", "26-52 weeks")
    if "rsi_w" in z:
        P("ZEC", "bottom", "zec_rsiw", "Weekly RSI(14)", "Insufficient", float(z["rsi_w"]), f"{z['rsi_w']:.1f}", "below 30",
          clamp((50 - z["rsi_w"]) / 20), src, a, "2 episodes (Feb 2017, Nov 2019), both in the first cycle; both far above average a year later.", "52 weeks")
    if "mvrv" in z:
        P("ZEC", "top", "zec_mvrv_top", "MVRV high", "Weak", float(z["mvrv"]), f"{z['mvrv']:.2f}", "2.0 or higher",
          clamp((z["mvrv"] - 1.0) / 1.0), src, a, "4 episodes (2017, 2018, 2021, 2025), below its cycle's average in all 3 cycles; all-weeks p 0.07.", "26-52 weeks")
    if "mayer" in z:
        P("ZEC", "top", "zec_mayer", "Mayer Multiple (price / 200-day average)", "Weak", float(z["mayer"]), f"{z['mayer']:.2f}", "2.4 or higher",
          clamp((z["mayer"] - 1.2) / 1.2), src, a, "4 episodes, below average in cycles 2 and 3, flat at 26 weeks in cycle 1; all-weeks p 0.07.", "26 weeks")
    if "puell" in z:
        P("ZEC", "top", "zec_puell_top", "Puell Multiple high (miner revenue)", "Insufficient", float(z["puell"]), f"{z['puell']:.2f}", "3.0 or higher",
          clamp((z["puell"] - 1.0) / 2.0), src, a, "All-weeks p < 0.03, but only 2 episodes (Dec 2017, Oct 2025).", "26 weeks")
    if "pi_ratio" in z:
        P("ZEC", "top", "zec_pi", "Pi-cycle ratio (111-day / 2x 350-day average)", "Insufficient", float(z["pi_ratio"]), f"{z['pi_ratio']:.2f}",
          "1.00 or higher", clamp((z["pi_ratio"] - 0.6) / 0.4), src, a, "Fired once (Nov 2025, near the local top).", "26 weeks")
    if "rsi_w" in z:
        P("ZEC", "top", "zec_rsiw_top", "Weekly RSI(14) extreme", "Insufficient", float(z["rsi_w"]), f"{z['rsi_w']:.1f}", "85 or higher",
          clamp((z["rsi_w"] - 60) / 25), src, a, "Fired once (Oct 2025).", "26 weeks")
    # context: failed or untested
    if "mvrv" in z:
        P("ZEC", "context", "zec_mvrv", "MVRV below 1 (bottom)", "No edge", float(z["mvrv"]), f"{z['mvrv']:.2f}", "below 1.00", None, src, a,
          "Zcash spent 74% of its history below 1 (early coins were valued at $500+), so it says little about timing.")
        rp = z["price"] / z["mvrv"]
        P("ZEC", "context", "zec_realized", "Realized price (holders' average cost)", "Context", rp, f"${rp:,.0f}", "price below it = MVRV < 1", None, src, a)
    if "puell" in z:
        P("ZEC", "context", "zec_puell", "Puell Multiple low (bottom)", "No edge", float(z["puell"]), f"{z['puell']:.2f}", "below 0.50", None, src, a,
          "Failed: below-average returns followed in both cycles.")
    if "hr_capitulation" in z:
        txt = "miner capitulation" if z["hr_capitulation"] else (f"recovered {z['hr_weeks_since']} weeks ago" if z.get("hr_weeks_since") is not None else "no recent capitulation")
        P("ZEC", "context", "zec_hash", "Hash ribbons (recovery after capitulation)", "No edge", 1.0 if z["hr_capitulation"] else 0.0, txt,
          "recovery within 8 weeks", None, src, a, "Failed: 6 episodes, no consistent effect.")
    if "adr_ratio" in z:
        P("ZEC", "context", "zec_adr", "Active addresses, 30-day vs 1-year average", "No edge", float(z["adr_ratio"]), f"{z['adr_ratio']:.2f}x",
          "2x or more (top)", None, src, a, "Failed as a top signal.")
    if "btc200" in z:
        P("ZEC", "context", "zec_btc200", "Bitcoin near its 200-week average (for Zcash)", "No edge", float(z["btc200"]), f"{z['btc200']:.2f}x",
          "1.10x or lower", None, "computed from Bitcoin inputs", a, "Failed: Zcash did worse than average after Bitcoin's bottom signal in 2020-24.")
    if "shield_share" in z:
        P("ZEC", "context", "zec_shield", "Shielded supply (Sprout + Sapling + Orchard + Ironwood)", "No edge", float(z["shield_share"]),
          f"{z['shield_zec']/1e6:.2f}M ZEC, {z['shield_share']*100:.1f}% of supply", "13-week rise of 3+ points (bullish) / 4-week fall of 5%+ (bearish)", None,
          "Blockchair (block value pools)", z.get("shield_as_of", a), "Pre-registered round 2: neither direction predicted returns; shown as adoption context.")
    if "rel_btc" in z:
        P("ZEC", "context", "zec_rel", "ZEC/BTC vs its 200-day average", "Insufficient", float(z["rel_btc"]), f"{z['rel_btc']:.2f}x",
          "2.0x or higher (top) / below 0.5x (bottom)", None, src, a,
          "Round 2: the 2.0x top had 2 episodes, the same weeks as the Mayer and MVRV tops, so it is not scored; the 0.5x bottom failed.")
    if "halving_days" in z:
        P("ZEC", "context", "zec_halving", "Weeks since halving", "No edge", float(z["halving_days"]), f"week {z['halving_days']//7}",
          "weeks 70-82 (Bitcoin's top window)", None, f"Calendar (halving {ZEC_HALVING})", a, "Failed: mixed across the two cycles.")
    if "mayer" in z:
        P("ZEC", "regime", "zec_trend", "Price vs 200-day average", "Regime", float(z["mayer"]),
          f"{(z['mayer']-1)*100:+.1f}% vs 200-day average", "above the average = uptrend", None, src, a)
        out[-1]["status"] = "uptrend" if z["mayer"] >= 1 else "downtrend"
        out[-1]["progress"] = None
    if "dd_ath" in z:
        P("ZEC", "context", "zec_dd", "Drawdown from cycle high", "Context", float(z["dd_ath"]), f"{z['dd_ath']*100:.0f}%",
          "from the Sep 2026 high of $1,590 (week close)", None, src, a)
    if "mvrv" in z:
        P("ZEC", "anchor", "zec_cost", "Valuation: price vs holders' average cost", "Context", float(z["mvrv"]),
          f"{(z['mvrv']-1)*100:+.0f}% vs the average cost of all coins (${z['price']/z['mvrv']:,.0f})",
          "past cycle tops were 2.2-2.6x cost; cycle lows 0.3x", None, src, a)
    # signals aligned (no odds: nothing reached Edge)
    for side in ("bottom", "top"):
        sel = [x for x in out if x["side"] == side and x["weight"] > 0]
        on = [x for x in sel if x["status"] == "fired"]
        out.append({"asset": "ZEC", "side": "confluence", "cside": side, "signal_id": f"conf_zec_{side}", "signal": "Signals aligned",
                    "confidence": "", "weight": 0.0, "value": len(on), "n": len(sel), "progress": None, "status": f"{len(on)} of {len(sel)}",
                    "on": [x["signal"] for x in on], "source": "computed", "as_of": a, "trigger": "",
                    "note": "No Zcash signal passed both tests, so these are unproven and have no odds table.",
                    "value_text": f"{len(on)} of {len(sel)} unproven signals on. No odds table: no Zcash signal passed both tests (see Evidence)."})
    return out


# ---------- Megatrends (added 2026-11-19; pre-registered, see Evidence) ----------
THEMES = {
    "robotics": {"asset": "Robotics", "name": "Physical AI & robotics", "test": "SOXX",
                 "grades": {"vix30": "Weak", "rsi30": "Watch", "dd40": "Weak"},
                 "notes": {"vix30": "SOXX since 2001: 11 episodes, all-weeks p 0.009 (26 wk), right sign in both halves; also p < 0.001 on BOTZ and ROBO.",
                           "rsi30": "SOXX: 7 episodes, all-weeks p 0.07 (52 wk), right sign in both halves.",
                           "dd40": "SOXX: 4 episodes (2001, 2002, 2008, 2022), all-weeks p 0.02 (52 wk); too few episodes for Edge."}},
    "nuclear": {"asset": "Nuclear", "name": "Energy & nuclear", "test": "URA",
                "grades": {"vix30": "Weak", "rsi30": "No edge", "dd40": "No edge"},
                "notes": {"vix30": "URA since 2010: 5-6 episodes, p 0.05-0.10, negative in the first half at 52 weeks; Edge on Cameco since 1996 (13 episodes, p < 0.01).",
                          "rsi30": "URA: 6 episodes, p 0.42; Cameco Weak (p 0.08). Oversold uranium miners often kept falling.",
                          "dd40": "URA and Cameco: deep drawdowns were followed by below-average returns."}},
    "quantum": {"asset": "Quantum", "name": "Quantum computing", "test": "QTUM",
                "grades": {"vix30": "Weak", "rsi30": "Insufficient", "dd40": "No edge"},
                "notes": {"vix30": "QTUM since 2018: 5 episodes, p 0.03 (26 wk), right sign in both halves; Nasdaq-100 since 1999: 12 episodes, p < 0.001.",
                          "rsi30": "QTUM: 2 episodes (2018, 2020), both strong; too few.",
                          "dd40": "QTUM never fell 40%; Nasdaq-100 drawdowns of 40%+ (2000, 2008) kept falling."}},
    "biotech": {"asset": "Biotech", "name": "Biotech", "test": "XBI",
                "grades": {"vix30": "Watch", "rsi30": "Weak", "dd40": "No edge"},
                "notes": {"vix30": "XBI since 2006: 9 episodes, right sign in both halves, p 0.12; Edge on IBB since 2001 (11 episodes, p 0.007).",
                          "rsi30": "XBI: 8 episodes, episode t 2.2, p 0.09 (26 wk), right sign in both halves.",
                          "dd40": "XBI: only 2 episodes (2016, 2022), mixed."}},
}
CONF.update({
    ("Robotics", "bottom"): {"h": "26 weeks", "since": "2001 (SOXX)", "unit": "weeks", "stat": "median", "dir": "higher", "base": (0.68, 9),
        "b": {0: (1139, 3, 0.65, 8), 1: (102, 12, 0.86, 26), 2: (57, 4, 0.88, 30)},
        "note": "v12: counts the VIX spike and the 40% drawdown (weekly RSI moved to Watch). Tested on SOXX (semiconductors) since 2001: the picks-and-shovels proxy with the longest history. KOID itself launched in 2025."},
    ("Nuclear", "bottom"): {"h": "26 weeks", "since": "2010 (URA)", "unit": "weeks", "stat": "median", "dir": "higher", "base": (0.42, -3),
        "b": {0: (767, 1, 0.41, -4), 1: (45, 6, 0.69, 6)},
        "note": "Tested on URA since 2010; uranium miners fell in most 26-week periods (base 42%). Only the VIX signal counts."},
    ("Quantum", "bottom"): {"h": "26 weeks", "since": "2018 (QTUM)", "unit": "weeks", "stat": "median", "dir": "higher", "base": (0.83, 14),
        "b": {0: (373, 1, 0.83, 13), 1: (30, 5, 0.80, 35)},
        "note": "QTUM since 2018 (one bull market): the VIX signal roughly doubled the median gain but not the hit rate."},
    ("Biotech", "bottom"): {"h": "26 weeks", "since": "2006 (XBI)", "unit": "weeks", "stat": "median", "dir": "higher", "base": (0.67, 8),
        "b": {0: (1035, 1, 0.67, 8), 1: (24, 8, 0.79, 19)},
        "note": "v12: counts weekly RSI below 30 only (the VIX spike moved to Watch). XBI since 2006: 8 episodes."},
})

def theme_rows(raw):
    out = []
    T = raw.get("themes", {})
    s = raw.get("spx", {})
    vix = s.get("vix_y", s.get("vix"))
    for key, cfg in THEMES.items():
        t = T.get(key)
        if not t:
            continue
        A, a, gr, nt = cfg["asset"], t.get("as_of"), cfg["grades"], cfg["notes"]
        src = "Yahoo Finance weekly closes"
        def add(side, sid, name, grade, value, vtext, trig, prog, note, horizon, conf):
            r = mk(A, side, sid, name, grade, value, vtext, trig, prog, src, a, note, horizon)
            r["conf"] = conf
            out.append(r)
        if vix is not None:
            g = gr["vix30"]
            add("bottom", key + "_vix", "VIX spike (market stress)", g, float(vix), f"{vix:.1f}", "30 or higher",
                clamp((vix - 15) / 15), nt["vix30"], "26 weeks", g in ("Edge", "Weak"))
        if "rsi_w" in t:
            g = gr["rsi30"]
            side = "bottom" if g in WEIGHTS else "context"
            add(side, key + "_rsiw", f"Weekly RSI(14), {cfg['test']}", g, float(t["rsi_w"]), f"{t['rsi_w']:.1f}", "below 30",
                clamp((50 - t["rsi_w"]) / 20) if side == "bottom" else None, nt["rsi30"], "26-52 weeks", g in ("Edge", "Weak"))
        if "dd2y" in t:
            g = gr["dd40"]
            side = "bottom" if g in WEIGHTS else "context"
            add(side, key + "_dd", f"Drawdown from 2-year high, {cfg['test']}", g, float(t["dd2y"]), f"{t['dd2y']*100:.0f}%", "-40% or deeper",
                clamp(-t["dd2y"] / 0.40) if side == "bottom" else None, nt["dd40"], "52 weeks", g in ("Edge", "Weak"))
        if "show_price" in t:
            add("context", key + "_price", f"{t['show']} weekly close", "Context", float(t["show_price"]), f"${t['show_price']:,.2f}", "", None, "", "", False)
        if "show_ma40" in t:
            r = mk(A, "regime", key + "_trend", f"{t['show']} vs its 40-week average", "Regime", float(t["show_ma40"]),
                   f"{(t['show_ma40']-1)*100:+.1f}% vs 40-week average", "above the average = uptrend", None, src, a)
            r["status"] = "uptrend" if t["show_ma40"] >= 1 else "downtrend"
            out.append(r)
        if "show_dd" in t:
            add("context", key + "_showdd", f"{t['show']} drawdown from 2-year high", "Context", float(t["show_dd"]), f"{t['show_dd']*100:.0f}%", "", None, "", "", False)
        add("context", key + "_tops", "Top signals", "No edge", 0.0, "none tested reliably",
            "price 40%+ above its 40-week average; weekly RSI 80+", None,
            "No price-based top signal worked in any theme (same finding as for the S&P 500 and 16 other stock markets).", "", False)
    return out

def watch_rows(raw):
    """Research round 3 (2026-11-19): four Weak results added at weight 1.0, outside the aligned count (conf False)."""
    w = raw.get("watch", {})
    out = []
    a = w.get("as_of") or raw.get("date")
    src = "Yahoo Finance weekly closes"
    def add(asset, side, sid, name, value, vtext, trig, prog, note, horizon):
        r = mk(asset, side, sid, name, "Watch", value, vtext, trig, prog, src, a, note, horizon)
        r["conf"] = False
        r["watch"] = True
        out.append(r)
    d = str(raw.get("date") or a)
    y, m = int(d[:4]), int(d[5:7])
    inwin = (y % 4 == 2 and m >= 11) or (y % 4 == 3 and m <= 4)
    add("S&P 500", "bottom", "spx_midterm", "Midterm window (Nov-Apr)", 1.0 if inwin else 0.0,
        "in window (to Apr 30)" if inwin else "outside window", "Nov 1 of a midterm year to Apr 30", 1.0 if inwin else 0.0,
        "14 midterms since 1970: higher 26 weeks later 88% vs 71% normally; p 0.10; faded in the recent half.", "26 weeks")
    if "spy_dd52" in w and "soxx_rel_vs13hi" in w:
        dd, rg = w["spy_dd52"], w["soxx_rel_vs13hi"]
        add("S&P 500", "bottom", "spx_leaders", "Leaders turn first (chips vs S&P)", float(dd),
            f"S&P {dd*100:.0f}% from high; chips {rg*100:+.0f}% vs 13-week relative high", "S&P 15%+ down and chips at a 13-week relative high",
            min(clamp(-dd / 0.15), clamp(1 + rg / 0.10)),
            "6 episodes since 1994; S&P higher 26 weeks later 81% vs 75%; p 0.03, but two failures in 2001.", "26-52 weeks")
    if "silver_26" in w:
        v = w["silver_26"]
        add("Gold", "top", "gold_silverblow", "Silver blow-off", float(v), f"silver {v*100:+.0f}% in 26 weeks", "+50% or more in 26 weeks",
            clamp(v / 0.5), "7 episodes since 2000; gold lower 26 weeks later 60% vs 30% normally; p 0.05; recent half only.", "26 weeks")
    if "soxx_spy_26" in w:
        v = w["soxx_spy_26"]
        add("Robotics", "bottom", "robotics_relwash", "Chips washed out vs S&P", float(v), f"SOXX {v*100:+.0f}% vs S&P in 26 weeks", "-20% or worse",
            clamp(-v / 0.20), "6 episodes since 2001; SOXX higher 52 weeks later 98% vs 69%; p 0.07; no help at 26 weeks.", "52 weeks")
    return out

EXPECTED = {("BTC", "bottom"): 5, ("BTC", "top"): 5, ("Gold", "bottom"): 3, ("Gold", "top"): 2,
            ("S&P 500", "bottom"): 9, ("S&P 500", "top"): 1,
            ("ZEC", "bottom"): 2, ("ZEC", "top"): 5,
            ("Robotics", "bottom"): 4, ("Nuclear", "bottom"): 1, ("Quantum", "bottom"): 2, ("Biotech", "bottom"): 2}

# Inputs to report in the data-status table: (raw section, as_of key, label, source, max age in days)
STATUS = [
    ("btc", "as_of", "Bitcoin on-chain (MVRV, Puell, price)", "Checkonchain", 3),
    ("btc", "fng_as_of", "Crypto Fear & Greed", "alternative.me", 3),
    ("gold", "as_of", "Gold price and trend", "FMP / Yahoo", 4),
    ("gold", "cot_as_of", "Gold futures positioning", "CFTC", 10),
    ("spx", "as_of", "S&P 500, VIX, VIX3M", "FMP / Yahoo", 4),
    ("spx", "cot_as_of", "E-mini futures positioning", "CFTC", 10),
    ("spx", "baa_as_of", "Baa credit spread", "FRED", 5),
    ("spx", "hy_as_of", "High-yield spread", "FRED", 5),
    ("spx", "curve_as_of", "Yield curve 10y-3m", "FRED", 5),
    ("spx", "aaii_as_of", "AAII sentiment", "AAII", 9),
    ("spx", "zbt_as_of", "Zweig Breadth Thrust", "thetrading.tools", 5),
    ("macro", "cpi_as_of", "CPI (reference month)", "FRED", 50),
    ("macro", "ff_as_of", "Fed funds (monthly)", "FRED", 50),
    ("macro", "ry_as_of", "10-yr real yield", "FRED", 5),
    ("spx", "un_as_of", "Unemployment rate (reference month)", "FRED", 70),
    ("macro", "oil_as_of", "WTI oil, monthly (reference month)", "FRED", 70),
    ("macro", "permits_as_of", "Building permits (reference month)", "FRED", 80),
    ("spx", "cape_as_of", "Shiller CAPE", "multpl.com", 35),
    ("macro", "ebp_as_of", "Excess bond premium (reference month)", "Federal Reserve", 70),
    ("watch", "as_of", "Watch signals (SPY, SOXX, silver)", "Yahoo", 4),
    ("zec", "as_of", "Zcash price and on-chain", "Coin Metrics", 3),
    ("themes", "as_of", "Megatrend ETFs (weekly)", "Yahoo Finance", 4),
]

def status_rows(raw):
    from datetime import date
    today = date.fromisoformat(raw["date"])
    carried = set(raw.get("_carried", []))
    failed = set(raw.get("_failed_checks", []))
    out = []
    for sec, key, label, src, max_age in STATUS:
        v = raw.get(sec, {}).get(key)
        if not v:
            continue
        try:
            age = (today - date.fromisoformat(str(v)[:10])).days
        except ValueError:
            age = None
        tag = f"{sec}.{key}"
        st = ("failed check" if tag in failed else "carried forward" if tag in carried
              else "stale" if age is not None and age > max_age else "ok")
        out.append({"asset": "Data", "side": "data", "signal_id": "data_" + sec + "_" + key, "signal": label,
                    "confidence": "", "weight": 0.0, "value": age, "value_text": str(v)[:10],
                    "trigger": f"expected within {max_age} days", "progress": None, "status": st,
                    "source": src, "as_of": str(v)[:10], "note": ""})
    return out

def scores(rows):
    out = []
    for (asset, side), n_exp in EXPECTED.items():
        sel = [x for x in rows if x["asset"] == asset and x["side"] == side and x["progress"] is not None and x["weight"] > 0]
        wsum = sum(x["weight"] for x in sel)
        sc = round(100 * sum(x["weight"] * x["progress"] for x in sel) / wsum, 1) if wsum else None
        out.append({"asset": asset, "side": side, "score": sc, "signals": len(sel), "expected": n_exp,
                    "fired": sum(1 for x in sel if x["status"] == "fired")})
    return out

def history_row(date, rows, sc):
    h = {"date": date, "method": "v8", "backfilled": False}
    for x in sc:
        h["score_" + x["asset"].replace("S&P 500", "spx").lower() + "_" + x["side"]] = x["score"]
    for x in rows:
        if x["side"] == "confluence":
            h["c_" + x["asset"].replace("S&P 500", "spx").lower() + "_" + x["cside"]] = x["value"]
        if x["side"] == "head" and x.get("value") is not None:
            h["o_" + x["asset"].replace("S&P 500", "spx").lower() + "_" + x["cside"]] = x["value"]
        if x["side"] in ("data", "odds", "confluence", "conftab", "brief", "priced", "anchor", "head"):
            continue
        h["v_" + x["signal_id"]] = x["value"]
        if x["progress"] is not None and x["weight"] > 0:
            h["p_" + x["signal_id"]] = x["progress"]
    return h

def changes(rows, prev_rows, date):
    old = {r["signal_id"]: r for r in prev_rows if r.get("side") in ("bottom", "top", "confirm", "regime")}
    out = []
    oldc = {r["signal_id"]: r for r in prev_rows if r.get("side") == "confluence"}
    for r in rows:
        if r["side"] == "confluence" and r["signal_id"] in oldc and oldc[r["signal_id"]].get("value") != r["value"]:
            out.append({"date": date, "signal_id": r["signal_id"], "asset": r["asset"], "signal": f"Signals aligned ({r['cside']})",
                        "from": oldc[r["signal_id"]].get("status"), "to": r["status"], "value_text": r["value_text"], "grade": ""})
    for r in rows:
        if r["side"] not in ("bottom", "top", "confirm", "regime"):
            continue
        o = old.get(r["signal_id"])
        if o is None or o.get("status") == r["status"]:
            continue
        out.append({"date": date, "signal_id": r["signal_id"], "asset": r["asset"], "signal": r["signal"],
                    "from": o.get("status"), "to": r["status"], "value_text": r["value_text"], "grade": r["confidence"]})
    return out


# ---- v10 cash deployment (pre-registered 2026-11-19 20:10 Dubai; rule R1, signals only) ----
# Edge share E = (p - b) / (1 - b): how far today's headline odds p sit from the normal odds b toward certainty.
# Target share of the asset's cash reserve to have invested = min(1, E). It ratchets up within a decline and resets at a new high
# (all-time high; 2-year high for the megatrends). No drawdown thresholds are used. Zcash: no tested odds, so no signal-based deployment.
DEP_SEED = {"BTC": ("2025-10-05", 0.68), "Gold": ("2026-03-01", 0.50), "S&P 500": ("2026-10-11", 0.0)}
DEP_TEST = {
    "S&P 500": "v11: inside a correction the step waits for a follow-through day or a 10% rebound off the low (pacing study, 46 corrections since 1928). In-sample since 1990 (earlier tables): buys came on average 6% above each decline's low; $1 put in returned +19% a year later (steady weekly buying: +9%). In the 4 declines of 20%+ it put 46% of the reserve to work; the S&P's odds never rise far above its high normal rate (81%), so it rarely goes all in.",
    "Gold": "v12: gold counts two signals (gold/silver ratio, yield curve); with both on the adjusted odds are about 70% vs 57% normally, so the rule reaches about 30% at most. One on: no edge, nothing deployed.",
    "BTC": "In-sample, earlier tables: Since 2014: $1 put in returned +43% a year later (steady buying +34%; going all in at the first dip +129%, because Bitcoin's uptrend rewarded buying early). Buys averaged 45% above each decline's low: the signals fire well before the bottom.",
    "ZEC": "No Zcash signal has tested odds, so the signals give no reason to deploy. Untested.",
    "Robotics": "In-sample, earlier tables: SOXX since 2001: $1 put in returned +37% a year later (steady buying +28%); used 31% of the reserve in declines of 30%+.",
    "Nuclear": "In-sample, earlier tables: URA since 2010: buys lost 33% over the next year; uranium miners kept falling. Weak evidence: treat with caution.",
    "Quantum": "In-sample, earlier tables: QTUM since 2018: the single signal never lifted the odds above normal, so the rule never deployed.",
    "Biotech": "In-sample, earlier tables: XBI since 2006: $1 put in returned +20% a year later (steady buying +12%); used 20% of the reserve in declines of 30%+.",
}

DEP_BUY = {
    "BTC": {"name": "Bitcoin, spot", "ticker": "spot BTC", "isin": "", "ter": None, "alt": ""},
    "Gold": {"name": "iShares Physical Gold ETC", "ticker": "IGLN (LSE, USD)", "isin": "IE00B4ND3602", "ter": 0.12, "alt": "Invesco Physical Gold ETC (SGLD), 0.12%"},
    "S&P 500": {"name": "iShares Core S&P 500 UCITS ETF (Acc)", "ticker": "CSPX (LSE, USD)", "isin": "IE00B5BMR087", "ter": 0.07, "alt": "SPDR S&P 500 UCITS ETF (Acc) SPYL, 0.03%"},
    "ZEC": {"name": "Zcash, spot", "ticker": "spot ZEC", "isin": "", "ter": None, "alt": ""},
    "Robotics": {"name": "iShares Automation & Robotics UCITS ETF (Acc)", "ticker": "RBOT (LSE, USD)", "isin": "IE00BYZK4552", "ter": 0.40, "alt": "closer to KOID: KraneShares Global Humanoid and Embodied Intelligence UCITS (Acc), small; closer to the tested proxy: VanEck Semiconductor UCITS (SMH), 0.35%"},
    "Nuclear": {"name": "VanEck Uranium and Nuclear Technologies UCITS ETF (Acc)", "ticker": "NUCL", "isin": "IE000M7V94E1", "ter": 0.55, "alt": "closer to URNM: Sprott Uranium Miners UCITS (U3O8), 0.85%"},
    "Quantum": {"name": "VanEck Quantum Computing UCITS ETF (Acc)", "ticker": "QNTM", "isin": "IE0007Y8Y157", "ter": 0.55, "alt": "WisdomTree Quantum Computing UCITS (WQTM), 0.50%, smaller"},
    "Biotech": {"name": "iShares Nasdaq US Biotechnology UCITS ETF (Acc)", "ticker": "BTEC (LSE, USD)", "isin": "IE00BYXG2H39", "ter": 0.35, "alt": "cap-weighted, unlike equal-weight XBI; no liquid UCITS XBI"},
}

# v12: cash-in levels replayed from each decline's start under the regraded round-6 tables (the earlier peaks were reached
# under tables that no longer stand). Bitcoin: weekly score since 2025-10-05 peaked at 55%; gold: the two counted signals were
# never on together since 2026-03-01; megatrends restart from today's level.
DEP_SEED12 = {"BTC": ("2025-10-05", 0.55), "Gold": ("2026-03-01", 0.0), "Robotics": ("", 0.0), "Nuclear": ("", 0.0), "Quantum": ("", 0.0), "Biotech": ("", 0.0)}
# v12 walk-forward test (pre-registered): tables rebuilt each week only from outcomes already known, then the rule run on
# every decline of 10% or more (Bitcoin 30%) against steady buying over 52 weeks and a lump sum. Value of the whole reserve
# 52 weeks after the decline ended, idle cash earning T-bills.
DEP_WF = {
    "S&P 500": "Walk-forward 2000-2026 (8 declines): beat steady buying in 3, on average 6% behind it (80% range 1-11% behind), mostly because it never deploys much (at most 44%). It did best in the long 2000-07 bear market.",
    "Gold": "Walk-forward 1995-2026 (5 declines): beat steady buying in 2, on average 8% behind it. It did best in the 2011-20 bear market.",
    "BTC": "Walk-forward 2017-2026 (5 declines): beat steady buying in 1, on average 4% behind it (80% range 26% behind to 18% ahead); beat a lump sum in 4 of 5.",
    "_": "Not tested walk-forward.",
}
DEP_VERDICT = "Walk-forward test (Nov 23, 2026): this rule did not beat steady buying out of sample, so treat the level as a reading of the odds, not a tested way to invest."

def deploy_rows(rows, raw, prev, date):
    out = []
    head = {(r["asset"], r["cside"]): r.get("head") for r in rows if r["side"] == "head"}
    pv = {r["asset"]: r for r in prev if r.get("side") == "deploy"}
    th = raw.get("themes", {})
    dds = {"S&P 500": (raw.get("spx", {}).get("dd_ath"), "all-time high"), "Gold": (raw.get("gold", {}).get("dd_ath"), "all-time high"),
           "BTC": (raw.get("btc", {}).get("dd_ath"), "all-time high"), "ZEC": (raw.get("zec", {}).get("dd_ath"), "cycle high")}
    for key, cfg in THEMES.items():
        t = th.get(key) or {}
        dds[cfg["asset"]] = (t.get("show_dd"), "2-year high")
    for asset in ("BTC", "Gold", "S&P 500", "ZEC", "Robotics", "Nuclear", "Quantum", "Biotech"):
        dd, basis = dds.get(asset, (None, ""))
        h = head.get((asset, "bottom"))
        e = None
        if h and h.get("est") is not None and h.get("base") is not None and h["base"] < 1:
            e = max(0.0, (h["est"] - h["base"]) / (1 - h["base"]))
        today = min(1.0, e) if e is not None else 0.0
        p = pv.get(asset)
        p = p.get("dep") if p else None
        if dd is not None and float(dd) >= -0.005:
            start, held = date, 0.0
        elif asset in DEP_SEED12 and not (p and p.get("v") == 12):
            start, held = DEP_SEED12[asset]  # v12: levels replayed under the regraded tables
        elif p and "edge" in p:
            start, held = p["cycle_start"], max(p["target"], (p.get("gate") or {}).get("signal_target") or 0.0)
        elif asset in DEP_SEED:
            start, held = DEP_SEED[asset]
        else:
            start, held = "", 0.0
        target = round(max(today, held), 2)
        gate = None
        if asset == "S&P 500":
            pc = next((r.get("pace") for r in rows if r.get("signal_id") == "spx_pacing"), None)
            pp = (pv.get(asset) or {}).get("dep") or {}
            if pc is None and pp.get("gate"):
                gate = dict(pp["gate"], carried=True)
            elif pc is not None:
                if not pc["in_corr"]:
                    gate = {"in_corr": False, "confirmed": None, "pre": None}
                else:
                    same = pp.get("gate", {}).get("corr_start") == pc["corr_start"]
                    pre = pp["gate"]["pre"] if (same and pp["gate"].get("pre") is not None) else (pp.get("target", 0.0) if not pp.get("gate", {}).get("in_corr") else 0.0)
                    if not same and pc["corr_start"] == "2026-11-20":
                        pre = 0.0  # S&P target on 2026-11-19, the day before this correction began
                    gate = {"in_corr": True, "confirmed": pc["confirmed"], "pre": round(float(pre or 0.0), 2), "corr_start": pc["corr_start"],
                            "ftd": pc.get("ftd"), "rebound10": pc.get("rebound10"), "low": round(pc["low"], 2), "need10": round(pc["low"] * 1.10, 2)}
            if gate and gate.get("in_corr") and not gate.get("confirmed"):
                signal_target = target
                target = round(min(target, max(gate["pre"], 0.0)), 2)
                gate["signal_target"] = signal_target
        if e is None:
            why = "no tested odds: the signals give no reason to deploy"
        else:
            why = (f"odds {h['est']*100:.0f}% vs normal {h['base']*100:.0f}%: {e*100:.0f}% of the way from normal to certain" +
                   (f"; earlier in this decline it reached {held*100:.0f}% and the rule does not step back" if held > today + 1e-9 else ""))
        nxt = "fully in" if target >= 0.999 else ("rises only if the odds rise" if e is not None else "n/a")
        if gate and gate.get("in_corr") and not gate.get("confirmed"):
            why += f"; the signals point to {gate['signal_target']*100:.0f}%, held at {target*100:.0f}% until a follow-through day or a close above {gate['need10']:.0f} (10% off the low)"
            nxt = f"waiting for confirmation: moves to {gate['signal_target']*100:.0f}% on a follow-through day or a close above {gate['need10']:.0f}"
        elif gate and gate.get("in_corr") and gate.get("confirmed"):
            why += "; correction confirmed (" + ", ".join(x for x in [f"follow-through day {gate['ftd']}" if gate.get("ftd") else "", f"10% off the low {gate['rebound10']}" if gate.get("rebound10") else ""] if x) + ")"
        buy = DEP_BUY.get(asset)
        if buy:
            nxt += f" · buy with {buy['ticker']}" + (f" ({buy['name']}, {buy['ter']:.2f}%)" if buy["ter"] is not None else "")
        top = head.get((asset, "top"))
        if top:
            et = (top["est"] - top["base"]) / (1 - top["base"])
            sell = f"top odds {top['est']*100:.0f}% vs normal {top['base']*100:.0f}%: " + ("elevated, a trim is worth considering (untested as a rule)" if et >= 0.25 else "no reason to sell")
        else:
            sell = "none: no top signal with tested odds"
        d = {"target": target, "keep": round(1 - target, 2), "edge": None if e is None else round(e, 3), "today": round(today, 2), "held": held,
             "dd": None if dd is None else round(float(dd), 4), "dd_basis": basis, "cycle_start": start, "next": nxt, "sell": sell, "why": why,
             "test": DEP_TEST.get(asset, "") + " " + DEP_WF.get(asset, DEP_WF["_"]), "buy": DEP_BUY.get(asset), "gate": gate, "v": 12}
        out.append({"asset": asset, "side": "deploy", "signal_id": "dep_" + asset.lower().replace("&", "").replace(" ", ""), "signal": "Cash to have in",
                    "confidence": "", "weight": 0.0, "value": target, "value_text": f"{target*100:.0f}% in · {(1-target)*100:.0f}% kept back",
                    "dep": d, "trigger": "", "progress": None, "status": "", "source": "computed", "as_of": date, "note": DEP_VERDICT})
    return out

def main():
    raw = json.load(open(sys.argv[1]))
    out_dir = sys.argv[2]
    g = raw.get("gold", {})
    if g.get("gsr_spot"):  # v11: spot gold/silver ratio (Twelve Data or Alpha Vantage), as in the 1980+ retest; futures ratio kept as a cross-check
        if "gsr" in g:
            g["gsr_fut"] = g["gsr"]
        g["gsr"] = g["gsr_spot"]
    prev = []
    if len(sys.argv) > 3 and os.path.exists(sys.argv[3]):
        p = json.load(open(sys.argv[3]))
        prev = p.get("rows", p) if isinstance(p, dict) else p
    rows = v11(v8(audit7(v6(build(raw), raw)), raw), raw)
    rows += zec_rows(raw)
    rows += theme_rows(raw)
    rows += watch_rows(raw)
    rows = v12(rows)
    sc = scores(rows)
    rows += confluence(rows)
    rows += headline(rows)
    rows += briefs(rows)
    rows += deploy_rows(rows, raw, prev, raw["date"])
    rows += status_rows(raw)
    code = open(__file__).read()
    meta = [{"label": "compute_signals.py", "value": code, "type": "code", "lang": "python"},
            {"label": "Input", "value": json.dumps(raw)}]
    os.makedirs(out_dir, exist_ok=True)
    json.dump({"rows": rows, "meta": meta}, open(os.path.join(out_dir, "signals.json"), "w"))
    json.dump(history_row(raw["date"], rows, sc), open(os.path.join(out_dir, "history_row.json"), "w"))
    json.dump(changes(rows, prev, raw["date"]), open(os.path.join(out_dir, "changes.json"), "w"))
    for x in sc:
        print(x)

if __name__ == "__main__":
    main()
