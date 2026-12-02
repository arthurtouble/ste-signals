"""Macro regime page: fetch -> site/data/macro.json. Run from the repo root:
    python pipeline/macro.py
Separate from the signal engine: nothing here is read by engine/compute_signals.py or raw.json, and a
failure here never blocks the odds. A source that fails is carried forward from the last macro.json and
marked, never estimated. Every rule that labels a regime is written in RULES below and shown on the page."""
import json
import math
import os
import sys
import time
import traceback
from datetime import date, datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import sources as S  # noqa: E402
import macro_extra as X  # noqa: E402

OUT = os.path.join(ROOT, "site", "data", "macro.json")
STATE = os.path.join(ROOT, "state")
LOG = []

# ---------------------------------------------------------------- rules (fixed in advance, shown on the page)
RULES = {
    "inflation_bands": [[None, 2.0, "Below target"], [2.0, 3.0, "Near target"], [3.0, 5.0, "Elevated"], [5.0, None, "High"]],
    "inflation_direction": "Rising if core PCE over the last 3 months (annualized) is more than 0.3 points above its 12-month rate; falling if more than 0.3 below.",
    "policy_stance": "Real policy rate (effective fed funds minus core PCE, 12 months) compared with the Fed's own neutral real rate (long-run median dot minus 2%). Tight if more than 0.5 points above, loose if more than 0.5 below, otherwise neutral.",
    "growth": "Recession warning if the Sahm rule is 0.5 or more. Slowing if payrolls grew less than 50,000 a month over 3 months or the Atlanta Fed GDPNow estimate is under 1%. Otherwise expanding.",
    "stress": "Financial stress if the St. Louis Fed stress index is above 1, or the high-yield spread is above 6%, or the VIX is 30 or more.",
    "state": "Inflation crisis risk if core PCE is 3.5% or more, or headline CPI is 5% or more. Financial stress if the stress rule is on. Otherwise normal times.",
    "selloff": "Only when the S&P 500 is 10% or more below its all-time high. Panic: core PCE under 3% and the stress rule on, so the Fed has room to rescue. Inflation sell-off: core PCE 3% or more and no Fed cut in the last 3 months. Otherwise an ordinary correction.",
    "ladder": [[10, 25], [20, 50], [30, 75], [40, 100]],
    "stock_bond": "Stocks and bonds move together when the 6-month correlation of their daily returns is above zero. Context for the playbook, not a regime rule.",
    "taylor": "Taylor (1993) rule with the unemployment gap: neutral real rate + core PCE + 0.5 x (core PCE - 2) + 1.0 x (long-run unemployment - unemployment). Neutral real rate = long-run median dot - 2.",
}


def log(step, ok=True, err=None):
    LOG.append({"step": step, "ok": ok, **({"err": str(err)[:240]} if err else {})})
    print(("ok   " if ok else "FAIL ") + step + (f": {err}" if err else ""), flush=True)


# ---------------------------------------------------------------- series helpers (rows = [(iso date, float)])
_fred_cache = {}


def fred(sid, start="1990-01-01"):
    k = (sid, start)
    if k not in _fred_cache:
        time.sleep(0.25)  # FRED allows 120 requests a minute
        _fred_cache[k] = [(d, v) for d, v in S.fred(sid, start) if v is not None]
    return _fred_cache[k]


def D(s):
    return date.fromisoformat(s[:10])


def at_or_before(rows, d, tol_days=None):
    """Last observation on or before date d (iso or date)."""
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


FILLED = set()  # months filled for the indicator being built, e.g. "2025-10" (no CPI was published that month)


def month_at(idx, ym):
    """Value for month ym; a single missing month is filled with the geometric mean of its neighbours and
    recorded, the same rule as the main pipeline (features.Monthly)."""
    if ym in idx:
        return idx[ym]
    y, m = int(ym[:4]), int(ym[5:7])
    p = idx.get(f"{y if m > 1 else y - 1:04d}-{m - 1 if m > 1 else 12:02d}")
    n = idx.get(f"{y if m < 12 else y + 1:04d}-{m + 1 if m < 12 else 1:02d}")
    if p and n:
        FILLED.add(ym)
        return math.sqrt(p * n)
    return None


def yoy(rows, periods=None, days=365):
    """Percent change on a year earlier, for each observation. Monthly series use the same month a year back."""
    out = []
    idx = {r[0][:7]: r[1] for r in rows}
    first = min(idx) if idx else None
    for d, v in rows:
        if periods == "m":
            y = f"{int(d[:4]) - 1}{d[4:7]}"
            p = month_at(idx, y) if first and y > first else None
        else:
            b = at_or_before(rows, D(d) - timedelta(days=days), tol_days=10)
            p = b[1] if b else None
        if p:
            out.append((d, 100 * (v / p - 1)))
    return out


def ann(rows, months=3):
    """Annualized percent change over the last n months, monthly series."""
    idx = {r[0][:7]: r[1] for r in rows}
    out = []
    for d, v in rows:
        y, m = int(d[:4]), int(d[5:7]) - months
        while m <= 0:
            y, m = y - 1, m + 12
        k = f"{y:04d}-{m:02d}"
        p = month_at(idx, k) if k > min(idx) else None
        if p:
            out.append((d, 100 * ((v / p) ** (12 / months) - 1)))
    return out


def compound12(rows):
    """12-month change from a series of monthly changes quoted at annual rates."""
    out = []
    for i in range(11, len(rows)):
        f = 1.0
        for _, x in rows[i - 11:i + 1]:
            f *= (1 + x / 100) ** (1 / 12)
        out.append((rows[i][0], 100 * (f - 1)))
    return out


def monthly_avg(rows):
    m = {}
    for d, v in rows:
        m.setdefault(d[:7], []).append(v)
    return [(k + "-01", sum(v) / len(v)) for k, v in sorted(m.items())]


