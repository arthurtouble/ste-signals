"""Plain Markdown snapshot of today's readings, for AI tools and search (site/data/today.md).

The pages draw their content with JavaScript, so a crawler that doesn't run scripts sees little. This file holds the
same readings as text: the macro headline and quick look (macro.json) and the odds by asset (latest.json).
Reads only the published site data; never the engine or raw.json. Run after run.py and macro.py.
"""
import csv
import json
import os
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "site", "data")
URL = "https://ste.fund/dashboard/"


def load(name):
    try:
        with open(os.path.join(DATA, name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def pct(x):
    return f"{round(x * 100)}%" if isinstance(x, (int, float)) else "n/a"


def odds_line(a):
    parts = []
    for side, word in (("bottom", "Bottom"), ("top", "Top")):
        o = a.get(side)
        if o:
            parts.append(f"{word} odds {pct(o.get('est'))} against {pct(o.get('base'))} normally "
                         f"({o.get('read', '').lower()}, {o.get('horizon', '')})")
    firing = [s["name"] for s in a.get("signals") or [] if s.get("status") == "on"]
    line = f"- **{a.get('name')}**: " + ("; ".join(parts) or "no odds") + "."
    if firing:
        line += " Signals firing: " + ", ".join(firing) + "."
    return line


STATE = os.path.join(ROOT, "state")
RECENT_DAYS = 14
LOOK_FIELDS = (("inflation", "Inflation"), ("fed_move", "The Fed"), ("growth", "Growth"), ("stress", "Market stress"))


def read_of(est, base):
    """The same bands as run.py's read_of."""
    d = round(100 * (est - base))
    return "elevated" if d >= 10 else "above normal" if d >= 5 else "below normal" if d <= -5 else "normal"


def odds_events(names):
    """A change in an asset's bottom or top read (normal, elevated...) between data dates, from state/odds_history.csv."""
    try:
        rows = list(csv.DictReader(open(os.path.join(STATE, "odds_history.csv"), encoding="utf-8")))
    except OSError:
        return []
    last = {}
    for r in rows:  # the last run of each data date
        last[(r["asset"], r["data_date"])] = r
    out, prev = [], {}
    for (asset, day), r in sorted(last.items(), key=lambda x: x[0][1]):
        for side in ("bottom", "top"):
            if not r.get(f"{side}_est"):
                continue
            est, base = float(r[f"{side}_est"]), float(r[f"{side}_base"])
            now, was = read_of(est, base), prev.get((asset, side))
            prev[(asset, side)] = now
            if was and now != was:
                name = names.get(asset, asset)
                title = (f"{name} {side} odds back to normal" if now == "normal"
                         else f"{name} {side} odds turn {now}")
                out.append({"date": day, "title": title, "url": URL + "outlook",
                            "text": f"{pct(est)} against {pct(base)} normally, up from {was}." if est > base
                            else f"{pct(est)} against {pct(base)} normally, was {was}."})
    return out


def look_events():
    """A change in a regime label (inflation, the Fed, growth, market stress), from state/macro_look_history.json."""
    try:
        hist = json.load(open(os.path.join(STATE, "macro_look_history.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for a, b in zip(hist, hist[1:]):
        for key, label in LOOK_FIELDS:
            if a.get(key) and b.get(key) and a[key] != b[key]:
                out.append({"date": b["date"], "title": f"{label}: {b[key].lower()}, was {a[key].lower()}",
                            "text": "", "regime": True})
    return out


def latest_change(latest, look):
    """site/data/latest_change.json: the newest signal change in the last 14 days, for the ste.fund home page's Latest list
    ({} when nothing changed, and the home page then leaves Signals out)."""
    names = {a["key"]: a["name"] for a in latest.get("assets") or []}
    events = [e for e in look_events() + odds_events(names)
              if date.fromisoformat(e["date"]) >= date.today() - timedelta(days=RECENT_DAYS)]
    best = max(events, key=lambda e: (e["date"], e.get("regime", False)), default=None)
    if best and best.get("regime"):
        best["text"] = look.get("headline", "")
    if best:
        best.pop("regime", None)
        best.setdefault("url", URL)
    with open(os.path.join(DATA, "latest_change.json"), "w", encoding="utf-8") as f:
        json.dump(best or {}, f, ensure_ascii=False)
    print("snapshot: site/data/latest_change.json", best)


def main():
    latest, macro = load("latest.json"), load("macro.json")
    look = macro.get("look") or {}
    when = latest.get("data_date") or (latest.get("generated_at") or "")[:10]
    out = [f"<!-- Source: {URL} · STE Signals, data as of {when}, updated twice a day by STE Investments, UAE. "
           "Descriptive readings, not investment advice. -->", "", "# STE Signals: today", "", f"Data as of {when}.", ""]
    if look.get("headline"):
        out += ["## The macro regime", "", look["headline"], ""]
    if look.get("insights"):
        out += ["## Quick look", ""] + [f"- {x}" for x in look["insights"]] + [""]
    if latest.get("assets"):
        out += ["## Market outlook: odds of a bottom or a top", ""]
        if latest.get("takeaway"):
            out += [latest["takeaway"], ""]
        out += [odds_line(a) for a in latest["assets"]] + [""]
    out += ["## Pages", "", f"- [Today]({URL})", f"- [Macro]({URL}macro)", f"- [Market outlook]({URL}outlook)",
            f"- [Evidence and data status]({URL}evidence)", ""]
    with open(os.path.join(DATA, "today.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print("snapshot: site/data/today.md")
    latest_change(latest, look)


if __name__ == "__main__":
    main()
