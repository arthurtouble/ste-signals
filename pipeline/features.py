"""Pure feature calculations. Ported line for line from the browser scripts the daily task used
(analyse, goldMacro, cot, vrp, FRED helpers), so the engine gets the same inputs from API data.
Every function takes plain lists/dicts and returns plain values; no network here."""
import math
from datetime import date, timedelta


def week_end(d):
    """Sunday that ends the week of ISO date string d."""
    x = date.fromisoformat(d)
    return (x + timedelta(days=(6 - x.weekday()) % 7)).isoformat()


def to_weekly(rows):
    """rows: [(date, close)] ascending -> [(week_end, close)] keeping the last close of each Sunday-ending week."""
    m = {}
    for d, c in rows:
        m[week_end(d)] = c
    return sorted(m.items())


def wilder_rsi(closes, n=14):
    out = [None] * len(closes)
    g = lo = 0.0
    for i in range(1, len(closes)):
        ch = closes[i] - closes[i - 1]
        up, dn = max(ch, 0.0), max(-ch, 0.0)
        if i <= n:
            g += up
            lo += dn
            if i == n:
                g /= n
                lo /= n
        else:
            g = (g * (n - 1) + up) / n
            lo = (lo * (n - 1) + dn) / n
        if i >= n:
            out[i] = 100 - 100 / (1 + g / (lo or 1e-12))
    return out


