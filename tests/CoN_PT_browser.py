#!/usr/bin/env python3
"""Common CoN_PT acceptance for JYU and GitHub Pages.
Candidate mode intercepts only the six new HTML responses and uses live assets.
Built mode serves exact build bytes. Live mode intercepts nothing.
"""
import argparse
import csv
import mimetypes
import io
import json
import sys
import traceback
from pathlib import Path
from urllib.parse import urlsplit, unquote
from playwright.sync_api import sync_playwright

jyu_base="https://users.jyu.fi/~zgexy/"
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("candidate",nargs="?",type=Path)
parser.add_argument("--base-url",default=jyu_base)
parser.add_argument("--built",type=Path,help="Exact complete site artifact")
parser.add_argument("--live",action="store_true",help="Test deployed routes without interception")
parser.add_argument("--evidence",type=Path,default=Path("conpt-evidence"))
args=parser.parse_args()
base=args.base_url.rstrip("/")+"/"
origin=urlsplit(base)
prefix=origin.path
expected_files={'index.html','zh.html','fi.html','de.html','ja.html','fr.html'}
scope="CoN-PT" if base==jyu_base else "CoN-PT-"+(prefix.strip("/").replace(".","-") or "main")
if sum((args.candidate is not None,args.built is not None,args.live))!=1:parser.error("Choose candidate, --built, or --live")
if args.built:
    root=args.built.resolve(strict=True)
    assert set(p.name for p in (root/"CoN_PT").glob("*.html"))==expected_files
elif args.candidate:
    candidate_dir=args.candidate.parent
    candidates={p.name:p.read_bytes() for p in candidate_dir.glob('*.html')}
    assert set(candidates)==expected_files
out=args.evidence;out.mkdir(parents=True,exist_ok=True)

def intercept(r):
    u=urlsplit(r.request.url)
    same=(u.scheme,u.netloc)==(origin.scheme,origin.netloc)
    if args.live:
        raise AssertionError("Live tests must not intercept requests")
    if args.built:
        if not same or not u.path.startswith(prefix):
            r.abort();return
        path=(root/unquote(u.path[len(prefix):])).resolve()
        if path!=root and root not in path.parents:
            r.fulfill(status=403,body="Outside build");return
        if path.is_dir():path=path/"index.html"
        if not path.is_file():
            r.fulfill(status=404,body="Missing built asset");return
        mime=mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        r.fulfill(status=200,path=str(path),content_type=mime);return
    if same and (u.path==prefix+"CoN_PT" or u.path.startswith(prefix+"CoN_PT/")):
        key=u.path.rsplit("/",1)[-1] or "index.html"
        if key=="CoN_PT":key="index.html"
        if key not in candidates:r.fulfill(status=404,body="Unexpected candidate path");return
        r.fulfill(status=200,content_type="text/html; charset=utf-8",body=candidates[key])
    else:r.continue_()

def route_context(ctx):
    if not args.live:ctx.route("**/*",intercept)