def weekly_last(rows):
    m = {}
    for d, v in rows:
        x = D(d)
        m[(x + timedelta(days=(4 - x.weekday()) % 7)).isoformat()] = (d, v)
    return [m[k] for k in sorted(m)]


def combine(a, b, f, tol_days=40):
    """f(a, b) at each date of a, using b's latest value on or before it."""
    out = []
    for d, v in a:
        r = at_or_before(b, d, tol_days)
        if r is not None:
            try:
                out.append((d, f(v, r[1])))
            except ZeroDivisionError:
                pass
    return out


def roll_sum(rows, n):
    return [(rows[i][0], sum(v for _, v in rows[i - n + 1:i + 1])) for i in range(n - 1, len(rows))]


def change(rows, n):
    return [(rows[i][0], rows[i][1] - rows[i - n][1]) for i in range(n, len(rows))]


def mean(rows, n):
    return [(rows[i][0], sum(v for _, v in rows[i - n + 1:i + 1]) / n) for i in range(n - 1, len(rows))]


def sig(x, n=4):
    if x is None or not math.isfinite(x):
        return None
    if x == 0:
        return 0
    return round(x, max(0, n - 1 - int(math.floor(math.log10(abs(x))))))


def spark(rows, freq):
    """Trim history for the small chart: 5 years of weekly points for daily/weekly data, 15 years monthly, 30 years quarterly."""
    if not rows:
        return []
    last = D(rows[-1][0])
    if freq in ("d", "w"):
        rows = weekly_last([r for r in rows if D(r[0]) >= last - timedelta(days=5 * 365)])
    elif freq == "m":
        rows = [r for r in rows if D(r[0]) >= last - timedelta(days=15 * 365)]
    else:
        rows = [r for r in rows if D(r[0]) >= last - timedelta(days=30 * 365)]
    return [[d, sig(v)] for d, v in rows]


# ---------------------------------------------------------------- indicator catalogue
# group, priority, id, name, what it tells you, Foundations link, source label, source url, unit, freq, compute()
G = {
    "inflation": "Inflation regime", "fed": "The Fed", "treasury": "Treasury watch", "money": "Money, credit and liquidity", "debt": "Government debt and repression",
    "scarce": "Scarce assets and inflation protection", "global": "Dollar and global", "playbook": "Playbook",
}
FREDURL = "https://fred.stlouisfed.org/series/"
CAT = []


def ind(group, pri, iid, name, what, thesis, src, url, unit, freq, fn, dec=1, better=None, note=None):
    CAT.append(dict(group=group, pri=pri, id=iid, name=name, what=what, thesis=thesis, src=src, url=url, unit=unit, freq=freq,
                    fn=fn, dec=dec, better=better, note=note))


T_GOV = "Governments rescue panics, not inflation."
T_INF = "Inflation is one of the easiest ways for governments to reduce the burden of their debt."
T_MONEY = "Banks create money every time they lend. The money supply almost never shrinks."
T_FED = "The Fed creates money by buying bonds, mainly during crises."
T_REPR = "A government this deep in debt has every reason to keep borrowing costs below inflation."
T_UNIT = "A gain in dollars isn't always a gain in wealth."
T_CB = "The banks that print money are buying gold."
T_SYS = "Own across systems: what one country takes, another protects."
T_SHOCK = "In an inflation crisis, stocks and bonds can fall together. Against inflation, own assets whose income rises with prices."

# Inflation
ind("inflation", "A", "cpi_long", "CPI inflation since 1914", "Yearly change in consumer prices since 1914. The long chart shades each month by its inflation band, so you can see whether we live in a 1970s or a 2010s world.",
    T_INF, "BLS via FRED (CPIAUCNS)", FREDURL + "CPIAUCNS", "%", "m", lambda: yoy(fred("CPIAUCNS", "1913-01-01"), "m"))
ind("inflation", "A", "core_pce", "Core PCE inflation", "The Fed's target measure (2%), excluding food and energy. 12 months; the 3-month annualized rate shows turns early.",
    T_GOV, "BEA via FRED (PCEPILFE)", FREDURL + "PCEPILFE", "%", "m", lambda: yoy(fred("PCEPILFE", "1959-01-01"), "m"), dec=2,
    better="low")
ind("inflation", "A", "core_pce_3m", "Core PCE, last 3 months annualized", "Recent pace of underlying inflation. Above the 12-month rate means inflation is speeding up.",
    T_GOV, "BEA via FRED (PCEPILFE)", FREDURL + "PCEPILFE", "%", "m", lambda: ann(fred("PCEPILFE", "1959-01-01"), 3), dec=2, better="low")
ind("inflation", "A", "pce", "PCE inflation", "All consumer prices as the Fed measures them.", T_GOV, "BEA via FRED (PCEPI)", FREDURL + "PCEPI", "%", "m",
    lambda: yoy(fred("PCEPI", "1959-01-01"), "m"), dec=2, better="low")
ind("inflation", "A", "cpi", "CPI inflation", "The headline number markets react to on release day.", T_INF, "BLS via FRED (CPIAUCSL)", FREDURL + "CPIAUCSL", "%", "m",
    lambda: yoy(fred("CPIAUCSL", "1990-01-01"), "m"), dec=2, better="low")
ind("inflation", "A", "core_cpi", "Core CPI inflation", "CPI without food and energy.", T_INF, "BLS via FRED (CPILFESL)", FREDURL + "CPILFESL", "%", "m",
    lambda: yoy(fred("CPILFESL", "1990-01-01"), "m"), dec=2, better="low")
ind("inflation", "A", "median_cpi", "Median CPI", "Cleveland Fed: the middle price change, so one-off jumps don't distort the trend.", T_INF,
    "Cleveland Fed via FRED (MEDCPIM158SFRBCLE, 12 months compounded)", FREDURL + "MEDCPIM158SFRBCLE", "%", "m", lambda: compound12(fred("MEDCPIM158SFRBCLE")), dec=2, better="low")
