"""Today's readings as plain HTML inside the pages, for crawlers and AI tools that don't run JavaScript.

The pages draw everything with JavaScript from site/data/*.json, so a crawler that doesn't run scripts (GPTBot, ClaudeBot,
PerplexityBot and most AI fetchers) would see only "Loading…". Just before each deploy this script fills the lede and the
`<!-- snapshot -->` marker in index.html and outlook.html (and stamps the data date into sitemap.xml) with the same readings the page draws: the regime
labels, every indicator's latest value and the odds on Macro, the odds by asset on Outlook. Browsers hide it (the
`js` class on <html>) and the scripts remove it once they have drawn the page; if the data fails to load, it shows.

Runs in the workflow only (update.yml before deploy, preview.yml before upload); the edited HTML is deployed, never
committed. Reads only the published site data, never the engine or raw.json.
"""
import html
import json
import os
import re
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from snapshot import load, pct  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
E = html.escape

def day(d, monthly=False):
    try:
        x = date.fromisoformat(str(d)[:10])
    except ValueError:
        return ""
    return x.strftime("%b %Y") if monthly else f"{x.strftime('%b')} {x.day}, {x.year}"


def num(v, dec):
    return f"{v:,.{dec}f}"


def fmt(v, unit, dec):
    """The same units as fmt() in macro.js."""
    if not isinstance(v, (int, float)):
        return "n/a"
    n = 1 if dec is None else int(dec)
    if v < 0:
        return "−" + fmt(-v, unit, dec)
    return {"%": f"{num(v, n)}%", "$bn": f"${num(v, n)}bn", "$tn": f"${num(v, n)}tn", "$": f"${num(v, n)}",
            "k": f"{num(v, n)}k", "x": f"{num(v, n)}x", "oz": f"{num(v, n)} oz", "t": f"{num(v, n)} t"}.get(unit, num(v, n))


def odds_item(a):
    parts = []
    for side, word in (("bottom", "Bottom"), ("top", "Top")):
        o = a.get(side)
        if o:
            parts.append(f"{word} odds {pct(o.get('est'))}, normally {pct(o.get('base'))} "
                         f"({str(o.get('read', '')).lower()}, {o.get('horizon', '')})")
    firing = [s["name"] for s in a.get("signals") or [] if s.get("status") == "on"]
    line = f"<b>{E(a.get('name', ''))}</b>: " + E("; ".join(parts) or "no odds") + "."
    if firing:
        line += " Signals firing: " + E(", ".join(firing)) + "."
    return f"<li>{line}</li>"


def odds_html(latest, lead=True):
    out = []
    if lead and latest.get("takeaway"):
        out.append(f"<p>{E(latest['takeaway'])}</p>")
    out.append("<ul>" + "".join(odds_item(a) for a in latest.get("assets") or []) + "</ul>")
    return "".join(out)


def today_html(macro, latest):
    look = macro.get("look") or {}
    P = look.get("pieces") or {}
    by = {i["id"]: i for i in macro.get("indicators") or []}
    val = lambda k: (by.get(k) or {}).get("value")  # noqa: E731
    fed = macro.get("fed") or {}
    rows = []
    core = val("core_pce")
    rows.append(("Inflation", P.get("inflation"), f"core PCE {num(core, 2)}%" if isinstance(core, (int, float)) else "",
                 P.get("inflation_dir")))
    tg = fed.get("target")
    rows.append(("The Fed", str(P.get("fed_move") or "").capitalize(),
                 f"target range {num(tg[0], 2)} to {num(tg[1], 2)}%" if tg else "",
                 f"policy {P['policy']}" if P.get("policy") else ""))
    ur = val("unrate")
    rows.append(("Growth and jobs", str(P.get("growth") or "").capitalize(),
                 f"unemployment {num(ur, 1)}%" if isinstance(ur, (int, float)) else "", ""))
    vix = P.get("vix")
    stress = "Stress" if P.get("stress") else "Nervous" if isinstance(vix, (int, float)) and vix >= 20 else "Calm"
    rows.append(("Market stress", stress, f"VIX {num(vix, 1)}" if isinstance(vix, (int, float)) else "", ""))
    items = "".join(f"<li><b>{E(t)}</b>: " + E(", ".join(x for x in (lab, a, b) if x)) + "</li>"
                    for t, lab, a, b in rows if lab)
    out = [f"<h2>The regime</h2><ul>{items}</ul>"]
    if latest.get("assets"):
        out.append("<h2>Market outlook</h2>" + odds_html(latest))
    return "".join(out)


