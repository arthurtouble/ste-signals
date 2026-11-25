"""One-off source probe for the Macro page: fetches each candidate source and saves a truncated copy of
the raw response under probe/ so parsers can be written against real data. Never saves API keys."""
import json
import os
import re
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import sources as S  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "probe"
OUT.mkdir(exist_ok=True)
log = {}


def save(name, url, as_json=False, headers=None, limit=300_000):
    try:
        body = S.get(url, tries=2, as_json=False, headers=headers)
        for k in ("FRED_API_KEY", "TWELVEDATA_API_KEY", "FMP_API_KEY"):
            if os.environ.get(k):
                body = body.replace(os.environ[k], "KEY")
        (OUT / name).write_text(body[:limit])
        log[name] = {"ok": True, "bytes": len(body), "url": url.split("?")[0]}
        return body
    except Exception as e:  # noqa: BLE001
        log[name] = {"ok": False, "err": str(e)[:300].replace(os.environ.get("FRED_API_KEY", "@@"), "KEY")}
        return None


FRED_IDS = """CPIAUCNS CPIAUCSL CPILFESL PCEPI PCEPILFE MEDCPIM158SFRBCLE PCETRIM12M159SFRBDAL CORESTICKM159SFRBATL
FLEXCPIM159SFRBATL T5YIE T10YIE T5YIFR MICH EXPINF1YR EXPINF10YR CUSR0000SAH1 CUSR0000SASLE CUSR0000SASL2RS
CUSR0000SAS ECIALLCIV CES0500000003 FRBATLWGT3MMAUMHWGO FRBATLWGT12MMUMHGO DFEDTARU DFEDTARL EFFR DFF UNRATE PAYEMS
JTSJOL UNEMPLOY ICSA NROU FEDTARMD FEDTARMDLR FEDTARRH FEDTARRL FEDTARCTH FEDTARCTL PCECTPIMD JCXFEMD UNRATEMD
UNRATEMDLR GDPC1MD DGS2 DGS10 DGS3MO GDPNOW SAHMREALTIME M2SL M2REAL TOTBKCR DRTSCILM WLCFLPCL WALCL WTREGEN
RRPONTSYD WRESBAL NFCI STLFSI4 BAMLH0A0HYM2 A091RC1Q027SBEA FDEFX W006RC1Q027SBEA GFDEGDQ188S FYGFDPUN GDP DTB3
DFII10 THREEFYTP10 TREAST CSUSHPINSA PCOPPUSDM WTISPLC MORTGAGE30US MEHOINUSA672N DTWEXBGS USEPUINDXD T10Y3M T10Y2Y
GFDEBTN SP500 VIXCLS NCBEILQ027S MSPUS FYFSGDA188S MTSDS133FMS H8B1001NCBCMG TOTLL""".split()
fred = {}
for sid in FRED_IDS:
    try:
        j = S.get(f"https://api.stlouisfed.org/fred/series?series_id={sid}&api_key={os.environ['FRED_API_KEY']}&file_type=json", tries=2)
        s = j["seriess"][0]
        obs = S.fred(sid, "2025-06-01")
        last = [o for o in obs if o[1] is not None][-1:]
        fred[sid] = {"ok": True, "title": s["title"], "freq": s["frequency_short"], "units": s["units_short"],
                     "start": s["observation_start"], "end": s["observation_end"], "last": last}
    except Exception as e:  # noqa: BLE001
        fred[sid] = {"ok": False, "err": str(e)[:160].replace(os.environ["FRED_API_KEY"], "KEY")}
(OUT / "fred_ids.json").write_text(json.dumps(fred, indent=1))
k = os.environ["FRED_API_KEY"]
save("fred_release_dates.json", f"https://api.stlouisfed.org/fred/releases/dates?api_key={k}&file_type=json&realtime_start=2026-11-01&realtime_end=2027-03-31&include_release_dates_with_no_data=true&limit=1000&sort_order=asc")
save("fred_alfred_FEDTARMD.json", f"https://api.stlouisfed.org/fred/series/observations?series_id=FEDTARMD&api_key={k}&file_type=json&realtime_start=2025-01-01&realtime_end=9999-12-31")

# Federal Reserve
cal = save("fed_calendar.html", "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm")
save("fed_press_monetary.xml", "https://www.federalreserve.gov/feeds/press_monetary.xml")
save("fed_speeches.xml", "https://www.federalreserve.gov/feeds/speeches.xml")
if cal:
    seps = sorted(set(re.findall(r"fomcprojtabl(\d{8})\.htm", cal)))
    stm = sorted(set(re.findall(r"/newsevents/pressreleases/monetary(\d{8})a\.htm", cal)))
    log["sep_dates"] = seps[-4:]
    log["statement_dates"] = stm[-4:]
    for d in seps[-2:]:
        save(f"fed_sep_{d}.html", f"https://www.federalreserve.gov/monetarypolicy/fomcprojtabl{d}.htm")
    for d in stm[-2:]:
        save(f"fed_statement_{d}.html", f"https://www.federalreserve.gov/newsevents/pressreleases/monetary{d}a.htm")