ind("inflation", "A", "trim_pce", "Trimmed-mean PCE", "Dallas Fed: drops the biggest rises and falls each month.", T_INF,
    "Dallas Fed via FRED (PCETRIM12M159SFRBDAL)", FREDURL + "PCETRIM12M159SFRBDAL", "%", "m", lambda: fred("PCETRIM12M159SFRBDAL"), dec=2, better="low")
ind("inflation", "A", "be5", "5-year breakeven inflation", "What bond markets expect inflation to average over 5 years.", T_GOV,
    "Treasury via FRED (T5YIE)", FREDURL + "T5YIE", "%", "d", lambda: fred("T5YIE", "2015-01-01"), dec=2)
ind("inflation", "A", "fwd5y5", "5-year, 5-year forward inflation", "Market inflation expectations for years 6 to 10. If this drifts up, the Fed is losing credibility.",
    T_GOV, "Treasury via FRED (T5YIFR)", FREDURL + "T5YIFR", "%", "d", lambda: fred("T5YIFR", "2015-01-01"), dec=2)
ind("inflation", "A", "mich", "Household inflation expectations (1 year)", "University of Michigan survey.", T_GOV,
    "University of Michigan via FRED (MICH)", FREDURL + "MICH", "%", "m", lambda: fred("MICH", "1990-01-01"))
ind("inflation", "B", "sticky", "Sticky-price CPI", "Atlanta Fed: prices that change slowly (rent, insurance). A rise here lasts.", T_INF,
    "Atlanta Fed via FRED (CORESTICKM159SFRBATL)", FREDURL + "CORESTICKM159SFRBATL", "%", "m", lambda: fred("CORESTICKM159SFRBATL"), dec=2, better="low")
ind("inflation", "B", "shelter", "Shelter inflation", "Rent and owners' equivalent rent: about a third of CPI.", T_INF,
    "BLS via FRED (CUSR0000SAH1)", FREDURL + "CUSR0000SAH1", "%", "m", lambda: yoy(fred("CUSR0000SAH1"), "m"), better="low")
ind("inflation", "B", "supercore", "Services excluding shelter", "Services prices without rent, the part the Fed has watched most closely since 2022.", T_INF,
    "BLS via FRED (CUSR0000SASL2RS)", FREDURL + "CUSR0000SASL2RS", "%", "m", lambda: yoy(fred("CUSR0000SASL2RS"), "m"), better="low")
ind("inflation", "B", "ahe", "Average hourly earnings", "Pay growth, from the monthly jobs report.", T_INF, "BLS via FRED (CES0500000003)", FREDURL + "CES0500000003",
    "%", "m", lambda: yoy(fred("CES0500000003", "2006-01-01"), "m"))
ind("inflation", "B", "eci", "Employment cost index", "Wages and benefits, the Fed's preferred pay measure.", T_INF, "BLS via FRED (ECIALLCIV)", FREDURL + "ECIALLCIV",
    "%", "q", lambda: yoy(fred("ECIALLCIV", "2001-01-01"), days=365))
ind("inflation", "B", "wage_tracker", "Atlanta Fed wage growth tracker", "Median pay growth for the same people a year apart.", T_INF,
    "Atlanta Fed via FRED (FRBATLWGT3MMAUMHWGO)", FREDURL + "FRBATLWGT3MMAUMHWGO", "%", "m", lambda: fred("FRBATLWGT3MMAUMHWGO"))
ind("inflation", "C", "expinf1", "Cleveland Fed expected inflation, 1 year", "Model estimate from bonds, surveys and swaps.", T_GOV,
    "Cleveland Fed via FRED (EXPINF1YR)", FREDURL + "EXPINF1YR", "%", "m", lambda: fred("EXPINF1YR"), dec=2)
ind("inflation", "C", "expinf10", "Cleveland Fed expected inflation, 10 years", "Long-run version of the same model.", T_GOV,
    "Cleveland Fed via FRED (EXPINF10YR)", FREDURL + "EXPINF10YR", "%", "m", lambda: fred("EXPINF10YR"), dec=2)

# The Fed
ind("fed", "A", "effr", "Effective fed funds rate", "The Fed's policy rate, as actually traded.", T_FED, "NY Fed via FRED (EFFR)", FREDURL + "EFFR", "%", "d",
    lambda: fred("EFFR", "2015-01-01"), dec=2)
ind("fed", "A", "real_policy", "Real policy rate", "Fed funds minus core PCE inflation. Above the neutral real rate means the Fed is squeezing.", T_GOV,
    "Calculated: FRED EFFR and PCEPILFE", FREDURL + "EFFR", "%", "m",
    lambda: combine(monthly_avg(fred("DFF", "1990-01-01")), yoy(fred("PCEPILFE", "1959-01-01"), "m"), lambda a, b: a - b), dec=2)
ind("fed", "A", "unrate", "Unemployment rate", "The jobs half of the Fed's mandate.", T_GOV, "BLS via FRED (UNRATE)", FREDURL + "UNRATE", "%", "m",
    lambda: fred("UNRATE", "1990-01-01"), better="low")
ind("fed", "A", "payrolls", "Payroll growth, 3-month average", "Jobs added per month, in thousands.", T_GOV, "BLS via FRED (PAYEMS)", FREDURL + "PAYEMS", "k", "m",
    lambda: mean(change(fred("PAYEMS", "2005-01-01"), 1), 3), dec=0, better="high")
ind("fed", "A", "openings", "Job openings per unemployed person", "Above 1 means more jobs than job seekers: a tight labor market.", T_GOV,
    "BLS via FRED (JTSJOL, UNEMPLOY)", FREDURL + "JTSJOL", "x", "m", lambda: combine(fred("JTSJOL", "2001-01-01"), fred("UNEMPLOY", "2001-01-01"), lambda a, b: a / b, 5), dec=2)
