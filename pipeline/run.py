"""One update: fetch -> raw.json -> engine -> site/data/latest.json. Run from the repo root:
    python pipeline/run.py
Keeps state in state/ (last raw inputs, last full signal file, odds history) so values carry forward."""
import csv
import json
import math
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import build_raw  # noqa: E402

STATE, SITE = os.path.join(ROOT, "state"), os.path.join(ROOT, "site", "data")
ASSETS = [("btc", "BTC", "Bitcoin", "", "200-day"), ("gold", "Gold", "Gold", "spot", "200-day"), ("spx", "S&P 500", "S&P 500", "", "200-day"),
          ("robotics", "Robotics", "Robotics", "KOID · tested on SOXX", "40-week"), ("nuclear", "Nuclear", "Nuclear", "URNM · tested on URA", "40-week"),
          ("quantum", "Quantum", "Quantum", "QTUM", "40-week"), ("biotech", "Biotech", "Biotech", "XBI", "40-week")]


def jload(p, d=None):
    try:
        return json.load(open(p))
    except Exception:  # noqa: BLE001
        return d


def clean_name(s):
    s = re.sub(r" \(.*\)$", "", s)
    s = re.sub(r"^Weekly RSI\(14\), \w+$", "Weekly RSI", s)
    s = re.sub(r", SOXX$", "", s)
    return re.sub(r"^Hash-ribbon stress.*", "Hash-ribbon stress", s)


def read_of(h):
    d = round(100 * (h["est"] - h["base"]))
    return "Elevated" if d >= 10 else "Above normal" if d >= 5 else "Below normal" if d <= -5 else "Normal"


def slim(rows, raw, log, generated):
    head = {(r["asset"], r["cside"]): r.get("head") for r in rows if r["side"] == "head"}
    get = lambda sid: next((r for r in rows if r.get("signal_id") == sid), None)
    out_assets = []
    for key, A, name, sub, ma in ASSETS:
        hb, ht = head.get((A, "bottom")), head.get((A, "top"))
        sig = [r for r in rows if r["asset"] == A and r["side"] in ("bottom", "top") and (r.get("conf") or (str(r.get("confidence", "")).startswith("Edge") and r.get("weight", 0) > 0))]
        tr = get(key + "_trend")
        dep = next((r.get("dep") for r in rows if r["side"] == "deploy" and r["asset"] == A), None) or {}
        price = None
        if key in ("btc", "gold", "spx"):
            price = raw.get(key, {}).get("price")
        else:
            price = (raw.get("themes", {}).get(key) or {}).get("show_price")
        price_as_of = (raw.get(key, {}) if key in ("btc", "gold", "spx") else (raw.get("themes", {}).get(key) or {})).get("as_of")
        q = (raw.get("_quotes") or {}).get(key)
        a = {"key": key, "name": name, "sub": sub, "price": price, "price_as_of": price_as_of, "ma": ma, "quote": q,
             "trend": None if not tr else {"up": tr["status"] == "uptrend", "pct": round((tr["value"] - 1) * 100, 1)},
             "dd": None if dep.get("dd") is None else {"pct": round(dep["dd"] * 100, 1), "basis": dep.get("dd_basis")},
             "bottom": None if not hb else {**{k: hb[k] for k in ("est", "lo", "hi", "base", "horizon", "basis")}, "read": read_of(hb)},
             "top": None if not ht else {**{k: ht[k] for k in ("est", "lo", "hi", "base", "horizon", "basis")}, "read": read_of(ht)},
             "top_note": None if ht else ("too few past tops for odds" if any(s["side"] == "top" for s in sig) else "no tested top signal"),
             "signals": [{"name": clean_name(s["signal"]), "side": s["side"], "status": "on" if s["status"] == "fired" else "near" if s["status"] == "near" else "off",
                          "value": s.get("value_text"), "trigger": s.get("trigger"), "grade": s.get("confidence"), "edge": str(s.get("confidence", "")).startswith("Edge"),
                          "counted": bool(s.get("conf")), "horizon": s.get("horizon")} for s in sig]}
        lift = lambda h: h["est"] - h["base"] if h else -1
        a["rank"] = round(max(lift(hb), lift(ht)), 4)
        if key == "spx":
            p = get("spx_pacing")
            if p and p.get("pace"):
                pc = p["pace"]
                a["pacing"] = {"in_corr": pc.get("in_corr"), "corr_start": pc.get("corr_start"), "confirmed": pc.get("confirmed"),
                               "low": pc.get("low"), "need": round(pc["low"] * 1.1, 2) if pc.get("low") else None, "dd52": pc.get("dd52"), "ftd": pc.get("ftd"), "rebound10": pc.get("rebound10")}
        out_assets.append(a)
    out_assets.sort(key=lambda a: -a["rank"])
    elev = [a["name"] for a in out_assets if a["bottom"] and a["bottom"]["est"] - a["bottom"]["base"] >= 0.095]
    tops = [a["name"] for a in out_assets if a["top"] and a["top"]["est"] - a["top"]["base"] >= 0.10]
    lst = lambda xs: xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]
    take = (f"Bottom odds are elevated for {lst(elev)}; the rest are near normal." if elev else "No asset has elevated bottom odds.") + " " + \
           (f"Top odds are elevated for {lst(tops)}." if tops else "No tested top signal is warning.")
    vix, vrp = get("spx_vix"), get("spx_vrp")
    as_of = max((str(r.get("as_of")) for r in rows if re.match(r"^\d{4}-\d{2}-\d{2}$", str(r.get("as_of") or ""))), default=None)
    return {"generated_at": generated, "data_date": raw.get("date"), "latest_market_data": as_of, "takeaway": take, "assets": out_assets,
            "kpis": {"elevated": elev, "tops": tops, "vix": vix.get("value") if vix else None, "vix_on": bool(vix and vix["status"] == "fired"),
                     "vrp_on": bool(vrp and vrp["status"] == "fired")},
            "data_notes": {"carried": raw.get("_carried", []), "failed": raw.get("_failed_checks", []), "filled": raw.get("_filled", [])},
            "steps": log, "engine": "v12"}