# Treasury Fiscal Data
FD = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"
save("fd_debt_penny.json", FD + "v2/accounting/od/debt_to_penny?sort=-record_date&page%5Bsize%5D=5")
save("fd_mts1.json", FD + "v1/accounting/mts/mts_table_1?sort=-record_date&page%5Bsize%5D=40")
save("fd_avg_rates.json", FD + "v2/accounting/od/avg_interest_rates?sort=-record_date&page%5Bsize%5D=40")
save("fd_auctions.json", FD + "v1/accounting/od/auctions_query?sort=-auction_date&page%5Bsize%5D=30")

# IMF, BIS
save("imf_cofer_dataflow.xml", "https://api.imf.org/external/sdmx/2.1/dataflow/IMF.STA/COFER")
save("imf_cofer_data.xml", "https://api.imf.org/external/sdmx/2.1/data/IMF.STA,COFER/?startPeriod=2023&detail=dataonly", headers={"Accept": "application/xml"})
save("imf_cofer_csv.csv", "https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/COFER/+/*?c%5BTIME_PERIOD%5D=ge:2023-Q1&format=csv", headers={"Accept": "application/vnd.sdmx.data+csv;version=2.0.0"})
save("imf_legacy_cofer.json", "http://dataservices.imf.org/REST/SDMX_JSON.svc/CompactData/COFER/Q.W00.RAXGFXARUSDRT_PT?startPeriod=2023")
save("bis_cbpol_v1.csv", "https://stats.bis.org/api/v1/data/WS_CBPOL/M.US+XM+GB+JP+CN+CH+CA+AU+IN+BR+AE+SA+KR+MX+TR/all?startPeriod=2024-01&format=csv")
save("bis_cbpol_v2.csv", "https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/M.US+XM+GB+JP?startPeriod=2024-01&format=csv")

# Market-implied Fed path
save("atl_mpt.html", "https://www.atlantafed.org/research-and-data/data/market-probability-tracker")
save("atl_mpt_rss.xml", "https://www.atlantafed.org/rss/MarketProbabilityTracker")
save("cme_fedwatch.html", "https://www.cmegroup.com/markets/interest-rates/cme-fedwatch-tool.html")
save("cme_zq_quotes.json", "https://www.cmegroup.com/CmeWS/mvc/Quotes/Future/305/G", headers={"Accept": "application/json", "Referer": "https://www.cmegroup.com/"})
save("cme_zq_quotes2.json", "https://www.cmegroup.com/CmeWS/mvc/quotes/v2/305?isProtected&_t=1", headers={"Accept": "application/json", "Referer": "https://www.cmegroup.com/"})
save("cme_quikstrike.html", "https://cmegroup-tools.quikstrike.net/User/QuikStrikeView.aspx?viewitemid=IntegratedFedWatchTool")
save("nyfed_sofr.json", "https://markets.newyorkfed.org/api/rates/secured/sofr/last/5.json")

# Inflation nowcast and others
save("clev_nowcast.html", "https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting")
save("clev_nowcast_month.json", "https://www.clevelandfed.org/-/media/files/webcharts/inflationnowcasting/nowcast_month.json")
save("clev_nowcast_quarter.json", "https://www.clevelandfed.org/-/media/files/webcharts/inflationnowcasting/nowcast_quarter.json")
save("acm.xls.txt", "https://www.newyorkfed.org/medialibrary/media/research/data_indicators/ACMTermPremium.xls", limit=2000)
save("gpr_page.html", "https://www.matteoiacoviello.com/gpr.htm")
save("shiller_page.html", "https://shillerdata.com/")
save("llama_stables.json", "https://stablecoins.llama.fi/stablecoincharts/all", limit=20000)
save("wgc_cb.html", "https://www.gold.org/goldhub/data/gold-reserves-by-country")

# Twelve Data and FMP coverage
tk = os.environ.get("TWELVEDATA_API_KEY")
if tk:
    save("td_usage.json", f"https://api.twelvedata.com/api_usage?apikey={tk}")
    td = {}
    for sym in ["ACWI", "TLT", "TIP", "DBC", "IEF", "CPER", "EUR/USD", "USD/CHF", "USD/SGD", "USD/JPY", "USD/CNY", "XAU/USD", "SPX", "VIX", "ZQ1!", "SPY"]:
        try:
            rows = S.twelvedata(sym, 5)
            td[sym] = {"ok": True, "last": rows[-1]}
        except Exception as e:  # noqa: BLE001
            td[sym] = {"ok": False, "err": str(e)[:160]}
    (OUT / "td_symbols.json").write_text(json.dumps(td, indent=1))
if S.fmp_key():
    fm = {}
    for sym in ["^GSPC", "^SP500TR", "ACWI", "^VIX", "ZQUSD", "GCUSD"]:
        try:
            rows = S.fmp_eod(sym, "2026-11-01")
            fm[sym] = {"ok": True, "last": rows[-1] if rows else None, "n": len(rows)}
        except Exception as e:  # noqa: BLE001
            fm[sym] = {"ok": False, "err": str(e)[:160].replace(S.fmp_key(), "KEY")}
    (OUT / "fmp_symbols.json").write_text(json.dumps(fm, indent=1))

(OUT / "log.json").write_text(json.dumps(log, indent=1))
print(json.dumps(log, indent=1))