ind("fed", "A", "claims", "Jobless claims, 4-week average", "New unemployment claims, in thousands. The fastest labor signal.", T_GOV, "Labor Dept via FRED (ICSA)", FREDURL + "ICSA",
    "k", "w", lambda: [(d, v / 1000) for d, v in mean(fred("ICSA", "2015-01-01"), 4)], dec=0, better="low")
ind("fed", "A", "mkt_path", "Market path: 2-year yield minus fed funds", "Below zero: markets expect cuts over two years. Above zero: hikes.", T_FED,
    "Treasury and NY Fed via FRED (DGS2, EFFR)", FREDURL + "DGS2", "%", "d",
    lambda: combine(fred("DGS2", "2015-01-01"), fred("EFFR", "2015-01-01"), lambda a, b: a - b, 5), dec=2)
ind("fed", "B", "taylor_gap", "Policy rate minus Taylor rule", "Positive: policy is tighter than a simple rule suggests. Negative: looser.", T_GOV,
    "Calculated: FRED EFFR, PCEPILFE, UNRATE, SEP long-run medians", FREDURL + "EFFR", "%", "m", lambda: X.taylor_gap(fred), dec=2)
ind("fed", "B", "gdpnow", "GDPNow", "Atlanta Fed estimate of this quarter's growth (annualized).", T_GOV, "Atlanta Fed via FRED (GDPNOW)", FREDURL + "GDPNOW", "%", "q",
    lambda: fred("GDPNOW", "2014-01-01"), better="high")
ind("fed", "B", "sahm", "Sahm rule", "Recession alarm: 0.5 or more has marked every US recession since 1970.", T_GOV, "FRED (SAHMREALTIME)", FREDURL + "SAHMREALTIME",
    "pts", "m", lambda: fred("SAHMREALTIME", "1990-01-01"), dec=2, better="low")
ind("fed", "B", "fed_bs", "Fed balance sheet, 13-week change", "Positive: the Fed is adding money (QE). Negative: draining it (QT).", T_FED,
    "Federal Reserve H.4.1 via FRED (WALCL)", FREDURL + "WALCL", "$bn", "w", lambda: [(d, v / 1000) for d, v in change(fred("WALCL", "2008-01-01"), 13)], dec=0)

# Money, credit and liquidity
ind("money", "A", "m2", "Money supply (M2), yearly growth", "How fast the dollar supply is growing. Below zero has happened once since 1960.", T_MONEY,
    "Federal Reserve via FRED (M2SL)", FREDURL + "M2SL", "%", "m", lambda: yoy(fred("M2SL", "1959-01-01"), "m"))
ind("money", "A", "m2_level", "Money supply (M2)", "Total dollars in checking, savings and money funds, in trillions.", T_MONEY, "Federal Reserve via FRED (M2SL)", FREDURL + "M2SL",
    "$tn", "m", lambda: [(d, v / 1000) for d, v in fred("M2SL", "1959-01-01")], dec=2)
ind("money", "A", "m2_real", "Real money supply, yearly growth", "M2 after inflation.", T_MONEY, "Federal Reserve via FRED (M2REAL)", FREDURL + "M2REAL", "%", "m",
    lambda: yoy(fred("M2REAL", "1959-01-01"), "m"))
ind("money", "A", "bank_credit", "Bank credit, yearly growth", "Banks creating money by lending and buying securities.", T_MONEY, "Federal Reserve H.8 via FRED (TOTBKCR)",
    FREDURL + "TOTBKCR", "%", "w", lambda: yoy(fred("TOTBKCR", "2000-01-01")))
ind("money", "A", "net_liq", "Fed net liquidity", "Fed balance sheet minus the Treasury's cash account minus reverse repos, in trillions. A rule of thumb, not a tested signal.", T_FED,
    "Federal Reserve via FRED (WALCL, WTREGEN, RRPONTSYD)", FREDURL + "WALCL", "$tn", "w", lambda: X.net_liquidity(fred), dec=2)
ind("money", "A", "reserves", "Bank reserves at the Fed", "Cash banks hold at the Fed, in trillions. Too low and money markets seize up, as in 2019.", T_FED,
    "Federal Reserve via FRED (WRESBAL)", FREDURL + "WRESBAL", "$tn", "w", lambda: [(d, v / 1e6) for d, v in fred("WRESBAL", "2008-01-01")], dec=2)
ind("money", "B", "sloos", "Banks tightening loan standards", "Net share of banks making business loans harder to get. Usually turns before credit does.", T_MONEY,
    "Fed loan officer survey via FRED (DRTSCILM)", FREDURL + "DRTSCILM", "%", "q", lambda: fred("DRTSCILM", "1990-01-01"), dec=1, better="low")
ind("money", "B", "discount", "Fed emergency lending to banks", "Primary credit (discount window), in billions. A jump marks a rescue in progress.", T_GOV,
    "Federal Reserve via FRED (WLCFLPCL)", FREDURL + "WLCFLPCL", "$bn", "w", lambda: [(d, v / 1000) for d, v in fred("WLCFLPCL", "2008-01-01")], dec=1, better="low")
ind("money", "B", "nfci", "Financial conditions (Chicago Fed)", "Below zero: money is easier than average. Above zero: tighter.", T_GOV, "Chicago Fed via FRED (NFCI)", FREDURL + "NFCI",
    "index", "w", lambda: fred("NFCI", "1990-01-01"), dec=2, better="low")
ind("money", "B", "stlfsi", "Financial stress (St. Louis Fed)", "Zero is normal. Above 1 is real stress.", T_GOV, "St. Louis Fed via FRED (STLFSI4)", FREDURL + "STLFSI4",
    "index", "w", lambda: fred("STLFSI4", "1994-01-01"), dec=2, better="low")
