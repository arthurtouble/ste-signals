"""The site is served both at the workers.dev root and under https://ste.fund/signals/ (the
ste-fund-router Worker strips the prefix). Root-absolute URLs ("/assets/...", fetch("/data/..."))
only work under the prefix if the router rewrites them, so the pages must use relative URLs."""
import pathlib
import re

SITE = pathlib.Path(__file__).resolve().parent.parent / "site"
PAGES = ["index.html", "outlook.html", "evidence.html", "macro.html"]  # 404.html may stay absolute: it is served at any depth
BAD = re.compile(r"""(?:href|src|action)\s*=\s*["']/(?!/)|fetch\(\s*["'`]/(?!/)|url\(\s*["']?/(?!/)|location(?:\.href)?\s*=\s*["'`]/""")


def test_pages_and_scripts_use_relative_urls():
    files = [SITE / p for p in PAGES] + sorted((SITE / "assets").glob("*.js")) + sorted((SITE / "assets").glob("*.css"))
    hits = []
    for f in files:
        for n, line in enumerate(f.read_text().splitlines(), 1):
            if BAD.search(line):
                hits.append(f"{f.relative_to(SITE)}:{n}: {line.strip()[:100]}")
    assert not hits, "root-absolute URLs break ste.fund/signals:\n" + "\n".join(hits)


def test_no_workers_dev_links_in_pages():
    for p in PAGES:
        assert "workers.dev" not in (SITE / p).read_text(), f"{p} links to workers.dev; use relative URLs"
