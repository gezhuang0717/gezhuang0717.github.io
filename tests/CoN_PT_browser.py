#!/usr/bin/env python3
"""Read-only browser acceptance of a candidate generated from the live JYU tools.

Only the new CoN_PT HTML response is intercepted; every shared scientific
asset is fetched from the real JYU server. No existing page is changed.
"""
import csv
import io
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

base="https://users.jyu.fi/~zgexy/"
candidate=Path(sys.argv[1]).read_bytes()
out=Path("conpt-evidence");out.mkdir(exist_ok=True)
cases=[("116Sn","frdm2012",1200,900),("96Ag","ws4",390,844),("208Pb","frdm2012",1024,768)]
results=[]
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    for name,model,width,height in cases:
        ctx=browser.new_context(viewport={"width":width,"height":height},accept_downloads=True,service_workers="block")
        page=ctx.new_page()
        def intercept(r):
            u=urlsplit(r.request.url)
            if u.netloc=="users.jyu.fi" and u.path in ("/~zgexy/CoN_PT","/~zgexy/CoN_PT/","/~zgexy/CoN_PT/index.html"):
                r.fulfill(status=200,content_type="text/html; charset=utf-8",body=candidate)
            else:r.continue_()
        ctx.route("**/*",intercept)
        errors=[];requests=[];rec={"nuclide":name,"width":width,"model":model}
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("request",lambda r:requests.append(r.url))
        try:
            page.goto(base+"CoN_PT/",wait_until="domcontentloaded",timeout=60000)
            tabs=page.locator("#conpt-tabs [role=tab]")
            assert tabs.count()==2
            assert tabs.all_text_contents()==["Chart of nuclides","Periodic table & origin of the elements"]
            assert page.locator(".conpt-author a").get_attribute("href")==base
            chart=page.locator("#nuclide-chart")
            page.wait_for_function("document.querySelector('#nuclide-chart')?.dataset.chartReady==='true'",timeout=90000)
            plot=chart.locator("canvas.nc-plot:not(.nc-residual)")
            s=chart.locator("[name=nc-search]");s.fill(name);s.press("Enter")
            chart.locator("[name=nc-pchain]").select_option("Z")
            chart.locator("[name=nc-pq]").select_option("me")
            chart.locator("[name=nc-exp-filter]").select_option("all")
            chart.locator("[name=nc-max-sigma]").fill("")
            chart.locator("[data-series=ame]").check()
            chart.locator(".nc-model-series").evaluate("(e)=>e.closest('details').open=true")
            chart.locator("[data-model-series="+model+"]").check()
            page.wait_for_function("n=>{const p=document.querySelector('canvas.nc-plot:not(.nc-residual)');return p?.dataset.selectedNuclide===n&&p.dataset.selectedAmePoint==='true'&&Number(p.dataset.modelPoints)>0}",arg=name,timeout=60000)
            before=plot.evaluate("(e)=>({...e.dataset})")
            with page.expect_download(timeout=30000) as ev:chart.locator("[data-nc=pcsv]").click()
            data=ev.value
            assert data.failure() is None
            rows=list(csv.DictReader(io.StringIO(Path(data.path()).read_text(encoding="utf-8-sig"))))
            assert {"ame",model}<=set(r["series"] for r in rows if r["panel"]=="value")
            page.locator("#conpt-tab-periodic").click()
            assert not page.locator("#conpt-chart").is_visible()
            pt=page.locator("#g-ptable")
            pt.locator(".pt-cell").first.wait_for(timeout=60000)
            assert pt.locator(".pt-cell").count()==118
            pt.locator('.pt-cell[data-sym="Fe"]').click()
            assert pt.locator('.pt-cell[data-sym="Fe"]').get_attribute("class").find("sel")>=0
            pt.get_by_role("button",name="Origins",exact=True).click()
            assert pt.locator(".pt-cell").count()==118
            page.screenshot(path=str(out/("periodic-"+str(width)+".png")))
            page.locator("#conpt-tab-chart").click()
            page.wait_for_function("n=>document.querySelector('canvas.nc-plot:not(.nc-residual)')?.dataset.selectedNuclide===n",arg=name)
            assert chart.locator("[data-model-series="+model+"]").is_checked()
            assert not pt.is_visible()
            assert all("/CoN_PT/data/" not in u and "/CoN_PT/js/" not in u and "/CoN_PT/css/" not in u for u in requests)
            assert page.evaluate("window.ZGIndependentPanels.storageKey('')")=="traps.measured-masses.v1.panel.CoN-PT"
            assert not errors,errors
            rec.update(ok=True,ame_points=before["amePoints"],model_points=before["modelPoints"],elements=118)
            page.screenshot(path=str(out/("chart-"+str(width)+".png")))
            print("PASS",json.dumps(rec),flush=True)
        except Exception as e:
            rec.update(ok=False,error=str(e),page_errors=errors)
            print("FAIL",json.dumps(rec),flush=True)
            page.screenshot(path=str(out/("failure-"+str(width)+".png")))
        finally:
            results.append(rec);ctx.close()
    browser.close()
(out/"results.json").write_text(json.dumps(results,indent=2))
assert all(x["ok"] for x in results),results