ind("money", "B", "hy", "High-yield credit spread", "Extra yield on junk bonds. Panics show up here first.", T_GOV, "ICE BofA via FRED (BAMLH0A0HYM2)", FREDURL + "BAMLH0A0HYM2",
    "%", "d", lambda: fred("BAMLH0A0HYM2", "1997-01-01"), dec=2, better="low")
ind("money", "B", "ebp", "Excess bond premium", "Fed measure of credit-market fear beyond default risk. Already used by the odds; shown here as a chart.", T_GOV,
    "Federal Reserve", "https://www.federalreserve.gov/econres/notes/feds-notes/updating-the-recession-risk-and-the-excess-bond-premium-20161006.html",
    "%", "m", lambda: X.ebp_series(), dec=2, better="low")
ind("money", "C", "dsr", "Household debt service", "Share of household income going to debt payments.", T_MONEY, "Federal Reserve via FRED (TDSP)", FREDURL + "TDSP",
    "%", "q", lambda: fred("TDSP", "1980-01-01"), better="low")
ind("money", "C", "corp_debt", "Business debt to GDP", "Debt of non-financial companies as a share of the economy.", T_MONEY, "Federal Reserve Z.1 via FRED (BCNSDODNS, GDP)",
    FREDURL + "BCNSDODNS", "%", "q", lambda: combine(fred("BCNSDODNS", "1980-01-01"), fred("GDP", "1980-01-01"), lambda a, b: 100 * a / 1000 / b, 100))

# Government debt and repression
ind("debt", "A", "real_tbill", "Real T-bill rate", "3-month Treasury bill yield minus CPI inflation. Below zero: cash loses to prices.", T_REPR,
    "Calculated: FRED DTB3 and CPIAUCSL", FREDURL + "DTB3", "%", "m",
    lambda: combine(monthly_avg(fred("DTB3", "1990-01-01")), yoy(fred("CPIAUCSL", "1990-01-01"), "m"), lambda a, b: a - b, 5), dec=2, better="high")
ind("debt", "A", "real10", "Real 10-year yield", "What a 10-year inflation-linked bond pays above inflation.", T_REPR, "Treasury via FRED (DFII10)", FREDURL + "DFII10", "%", "d",
    lambda: fred("DFII10", "2003-01-01"), dec=2)
ind("debt", "A", "interest_receipts", "Interest as a share of federal tax receipts", "How much of every federal tax dollar goes to interest.", T_INF,
    "BEA via FRED (A091RC1Q027SBEA, W006RC1Q027SBEA)", FREDURL + "A091RC1Q027SBEA", "%", "q",
    lambda: combine(fred("A091RC1Q027SBEA", "1960-01-01"), fred("W006RC1Q027SBEA", "1960-01-01"), lambda a, b: 100 * a / b, 100), better="low")
ind("debt", "A", "interest_defense", "Interest vs defense spending", "Federal interest paid divided by national defense spending. Above 1: more on interest than the military.", T_INF,
    "BEA via FRED (A091RC1Q027SBEA, FDEFX)", FREDURL + "FDEFX", "x", "q",
    lambda: combine(fred("A091RC1Q027SBEA", "1960-01-01"), fred("FDEFX", "1960-01-01"), lambda a, b: a / b, 100), dec=2, better="low")
ind("debt", "A", "debt_gdp", "Federal debt to GDP", "All federal debt as a share of the economy.", T_INF, "Treasury and BEA via FRED (GFDEGDQ188S)", FREDURL + "GFDEGDQ188S",
    "%", "q", lambda: fred("GFDEGDQ188S", "1966-01-01"), dec=0, better="low")
ind("debt", "A", "debt_public_gdp", "Debt held by the public to GDP", "Debt owed to outside investors, including the Fed, as a share of the economy.", T_INF,
    "Treasury and BEA via FRED (FYGFDPUN, GDP)", FREDURL + "FYGFDPUN", "%", "q",
    lambda: combine(fred("FYGFDPUN", "1970-01-01"), fred("GDP", "1970-01-01"), lambda a, b: 100 * a / 1000 / b, 100), dec=0, better="low")
ind("treasury", "B", "debt_penny", "Total public debt", "Today's debt, in trillions.", T_INF, "US Treasury Fiscal Data (Debt to the Penny)",
    "https://fiscaldata.treasury.gov/datasets/debt-to-the-penny/", "$tn", "d", lambda: X.debt_penny(), dec=2)
ind("debt", "B", "deficit", "Deficit, last 12 months, % of GDP", "Federal borrowing per year as a share of the economy.", T_INF,
    "Treasury via FRED (MTSDS133FMS, GDP)", FREDURL + "MTSDS133FMS", "%", "m",
    lambda: combine(roll_sum(fred("MTSDS133FMS", "1990-01-01"), 12), fred("GDP", "1990-01-01"), lambda a, b: -100 * a / 1000 / b, 120), better="low")
ind("debt", "B", "avg_rate_gap", "Average rate on the debt minus inflation", "What the Treasury pays on all its marketable debt, minus CPI inflation. Below zero: lenders are quietly paying.", T_REPR,
    "US Treasury Fiscal Data (Average Interest Rates) and FRED CPIAUCSL", "https://fiscaldata.treasury.gov/datasets/average-interest-rates-treasury-securities/",
    "%", "m", lambda: X.avg_rate_gap(fred), dec=2, better="high")
ind("treasury", "A", "term_premium", "10-year term premium", "Extra yield investors demand to lock money up for 10 years. Rising: lenders are nervous about long-term debt.", T_INF,
    "Kim-Wright model via FRED (THREEFYTP10)", FREDURL + "THREEFYTP10", "%", "d", lambda: fred("THREEFYTP10", "1990-01-01"), dec=2)
ind("treasury", "B", "fed_share", "Fed's share of public debt", "Treasuries held by the Fed as a share of debt held by the public.", T_FED,
    "Federal Reserve via FRED (TREAST) and Treasury Fiscal Data", FREDURL + "TREAST", "%", "w",
    lambda: X.fed_share(fred))