cases=[("116Sn","frdm2012",1200,900),("96Ag","ws4",390,844),("208Pb","frdm2012",1024,768)]
results=[]
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    for name,model,width,height in cases:
        ctx=browser.new_context(viewport={"width":width,"height":height},accept_downloads=True,service_workers="block")
        page=ctx.new_page()
        route_context(ctx)
        errors=[];requests=[];rec={"nuclide":name,"width":width,"model":model}
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("request",lambda r:requests.append(r.url))
        try:
            page.goto(base+"CoN_PT/",wait_until="domcontentloaded",timeout=60000)
            tabs=page.locator("#conpt-tabs [role=tab]")
            assert tabs.count()==2
            assert tabs.all_text_contents()==["Chart of nuclides","Periodic table & origin of the elements"], tabs.all_text_contents()
            assert page.locator(".conpt-author a").get_attribute("href")==base, ("Incorrect author homepage",base,page.locator(".conpt-author a").get_attribute("href"))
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
            # Exercise three reversible cycles on the actual value/residual table.
            chart.locator("[name=nc-residual]").check()
            table=chart.locator(".nc-point-table")
            table.evaluate("(e)=>e.open=true")
            panel=table.locator("[data-nc-point-panel]")
            panel.select_option("both")
            table.locator("[name=nc-pt-all]").check()
            value=table.locator('tr[data-point-panel="value"] [data-series-id="ame"]').first
            residual=table.locator('tr[data-point-panel="residual"] [data-series-id="'+model+'"]').first
            value.wait_for();residual.wait_for()
            with page.expect_download(timeout=30000) as raw:chart.locator("[data-nc=pcsv]").click()
            raw_rows=list(csv.DictReader(io.StringIO(Path(raw.value.path()).read_text(encoding="utf-8-sig"))))
            for iteration in range(3):
                chart.locator("[data-nc-global-notation]").select_option("plusminus")
                assert " ± " in value.inner_text() and " ± " in residual.inner_text()
                chart.locator("[data-nc-global-show]").uncheck()
                assert " ± " not in value.inner_text() and " ± " not in residual.inner_text()
                chart.locator("[data-nc-reset-display]").click()
                assert "(" in value.inner_text() and "(" in residual.inner_text()
                panel.select_option("residual")
                assert table.locator('tr[data-point-panel="value"]').count()==0
                assert table.locator('tr[data-point-panel="residual"]').count()>0
                panel.select_option("both")
            with page.expect_download(timeout=30000) as checked:chart.locator("[data-nc=pcsv]").click()
            checked_rows=list(csv.DictReader(io.StringIO(Path(checked.value.path()).read_text(encoding="utf-8-sig"))))
            assert raw_rows==checked_rows,"Table/format switches changed numerical CSV"
            panel.select_option("residual")
            chart.locator("[name=nc-residual]").uncheck()
            assert table.locator('tbody tr').count()==0,"Stale residual rows"
            panel.select_option("value")
            table.locator("[name=nc-pt-all]").uncheck()
            table.evaluate("(e)=>e.open=false")
            print("PASS three value/residual/format cycles with identical CSV",name,width,flush=True)
            with page.expect_download(timeout=30000) as ev:chart.locator("[data-nc=pcsv]").click()
            data=ev.value
            assert data.failure() is None
            rows=list(csv.DictReader(io.StringIO(Path(data.path()).read_text(encoding="utf-8-sig"))))
            assert {"ame",model}<=set(r["series"] for r in rows if r["panel"]=="value"), set(r["series"] for r in rows if r["panel"]=="value")
            page.locator("#conpt-tab-periodic").click()
            assert not page.locator("#conpt-chart").is_visible()
            pt=page.locator("#g-ptable")
            pt.locator(".pt-grid .pt-cell").first.wait_for(timeout=60000)
            assert pt.locator(".pt-grid .pt-cell").count()==118, ("table count",pt.locator(".pt-grid .pt-cell").count())
            pt.locator('.pt-cell[data-sym="Fe"]').click()
            assert "sel" in (pt.locator('.pt-grid .pt-cell[data-sym="Fe"]').first.get_attribute("class") or ""), "Fe not selected"
            pt.get_by_role("tab",name="Origins",exact=True).click()
            assert pt.locator(".pt-grid .pt-cell").count()>=118, ("Origins count",pt.locator(".pt-grid .pt-cell").count())
            page.screenshot(path=str(out/("periodic-"+str(width)+".png")))
            page.locator("#conpt-tab-chart").click()
            page.wait_for_function("n=>document.querySelector('canvas.nc-plot:not(.nc-residual)')?.dataset.selectedNuclide===n",arg=name)
            assert chart.locator("[data-model-series="+model+"]").is_checked()
            assert not pt.is_visible()
            assert all("/CoN_PT/data/" not in u and "/CoN_PT/js/" not in u and "/CoN_PT/css/" not in u for u in requests)
            assert page.evaluate("window.ZGIndependentPanels.storageKey('')")=="traps.measured-masses.v1.panel."+scope
            assert not errors,errors
            rec.update(ok=True,ame_points=before["amePoints"],model_points=before["modelPoints"],elements=118)
            page.screenshot(path=str(out/("chart-"+str(width)+".png")))
            print("PASS",json.dumps(rec),flush=True)
        except Exception as e:
            rec.update(ok=False,error=traceback.format_exc(),page_errors=errors)
            print("FAIL",json.dumps(rec),flush=True)
            page.screenshot(path=str(out/("failure-"+str(width)+".png")))
        finally:
            results.append(rec);ctx.close()
    # Independent six-language acceptance; use the actual global selector and
    # retain the active tab. No science assets are intercepted.
    languages=[("en","en-US","Table","index.html"),("zh","zh-CN","周期表","zh.html"),("fi","fi-FI","Taulukko","fi.html"),("de","de-DE","Tabelle","de.html"),("ja","ja-JP","周期表","ja.html"),("fr","fr-FR","Tableau","fr.html")]
    ctx=browser.new_context(viewport={"width":1200,"height":900},service_workers="block")
    route_context(ctx)
    page=ctx.new_page()
    clean_dialogs=[]
    def dismiss_unexpected(dialog):
        clean_dialogs.append(dialog.message)
        print("UNEXPECTED CLEAN DIALOG",dialog.message,flush=True)
        dialog.dismiss()
    page.on("dialog",dismiss_unexpected)
    page.goto(base+"CoN_PT/",wait_until="domcontentloaded")
    page.wait_for_function("document.querySelector('#nuclide-chart')?.dataset.chartReady==='true'",timeout=90000)
    # Reproduce the original bug: the read-only, populated scientific example
    # must not trigger the unsaved-input warning.
    assert page.locator('[name=nc-mass-example-text]').input_value().strip()
    assert page.locator('[name=nc-mass-example-text]').get_attribute("readonly") is not None
    lang_errors=[]
    for code,locale,table_label,filename in languages:
        try:
            select=page.locator("#conpt-language")
            assert select.locator("option").count()==6
            page.locator("#conpt-tab-periodic").click()
            target=base+"CoN_PT/"+("" if code=="en" else filename)
            if select.input_value()!=target:
                select.select_option(target)
                page.wait_for_url(lambda u:urlsplit(u).path==urlsplit(target).path,wait_until="domcontentloaded",timeout=30000)
            assert page.locator("html").get_attribute("lang")==locale
            assert page.locator("#conpt-tab-periodic").get_attribute("aria-selected")=="true"
            pt=page.locator("#g-ptable")
            pt.locator(".pt-grid .pt-cell").first.wait_for(timeout=60000)
            assert pt.locator(".pt-grid .pt-cell").count()==118
            pt.get_by_role("tab",name=table_label,exact=True).wait_for()
            page.locator("#conpt-tab-chart").click()
            page.wait_for_function("document.querySelector('#nuclide-chart')?.dataset.chartReady==='true'",timeout=90000)
            labels=json.loads(page.locator("#nuclide-chart").get_attribute("data-labels"))
            assert labels["search"],labels
            if code!="en":
                assert labels["search"]!="Search nuclide", ("not localized",code)
            assert page.locator(".conpt-author a").get_attribute("href")==base, ("Incorrect author homepage",base,page.locator(".conpt-author a").get_attribute("href"))
            assert not page.locator("#g-ptable .pt-head > .pt-field").is_visible()
            assert not clean_dialogs,clean_dialogs
            print("LANG PASS",code,labels["search"],table_label,flush=True)
            page.screenshot(path=str(out/("lang-"+code+".png")))
        except Exception:
            lang_errors.append((code,traceback.format_exc()))
            print("LANG FAIL",code,lang_errors[-1][1],flush=True)
    # Also switch back to English using the same selector.
    page.locator("#conpt-language").select_option(base+"CoN_PT/")
    page.wait_for_url(lambda u:urlsplit(u).path==prefix+"CoN_PT/",wait_until="domcontentloaded",timeout=30000)
    assert page.locator("html").get_attribute("lang")=="en-US"
    assert not clean_dialogs,clean_dialogs
    assert page.locator(".conpt-author a").get_attribute("href")==base
    print("LANG PASS return to English",flush=True)
    print("AUTHOR PASS all six languages link to",base,flush=True)
    ctx.close()
    # Test the real guard: user-entered data must cause a confirmation; cancel
    # keeps the original page/input, and accepting permits the requested
    # language change. Test both outcomes rather than globally auto-accepting.
    ctx=browser.new_context(viewport={"width":1200,"height":900},service_workers="block")
    route_context(ctx)
    page=ctx.new_page()
    page.goto(base+"CoN_PT/",wait_until="domcontentloaded")
    page.wait_for_function("document.querySelector('#nuclide-chart')?.dataset.chartReady==='true'",timeout=90000)
    chart=page.locator("#nuclide-chart")
    chart.locator(".nc-mine").evaluate("(e)=>e.open=true")
    mine=chart.locator("[name=nc-mine-text]")
    sample="Z,N,value,sigma\n50,66,8,1"
    mine.fill(sample)
    guard=[]
    accept=[False]
    def decide(dialog):
        guard.append((dialog.type,dialog.message,accept[0]))
        if accept[0]:dialog.accept()
        else:dialog.dismiss()
    page.on("dialog",decide)
    target=base+"CoN_PT/zh.html"
    page.locator("#conpt-language").select_option(target)
    assert len(guard)==1 and guard[0][0]=="confirm",guard
    assert urlsplit(page.url).path==urlsplit(base+"CoN_PT/").path
    assert mine.input_value()==sample
    assert page.locator("#conpt-language").input_value()==base+"CoN_PT/"
    accept[0]=True
    page.locator("#conpt-language").select_option(target)
    page.wait_for_url(lambda u:urlsplit(u).path==urlsplit(target).path,wait_until="domcontentloaded",timeout=30000)
    assert len(guard)==2 and guard[1][0]=="confirm",guard
    assert page.locator("html").get_attribute("lang")=="zh-CN"
    print("GUARD PASS: genuine input cancel preserves data, accept changes language",flush=True)
    print("SITE ACCEPTANCE",base, "live" if args.live else "built" if args.built else "candidate",flush=True)
    ctx.close()
    browser.close()
(out/"results.json").write_text(json.dumps({"science":results,"language_errors":lang_errors,"clean_dialogs":clean_dialogs,"guard":guard},indent=2))
assert not lang_errors,lang_errors
assert not clean_dialogs,clean_dialogs
assert all(x["ok"] for x in results),results
