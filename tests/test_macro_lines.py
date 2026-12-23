"""Every macro indicator has exactly one line on the Macro page (site/assets/lines.json, read by macro.js and prerender.py)."""
import json
import pathlib

SITE = pathlib.Path(__file__).resolve().parent.parent / "site"
MARKET = {"spx", "acwi", "vix"}  # built in macro.js from the market moves


def test_every_indicator_has_one_line():
    cfg = json.loads((SITE / "assets" / "lines.json").read_text())
    ids = [i for x in cfg["lines"] for i in x["first"] + x["rest"]]
    assert len(ids) == len(set(ids)), "an indicator sits in two lines"
    macro = json.loads((SITE / "data" / "macro.json").read_text())
    have = {i["id"] for i in macro["indicators"]} - set(cfg["hidden"])
    assert set(ids) - MARKET == have
    for x in cfg["lines"]:
        assert x["main"] in x["first"]
    assert {i["group"] for i in macro["indicators"]} <= set(cfg["groups"])
    assert set(cfg["groups"].values()) <= {x["key"] for x in cfg["lines"]}