ind("treasury", "C", "auction", "10-year auction demand", "Bid-to-cover at the latest 10-year Treasury auction. Lower means weaker demand.", T_INF,
    "US Treasury Fiscal Data (auctions)", "https://fiscaldata.treasury.gov/datasets/treasury-securities-auctions-data/", "x", "m", lambda: X.auctions(), dec=2, better="high")
ind("treasury", "C", "stables", "Stablecoin supply", "Dollar stablecoins outstanding, in billions. The 2025 US law makes them hold cash and T-bills, so growth is new demand for government debt.", T_INF,
    "DefiLlama", "https://defillama.com/stablecoins", "$bn", "d", lambda: X.stablecoins(), dec=0)

# Scarce assets
ind("scarce", "A", "spx_gold", "S&P 500 priced in gold", "Stock index divided by the gold price (price only, no dividends). Falling: stocks are losing to gold.", T_UNIT,
    "FMP / FRED S&P 500 and Twelve Data gold", "https://ste.fund/about/#2-how-to-invest", "oz", "d", lambda: X.ratio("spx", "gold"), dec=2)
ind("scarce", "A", "gold", "Gold price", "Spot gold in dollars per ounce.", T_CB, "Twelve Data (XAU/USD)", "https://twelvedata.com", "$", "d", lambda: X.px("gold"), dec=0)
ind("scarce", "B", "homes_gold", "US homes priced in gold", "Case-Shiller home price index divided by the gold price (index points per ounce).", T_UNIT, "S&P Case-Shiller via FRED and Twelve Data gold",
    FREDURL + "CSUSHPINSA", "index", "m", lambda: X.homes_gold(fred), dec=3)
ind("scarce", "B", "btc_gold", "Bitcoin priced in gold", "Ounces of gold per bitcoin.", T_UNIT, "Twelve Data (BTC/USD, XAU/USD)", "https://twelvedata.com", "oz", "d",
    lambda: X.ratio("btc", "gold"), dec=1)
ind("scarce", "B", "gold_real", "Gold vs the real 10-year yield", "Gold used to fall when real yields rose. Since 2022 it hasn't, which is the central-bank buying story.", T_CB,
    "Twelve Data gold and FRED DFII10", FREDURL + "DFII10", "$", "d", lambda: X.px("gold"), dec=0, note="two")
ind("scarce", "B", "cb_gold", "Central bank gold buying", "Tonnes bought by central banks last quarter.", T_CB, "World Gold Council, Gold Demand Trends",
    "https://www.gold.org/goldhub/research/gold-demand-trends", "t", "q", lambda: X.cb_gold(), dec=0, better="high")
ind("scarce", "B", "commod", "Broad commodities", "Commodity index fund (DBC): energy, metals and crops. Yearly change.", T_SHOCK, "Twelve Data (DBC)", "https://twelvedata.com", "%", "d",
    lambda: yoy(X.px("dbc")), dec=1)
ind("scarce", "B", "oil", "Oil (WTI)", "Dollars per barrel.", T_SHOCK, "EIA via FRED (DCOILWTICO); latest days from Twelve Data (WTI/USD)", FREDURL + "DCOILWTICO", "$", "d", lambda: X.oil(fred), dec=1)
ind("scarce", "B", "copper", "Copper", "Dollars per tonne, monthly.", T_SHOCK, "IMF via FRED (PCOPPUSDM)", FREDURL + "PCOPPUSDM", "$", "m", lambda: fred("PCOPPUSDM", "1990-01-01"), dec=0)
ind("scarce", "C", "mortgage", "30-year mortgage rate", "What it costs to borrow against a home.", T_MONEY, "Freddie Mac via FRED (MORTGAGE30US)", FREDURL + "MORTGAGE30US", "%", "w",
    lambda: fred("MORTGAGE30US", "1990-01-01"), dec=2)
ind("scarce", "C", "home_income", "Home price to income", "Median new-home price divided by median household income.", T_UNIT, "Census via FRED (MSPUS, MEHOINUSA646N)", FREDURL + "MSPUS",
    "x", "q", lambda: combine(fred("MSPUS", "1984-01-01"), fred("MEHOINUSA646N", "1984-01-01"), lambda a, b: a / b, 800), dec=1, better="low")

# Dollar and global
ind("global", "B", "usd_share", "Dollar share of world reserves", "Share of central banks' known currency reserves held in dollars.", T_SYS, "IMF COFER",
    "https://data.imf.org/en/datasets/IMF.STA:COFER", "%", "q", lambda: X.cofer(), dec=1)
ind("global", "B", "dollar", "Broad dollar index", "The dollar against the currencies of US trading partners. A sharp rise tightens money worldwide.", T_SYS,
    "Federal Reserve via FRED (DTWEXBGS)", FREDURL + "DTWEXBGS", "index", "d", lambda: fred("DTWEXBGS", "2006-01-01"), dec=1)
ind("global", "C", "epu", "US economic policy uncertainty", "Newspaper-based index, 30-day average. 100 is the long-run norm.", T_SYS, "Baker, Bloom and Davis via FRED (USEPUINDXD)",
    FREDURL + "USEPUINDXD", "index", "d", lambda: mean(fred("USEPUINDXD", "2000-01-01"), 30), dec=0, better="low")
ind("global", "C", "gpr", "Geopolitical risk", "Caldara-Iacoviello index of war and terror news, monthly. 100 is the 1985 to 2019 average.", T_SYS,
    "Caldara and Iacoviello", "https://www.matteoiacoviello.com/gpr.htm", "index", "m", lambda: X.gpr(), dec=0, better="low")

