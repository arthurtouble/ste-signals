"""Plain Markdown snapshot of today's readings, for AI tools and search (site/data/today.md).

The pages draw their content with JavaScript, so a crawler that doesn't run scripts sees little. This file holds the
same readings as text: the macro headline and quick look (macro.json) and the odds by asset (latest.json).
Reads only the published site data; never the engine or raw.json. Run after run.py and macro.py.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "site", "data")
URL = "https://ste.fund/signals/"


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


def main():
    latest, macro = load("latest.json"), load("macro.json")
    look = macro.get("look") or {}
    when = latest.get("data_date") or (latest.get("generated_at") or "")[:10]
    out = [f"<!-- Source: {URL} · STE Signals, data as of {when}, updated twice a day by STE Investments, Dubai. "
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
    out += ["## Pages", "", f"- [Today]({URL})", f"- [Macro]({URL}macro)", f"- [Market outlook]({URL}odds)",
            f"- [Evidence and data status]({URL}evidence)", ""]
    with open(os.path.join(DATA, "today.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print("snapshot: site/data/today.md")


if __name__ == "__main__":
    main()