def bad_values(obj):
    s = json.dumps(obj)
    return bool(re.search(r"NaN|Infinity", s)) or any(re.search(r"NaN|None|undefined|nan%", str(r.get("value_text", ""))) for r in obj.get("rows", []))


def main():
    os.makedirs(STATE, exist_ok=True)
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    prev_raw = jload(os.path.join(STATE, "raw.json"), {})
    raw, log = build_raw.build(prev_raw)
    new_raw = os.path.join(STATE, "raw_new.json")
    json.dump(raw, open(new_raw, "w"))
    out = os.path.join(ROOT, "out")
    r = subprocess.run([sys.executable, os.path.join(ROOT, "engine", "compute_signals.py"), new_raw, out, os.path.join(STATE, "signals.json")], capture_output=True, text=True)
    status = {"generated_at": generated, "ok": False, "steps": log, "carried": raw.get("_carried"), "failed_checks": raw.get("_failed_checks")}
    if r.returncode != 0:
        status["error"] = r.stderr[-2000:]
        json.dump(status, open(os.path.join(STATE, "last_run.json"), "w"), indent=1)
        json.dump(status, open(os.path.join(SITE, "status.json"), "w"), indent=1)
        print(r.stderr, file=sys.stderr)
        sys.exit(1)
    sig = json.load(open(os.path.join(out, "signals.json")))
    rows = sig["rows"]
    if bad_values(sig) or len([x for x in rows if x["side"] == "deploy"]) != 8:
        status["error"] = "output failed checks (NaN or missing rows); previous data kept"
        json.dump(status, open(os.path.join(STATE, "last_run.json"), "w"), indent=1)
        json.dump(status, open(os.path.join(SITE, "status.json"), "w"), indent=1)
        sys.exit(1)
    os.replace(new_raw, os.path.join(STATE, "raw.json"))
    q, qlog = build_raw.quotes()
    raw["_quotes"], log = q, log + qlog
    json.dump(sig, open(os.path.join(STATE, "signals.json"), "w"))
    latest = slim(rows, raw, log, generated)
    json.dump(latest, open(os.path.join(SITE, "latest.json"), "w"), separators=(",", ":"))
    data_rows = [{"input": x["signal"], "source": x["source"], "as_of": x["as_of"], "age_days": x["value"], "status": x["status"]} for x in rows if x["side"] == "data"]
    json.dump({"generated_at": generated, "rows": data_rows, "notes": latest["data_notes"], "steps": log}, open(os.path.join(SITE, "datastatus.json"), "w"), separators=(",", ":"))
    hist = os.path.join(STATE, "odds_history.csv")
    new = not os.path.exists(hist)
    with open(hist, "a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["generated_at", "data_date", "asset", "bottom_est", "bottom_base", "top_est", "top_base", "signals_on"])
        for a in latest["assets"]:
            w.writerow([generated, raw["date"], a["key"], a["bottom"]["est"] if a["bottom"] else "", a["bottom"]["base"] if a["bottom"] else "",
                        a["top"]["est"] if a["top"] else "", a["top"]["base"] if a["top"] else "", sum(1 for s in a["signals"] if s["status"] == "on")])
    status.update(ok=True, takeaway=latest["takeaway"])
    json.dump(status, open(os.path.join(STATE, "last_run.json"), "w"), indent=1)
    json.dump({k: status[k] for k in ("generated_at", "ok", "carried", "failed_checks", "takeaway")}, open(os.path.join(SITE, "status.json"), "w"), indent=1)
    print(latest["takeaway"])


if __name__ == "__main__":
    main()