# Treasury watch: how the debt is financed
ind("treasury", "A", "bill_share", "Bills as a share of marketable debt", "Short-term bills as a share of all marketable Treasury debt. More bills means less long debt for markets to absorb, which holds long yields down, and more debt to roll over.", T_REPR,
    "US Treasury Fiscal Data (Monthly Statement of the Public Debt)", "https://fiscaldata.treasury.gov/datasets/monthly-statement-public-debt/", "%", "m", lambda: X.bill_share(), dec=1)
ind("treasury", "A", "tga", "Treasury cash at the Fed (TGA)", "The Treasury's checking account at the Fed, in billions. When it fills up, money is drained from banks; when it is spent down, money flows back.", T_FED,
    "US Treasury Fiscal Data (Daily Treasury Statement)", "https://fiscaldata.treasury.gov/datasets/daily-treasury-statement/", "$bn", "d", lambda: X.tga(), dec=0)
ind("treasury", "A", "debt_headroom", "Room left under the debt limit", "The statutory debt limit minus debt subject to it, in trillions. At zero, the Treasury must use special measures until Congress acts.", T_INF,
    "US Treasury Fiscal Data (Daily Treasury Statement, table III-C)", "https://fiscaldata.treasury.gov/datasets/daily-treasury-statement/", "$tn", "d", lambda: X.debt_headroom(), dec=2)
ind("treasury", "B", "foreign_share", "Foreign holders' share of public debt", "Treasuries held by foreign governments and investors as a share of debt held by the public.", T_SYS,
    "Treasury via FRED (FDHBFIN, FYGFDPUN)", FREDURL + "FDHBFIN", "%", "q", lambda: X.foreign_share(fred), dec=1)

# Playbook context
ind("playbook", "A", "stock_bond", "Stocks and bonds moving together",
    "Correlation of daily S&P 500 and long Treasury (TLT) returns over the last 6 months, from -1 to 1. Below zero, bonds rise when stocks fall and cushion a portfolio. Above zero, they fall together, as in 2022.",
    T_SHOCK, "Twelve Data (TLT) and the S&P 500 closes used for the odds", "https://twelvedata.com/", "", "m", lambda: X.stock_bond(), dec=2)
ind("playbook", "C", "cape", "Shiller CAPE", "Price divided by 10 years of average earnings, after inflation. Context only: we don't time the market.", T_UNIT,
    "Robert Shiller (calculated from his price, earnings and CPI columns)", "https://shillerdata.com/", "x", "m", lambda: X.cape(), dec=1)
ind("playbook", "C", "ecy", "Excess CAPE yield", "Stock earnings yield (1 / CAPE) minus the real 10-year yield. Lower means stocks pay less over bonds.", T_UNIT,
    "Robert Shiller and FRED (DFII10)", "https://shillerdata.com/", "%", "m", lambda: X.ecy(fred), dec=2, better="high")


# Daily FRED series kept for the Signal Brief (id: (name, original publisher)).
BRIEF_SERIES = {
    "DGS2": ("2-year Treasury yield", "Treasury via FRED"),
    "DGS10": ("10-year Treasury yield", "Treasury via FRED"),
    "DGS30": ("30-year Treasury yield", "Treasury via FRED"),
    "DFII10": ("10-year real yield (TIPS)", "Treasury via FRED"),
    "T5YIE": ("5-year breakeven inflation", "Treasury via FRED"),
    "T10YIE": ("10-year breakeven inflation", "Treasury via FRED"),
    "SOFR": ("Secured overnight financing rate", "NY Fed via FRED"),
    "EFFR": ("Effective fed funds rate", "NY Fed via FRED"),
    "BAMLH0A0HYM2": ("High-yield spread (OAS)", "ICE BofA via FRED"),
    "BAMLC0A0CM": ("Investment-grade spread (OAS)", "ICE BofA via FRED"),
    "RRPONTSYD": ("Overnight reverse repo", "NY Fed via FRED"),
    "WTREGEN": ("Treasury General Account (weekly)", "Federal Reserve H.4.1 via FRED"),
    "WRESBAL": ("Bank reserves (weekly)", "Federal Reserve H.4.1 via FRED"),
}
BRIEF_DAYS, BRIEF_KEEP = 60, 15

# ---------------------------------------------------------------- build
FRESH = {"d": 10, "w": 16, "m": 75, "q": 200}


def summarize(spec, rows):
    rows = [(d, v) for d, v in rows if v is not None and math.isfinite(v)]
    if not rows:
        raise RuntimeError("no data")
    d, v = rows[-1]
    prev = rows[-2] if len(rows) > 1 else None
    ya = at_or_before(rows, D(d) - timedelta(days=365), tol_days=45)
    age = (datetime.now(timezone.utc).date() - D(d)).days
    lag = {"q": 120, "m": 45}.get(spec["freq"], 0)  # monthly/quarterly data are dated by reference period
    return {"value": sig(v, 6), "date": d, "prev": sig(prev[1], 6) if prev else None, "prev_date": prev[0] if prev else None,
            "year_ago": sig(ya[1], 6) if ya else None, "spark": spark(rows, spec["freq"]),
            "status": "stale" if age > FRESH[spec["freq"]] + lag else "ok", "checks": sanity(rows)}


def sanity(rows):
    """Automatic checks on the latest value against the series' own history. A flag never changes the value:
    the page shows it with a warning and keeps it out of the biggest moves until someone looks."""
    out = []
    if len(rows) < 30:
        return out
    hist, v = [x for _, x in rows[:-1]], rows[-1][1]
    steps = [abs(b - a) for a, b in zip(hist, hist[1:])]
    big = max(steps) if steps else 0
    if big and abs(v - hist[-1]) > 1.5 * big:
        out.append("jump: the latest change is more than 1.5 times the largest change in its history")
    lo, hi = min(hist), max(hist)
    pad = 0.5 * (hi - lo)
    if hi > lo and (v < lo - pad or v > hi + pad):
        out.append("range: the latest value is far outside its historical range")
    return out


