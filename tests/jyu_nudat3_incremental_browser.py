#!/usr/bin/env python3
"""Test existing live JYU HTML with only intended candidate modifications.
No production writes. All other science scripts/data come from actual JYU."""
import sys
import io
import csv
from pathlib import Path
from urllib.parse import urlsplit,unquote
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import JYU_NuDat3_install as M
sources={p:M.read_url(M.BASE+p,M.MAX_HTML,"users.jyu.fi") for p in M.PAGES}
pages={p:M.decoded(M.patch(b)) for p,b in sources.items()}
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(max_workers=6) as pool:
    data=dict(zip(M.MANIFEST,pool.map(M.fetch_one,M.MANIFEST)))
entries=M.validate_catalogue(data["catalogue.csv"])
assert entries==46
def serve(r):
    u=urlsplit(r.request.url)
    if u.netloc=="users.jyu.fi" and u.path.startswith("/~zgexy/"):
        rel=unquote(u.path[len("/~zgexy/"):])
        if rel.endswith("/"):rel+="index.html"
        if rel in pages:
            r.fulfill(status=200,content_type="text/html; charset=utf-8",body=pages[rel]);return
        if rel.startswith(M.DIRECTORY) and rel[len(M.DIRECTORY):] in data:
            r.fulfill(status=200,content_type="text/csv; charset=utf-8",body=data[rel[len(M.DIRECTORY):]]);return
    r.continue_()
cases=[
    ("lab/","NuDat3_E2plus_first.csv","keV",1200),
    ("zh-hans/lab/","NuDat3_binding_energy_per_nucleon.csv","keV/nucleon",390),
    ("CoN_PT/","NuDat3_Q_beta_minus.csv","keV",1024),
    ("fr/lab-panel/","NuDat3_independent_fission_yield_U235.csv","fraction per fission",1200),
    ("CoN_PT/zh.html","JYFLTRAP_2021_2026_scope.csv","coverage flag",390),
]
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    for path,name,unit,width in cases:
        ctx=browser.new_context(viewport={"width":width,"height":900},accept_downloads=True,service_workers="block")
        ctx.route("**/*",serve);p=ctx.new_page();errors=[]
        p.on("pageerror",lambda e:errors.append(str(e)))
        p.goto(M.BASE+path,wait_until="domcontentloaded",timeout=60000)
        p.wait_for_function("document.querySelector('#nuclide-chart')?.dataset.chartReady==='true'",timeout=90000)
        root=p.locator("#nuclide-chart");mine=root.locator(".nc-mine")
        mine.evaluate("(e)=>e.open=true")
        toggle=mine.locator("[name=nc-mine-use-examples]");toggle.check()
        p.wait_for_function("document.querySelector('[name=nc-mine-example]')?.options.length===47",timeout=30000)
        mine.locator("[name=nc-mine-example]").select_option(name)
        p.wait_for_function("document.querySelector('.nc-mine-status')?.dataset.mineReady==='true'",timeout=30000)
        assert mine.locator("[name=nc-mine-text]").input_value()==data[name].decode("utf-8")
        assert p.locator(".nc-mine-status").get_attribute("data-mine-unit")==unit
        mine.locator("[data-nc=mine-clear]").click()
        assert mine.locator("[name=nc-mine-text]").input_value()==""
        assert not toggle.is_checked()
        assert not errors,errors
        print("BROWSER PASS",path,name,unit,width,flush=True)
        ctx.close()
    browser.close()
print("JYU NUDAT3 CANDIDATE PASS: 18 exact HTML inputs; 49 pinned files; 46 catalogue entries; 5 representative browser imports and clear.")