def analyse(rows, odds_from):
    """Weekly stats and the 'similar past readings' analog, as in the dashboard's analyse()."""
    w = [{"d": d, "c": c} for d, c in to_weekly(rows)]
    rs = wilder_rsi([x["c"] for x in w])
    mx = 0.0
    for i, x in enumerate(w):
        if i >= 39:
            x["ma"] = sum(w[k]["c"] for k in range(i - 39, i + 1)) / 40
        if rs[i] is not None:
            x["rsi"] = rs[i]
        mx = max(mx, x["c"])
    last = -10**9
    for i, x in enumerate(w):
        if x.get("rsi") is not None and x["rsi"] < 30:
            last = i
        x["os"] = (i - last) <= 26
    v = [x for x in w if x.get("ma")]
    st = 1 if v[0]["c"] > v[0]["ma"] else 0
    for x in v:
        r = x["c"] / x["ma"]
        if st == 1 and r < 0.98:
            st = 0
        elif st == 0 and r > 1.02:
            st = 1
    t = w[-1]
    R = t["c"] / t["ma"]
    vv = [x for x in w if x.get("ma") and x.get("rsi") is not None]
    idx = [i for i in range(len(vv) - 52) if vv[i]["d"] >= odds_from and abs(vv[i]["c"] / vv[i]["ma"] - R) <= 0.04 and abs(vv[i]["rsi"] - t["rsi"]) <= 6]
    f = lambda k: sorted(vv[i + k]["c"] / vv[i]["c"] - 1 for i in idx)
    med = lambda a: a[len(a) // 2]
    dd = sorted(min(vv[k]["c"] for k in range(i, i + 53)) / vv[i]["c"] - 1 for i in idx)
    ep, lp = 0, -99
    for i in idx:
        if i - lp > 8:
            ep += 1
        lp = i
    p = lambda x: round(x * 100, 1)
    analog = None
    if idx:
        r26, r52 = f(26), f(52)
        analog = {"ratio": round(R, 3), "rsi": round(t["rsi"], 1), "weeks": len(idx), "episodes": ep, "med26": p(med(r26)),
                  "pos26": round(100 * sum(1 for x in r26 if x > 0) / len(r26)), "med52": p(med(r52)),
                  "pos52": round(100 * sum(1 for x in r52 if x > 0) / len(r52)), "p10_52": p(r52[int(len(r52) * 0.1)]),
                  "p90_52": p(r52[int(len(r52) * 0.9)]), "medDD52": p(med(dd)), "worstDD52": p(dd[0])}
    lr = [math.log(w[i]["c"] / w[i - 1]["c"]) for i in range(len(w) - 26, len(w))]
    lm = sum(lr) / len(lr)
    vol26 = math.sqrt(sum((a - lm) ** 2 for a in lr) / (len(lr) - 1) * 52)
    return {"last": rows[-1][0], "rsi_w": round(t["rsi"], 2), "dd_ath": round(t["c"] / mx - 1, 4), "trend_state": st,
            "ma40w": round(t["ma"], 2), "close_w": round(t["c"], 2), "os_active": t["os"], "vol26": round(vol26, 3), "analog": analog}


def gold_macro(g, dx):
    """g: [(date, close)] weekday gold closes; dx: [(date, value)] dollar index."""
    n = len(g)
    m = lambda s, k: sum(r[1] for r in s[len(s) - k:]) / k
    bear = True
    for j in range(21):
        s = g[:n - j]
        if not (m(s, 50) < m(s, 200)):
            bear = False
            break
    m200 = m(g, 200)
    x, x0 = dx[-1][1], dx[max(0, len(dx) - 253)][1]
    me = {}
    for d, c in g:
        me[d[:7]] = c
    v10 = list(me.values())[-10:]
    return {"bear_regime": bear, "disl": round(g[-1][1] / m200, 4), "dxy_52w": round(x / x0 - 1, 4), "ratio10m": round(g[-1][1] / (sum(v10) / 10), 4)}


def cot_stats(rows):
    """rows: CFTC legacy rows ascending with long, short, oi -> net, pct, z over 157 weeks."""
    p = [(r["long"] - r["short"]) / r["oi"] for r in rows]
    w = p[-157:]
    mu = sum(w) / len(w)
    sd = math.sqrt(sum((a - mu) ** 2 for a in w) / len(w))
    L = rows[-1]
    return {"as_of": L["date"], "net": L["long"] - L["short"], "pct": round(p[-1], 4), "z": round((p[-1] - mu) / sd, 3), "weeks": len(w)}


def vrp(spx, vix):
    """spx, vix: [(date, close)] daily. VIX^2 minus 21-day realized variance, weekly; 80th percentile of the prior 156 weeks."""
    vm = dict(vix)
    d0 = date(2010, 1, 3)
    wk = lambda s: round(((date.fromisoformat(week_end(s)) - d0).days) / 7)
    W = {}
    last = None
    for i in range(22, len(spx)):
        s = sum(math.log(spx[k][1] / spx[k - 1][1]) ** 2 for k in range(i - 20, i + 1))
        rv = math.sqrt(s / 21 * 252) * 100
        v = vm.get(spx[i][0])
        if v is not None:
            W[wk(spx[i][0])] = v * v - rv * rv
            last = (spx[i][0], rv, v)
    keys = sorted(W)
    cur = W[keys[-1]]
    prior = sorted(W[k] for k in keys[-157:-1])
    return {"date": last[0], "vrp": round(cur, 1), "vrp_p80": round(prior[int(0.8 * len(prior))], 1), "rv22": round(last[1], 2), "weeks": len(prior)}


def weekly_fund(rows):
    """Megatrend fund stats from daily adjusted closes, as in the dashboard's wk()."""
    w = [c for _, c in to_weekly(rows)]
    rs = wilder_rsi(w)
    n = len(w) - 1
    ma40 = sum(w[-40:]) / 40 if len(w) >= 40 else None
    hi = max(w[max(0, n - 104):n]) if n > 0 else w[0]
    return {"as_of": rows[-1][0], "price": round(rows[-1][1], 2), "rsi_w": round(rs[-1], 2), "ma40": round(w[n] / ma40, 4) if ma40 else None,
            "dd2y": round(min(0.0, w[n] / hi - 1), 4), "weeks": len(w)}


def watch_stats(spy, soxx, silver):
    """spy, soxx: [(date, adj close)] daily; silver: [(date, close)] daily. Weekly, 2 years."""
    S, X = dict(to_weekly(spy)), dict(to_weekly(soxx))
    ks = sorted(k for k in S if k in X)
    n = len(ks) - 1
    s = [S[k] for k in ks]
    r = [X[k] / S[k] for k in ks]
    sv = [c for _, c in to_weekly(silver)]
    m = len(sv) - 1
    return {"spy_dd52": round(s[n] / max(s[n - 51:n + 1]) - 1, 4), "soxx_rel_vs13hi": round(r[n] / max(r[n - 12:n + 1]) - 1, 4),
            "soxx_spy_26": round(r[n] / r[n - 26] - 1, 4), "silver_26": round(sv[m] / sv[m - 26] - 1, 4)}


# ---------- FRED helpers (monthly series matched by date; a missing month is the geometric midpoint of its neighbours) ----------
def _back(ym, k):
    y, m = map(int, ym.split("-"))
    t = y * 12 + (m - 1) - k
    return f"{t // 12:04d}-{t % 12 + 1:02d}"


class Monthly:
    def __init__(self, rows, name):
        self.m = {d[:7]: v for d, v in rows if v is not None}
        self.last = max(self.m)
        self.name = name
        self.filled = []

    def at(self, ym):
        if ym in self.m:
            return self.m[ym]
        p, n = self.m.get(_back(ym, 1)), self.m.get(_back(ym, -1))
        if p is not None and n is not None:
            self.filled.append(f"{self.name} {ym}")
            return math.sqrt(p * n)
        return None

    def yoy(self, k=0):
        ym = _back(self.last, k)
        x, y = self.at(ym), self.at(_back(ym, 12))
        return round(x / y - 1, 4) if x is not None and y is not None else None


def last_obs(rows):
    v = [r for r in rows if r[1] is not None]
    return v[-1]


def min_since(rows, start):
    return min(v for d, v in rows if v is not None and d >= start)


# ---------- Bitcoin on-chain from Coin Metrics daily rows ----------
def btc_onchain(rows, halving="2024-04-20"):
    """rows: [{d, price, iss, mvrv, capreal, sply, hr}] ascending."""
    px = [r["price"] for r in rows]
    mean = lambda a: sum(a) / len(a)
    iss = [r["iss"] for r in rows if r["iss"] is not None]
    out = {"as_of": rows[-1]["d"], "price": round(px[-1], 2), "wma200": round(mean(px[-1400:]), 2), "dma200": round(mean(px[-200:]), 2),
           "pi_ratio": round(mean(px[-111:]) / (2 * mean(px[-350:])), 4), "mvrv": round(rows[-1]["mvrv"], 4),
           "puell": round(iss[-1] / mean(iss[-365:]), 4)}
    if rows[-1].get("capreal") and rows[-1].get("sply"):
        out["realized_price"] = round(rows[-1]["capreal"] / rows[-1]["sply"], 2)
    hr = [r["hr"] for r in rows]
    sm = lambda k, i: mean(hr[i - k + 1:i + 1])
    n = len(hr) - 1
    cap_now = sm(30, n) < sm(60, n)
    last_below = None
    for i in range(60, n + 1):
        if sm(30, i) < sm(60, i):
            last_below = i
    if cap_now:
        out["hr_state"], out["hr_days_since_recovery"] = "capitulation", None
    elif last_below is not None and n - last_below <= 365:
        out["hr_state"], out["hr_days_since_recovery"] = "recovered", n - last_below
    else:
        out["hr_state"], out["hr_days_since_recovery"] = "none", None
    out["halving_days"] = (date.fromisoformat(rows[-1]["d"]) - date.fromisoformat(halving)).days
    return out


def spx_daily_ok(closes):
    ds = [d for d, _ in closes]
    return len(closes) >= 700 and all(ds[i] < ds[i + 1] for i in range(len(ds) - 1))