HIST = os.path.join(STATE, "macro_look_history.json")
TRACK = [("state", "Regime"), ("inflation", "Inflation"), ("inflation_dir", "Inflation direction"), ("policy", "Policy stance"),
         ("fed_move", "The Fed"), ("growth", "Growth"), ("stress", "Financial stress"), ("selloff", "Sell-off"), ("fall", "S&P 500 from its high")]


def snapshot(look, specials):
    p = look["pieces"]
    spx = next((r for r in ((specials.get("ladder") or {}).get("rows") or []) if r["key"] == "spx"), None)
    return {"state": p.get("state"), "inflation": p.get("inflation"), "inflation_dir": p.get("inflation_dir"), "policy": p.get("policy"),
            "fed_move": p.get("fed_move"), "growth": p.get("growth"), "stress": "on" if p.get("stress") else "off",
            "selloff": (p.get("selloff") or {}).get("label") or "none", "fall": fall_band(spx["dd"]) if spx else None}


def fall_band(dd):
    for lim in (40, 30, 20, 10):
        if -dd >= lim:
            return f"{lim}% or more below"
    return "less than 10% below"


def remember(look, specials):
    """Save today's labels (one entry per day, the latest run wins) and list what differs from a week earlier."""
    try:
        hist = json.load(open(HIST))
    except Exception:  # noqa: BLE001
        hist = []
    today_ = datetime.now(timezone.utc).date().isoformat()
    snap = {"date": today_, **snapshot(look, specials)}
    hist = [h for h in hist if h["date"] != today_] + [snap]
    hist = sorted(hist, key=lambda h: h["date"])[-400:]
    with open(HIST, "w") as f:
        json.dump(hist, f, indent=0)
    # for each label, when it last changed and what it was before (only once the history shows a change)
    last = {}
    for k, _ in TRACK:
        for a, b in zip(hist[-2::-1], hist[::-1]):
            if a.get(k) is not None and a.get(k) != snap.get(k):
                last[k] = {"date": b["date"], "from": a.get(k)}
                break
    cut = (D(today_) - timedelta(days=7)).isoformat()
    old = [h for h in hist if h["date"] <= cut]
    if not old:
        return {"since": None, "first": hist[0]["date"], "items": [], "last": last}
    base = old[-1]
    items = [{"key": k, "what": name, "from": base.get(k), "to": snap.get(k)} for k, name in TRACK
             if base.get(k) is not None and snap.get(k) is not None and base.get(k) != snap.get(k)]
    return {"since": base["date"], "items": items, "last": last}


def main():
    t0 = time.time()
    old = {}
    try:
        old = json.load(open(OUT))
    except Exception:  # noqa: BLE001
        pass
    old_ind = {i["id"]: i for i in old.get("indicators", [])}
    X.init(fred, log)

    inds = []
    for spec in CAT:
        meta = {k: spec[k] for k in ("group", "pri", "id", "name", "what", "thesis", "src", "url", "unit", "freq", "dec", "better", "note")}
        try:
            FILLED.clear()
            rows = spec["fn"]()
            got = summarize(spec, rows)
            if FILLED:
                got["filled"] = sorted(FILLED)
            inds.append({**meta, **got})
            log(spec["id"])
        except Exception as e:  # noqa: BLE001
            log(spec["id"], False, e)
            o = old_ind.get(spec["id"])
            if o and o.get("value") is not None:
                inds.append({**o, **meta, "status": "carried"})
            else:
                inds.append({**meta, "value": None, "status": "failed"})

    by = {i["id"]: i for i in inds}
    specials = {}
    for name, fn in X.SPECIALS:
        try:
            specials[name] = fn(by)
            log("special:" + name)
        except Exception as e:  # noqa: BLE001
            log("special:" + name, False, e)
            traceback.print_exc()
            if old.get(name) is not None:
                specials[name] = {**old[name], "_carried": True} if isinstance(old[name], dict) else old[name]
            else:
                specials[name] = None

    # Daily series for the Signal Brief's Macro and Spreads table (week sparklines and 1-week changes).
    # Descriptive only: it never feeds the Macro page, raw.json or the engine. A failed series is carried forward.
    brief = {"note": "Last observations of FRED series for the Signal Brief, oldest first; each series carries its own dates.", "series": {}}
    old_brief = (old.get("brief_series") or {}).get("series", {})
    start = (datetime.now(timezone.utc).date() - timedelta(days=BRIEF_DAYS)).isoformat()
    for sid, (name, src) in BRIEF_SERIES.items():
        try:
            rows = [(d, v) for d, v in fred(sid, start) if v is not None and math.isfinite(v)]
            if not rows:
                raise RuntimeError("no data")
            brief["series"][sid] = {"name": name, "src": src, "url": FREDURL + sid, "obs": rows[-BRIEF_KEEP:]}
            log("brief:" + sid)
        except Exception as e:  # noqa: BLE001
            log("brief:" + sid, False, e)
            if sid in old_brief:
                brief["series"][sid] = {**old_brief[sid], "carried": True}
    specials["brief_series"] = brief

    look = None
    try:
        look = X.quick_look(by, specials, RULES)
        log("quick look")
        look["changes"] = remember(look, specials)
        log("what changed")
    except Exception as e:  # noqa: BLE001
        log("quick look", False, e)
        traceback.print_exc()

    out = {"generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "groups": G, "rules": RULES, "look": look,
           "indicators": inds, **specials, "log": LOG, "seconds": round(time.time() - t0)}
    tmp = OUT + ".tmp"
    with open(tmp, "w") as f:
        json.dump(out, f, separators=(",", ":"), allow_nan=False)
    os.replace(tmp, OUT)
    bad = [x["step"] for x in LOG if not x["ok"]]
    print(f"macro.json written: {len(inds)} indicators, {len(bad)} failed steps: {bad}")


if __name__ == "__main__":
    main()