def lines_of(macro):
    """The Macro page's lines with their indicators, from site/assets/lines.json (also read by macro.js). An indicator
    without a line yet goes to its group's line."""
    with open(os.path.join(SITE, "assets", "lines.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    by = {i["id"]: i for i in macro.get("indicators") or [] if i["id"] not in cfg["hidden"]}
    lines = {x["key"]: (x["name"], [k for k in x["first"] + x["rest"] if k in by]) for x in cfg["lines"]}
    placed = {k for _, ids in lines.values() for k in ids}
    for k, i in by.items():
        if k not in placed:
            lines[cfg["groups"].get(i.get("group"), "gold")][1].append(k)
    return [(name, [by[k] for k in ids]) for name, ids in lines.values()]


def macro_html(macro):
    out = []
    for name, inds in lines_of(macro):
        items = []
        for i in inds:
            if i.get("value") is None:
                continue
            when = day(i.get("date"), i.get("freq") in ("m", "q"))
            items.append(f"<li>{E(i['name'])}: {E(fmt(i['value'], i.get('unit'), i.get('dec')))}"
                         + (f" ({E(when)})" if when else "") + "</li>")
        if items:
            out.append(f"<h2>{E(name)}</h2><ul>{''.join(items)}</ul>")
    return "".join(out)


def read_line(P):
    """The line on top of the page, the same as readLine() in macro.js."""
    out = []
    if P.get("state") and P["state"] != "Normal times" and not P.get("stress"):
        out.append(P["state"] + ".")
    if P.get("stress"):
        out.append("Markets are under stress.")
    if (P.get("selloff") or {}).get("active"):
        out.append("Stocks are in a sell-off.")
    if P.get("inflation"):
        out.append(f"Inflation is {P['inflation'].lower()}" + (f" and {P['inflation_dir']}" if P.get("inflation_dir") else "") + ".")
    if P.get("fed_move"):
        out.append(f"The Fed is {P['fed_move']}.")
    if P.get("growth"):
        out.append("Growth shows a recession warning." if P["growth"] == "recession warning" else f"Growth is {P['growth']}.")
    return " ".join(out)


def fill(page, lede_id, lede, body, when):
    path = os.path.join(SITE, page)
    with open(path, encoding="utf-8") as f:
        doc = f.read()
    if "<!-- snapshot -->" not in doc:
        print(f"prerender: no marker in {page}, skipped")
        return
    if lede:
        doc = re.sub(rf'(<p class="lede" id="{lede_id}">)Loading…(</p>)', lambda m: m.group(1) + E(lede) + m.group(2), doc)
    block = (f'<section class="snapshot" id="snapshot" aria-label="Latest readings">{body}'
             f'<p class="cap">Data as of {E(when)}. Updated twice a day. As plain text: '
             f'<a href="data/today.md">today.md</a>.</p></section>')
    doc = doc.replace("<!-- snapshot -->", block, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(doc)
    print(f"prerender: {page} ({len(re.sub(r'<[^>]+>', ' ', body).split())} words)")


def main():
    latest, macro = load("latest.json"), load("macro.json")
    when = day(latest.get("data_date") or (macro.get("generated_at") or "")[:10])
    if macro or latest:
        read = read_line((macro.get("look") or {}).get("pieces") or {})
        fill("index.html", "headline", read, today_html(macro, latest) + macro_html(macro), when)
    if latest:
        fill("outlook.html", "takeaway", latest.get("takeaway", ""), odds_html(latest, lead=False), when)
    stamp_sitemap(latest.get("data_date") or (macro.get("generated_at") or "")[:10])


def stamp_sitemap(iso):
    """Give the daily pages the data date as lastmod, so search engines see they changed."""
    path = os.path.join(SITE, "sitemap.xml")
    try:
        date.fromisoformat(iso)
        with open(path, encoding="utf-8") as f:
            doc = f.read()
    except (OSError, ValueError):
        return
    doc = re.sub(r"(<loc>[^<]*</loc>)(<changefreq>daily</changefreq>)", rf"\1<lastmod>{iso}</lastmod>\2", doc)
    with open(path, "w", encoding="utf-8") as f:
        f.write(doc)
    print(f"prerender: sitemap.xml lastmod {iso}")


if __name__ == "__main__":
    main()
