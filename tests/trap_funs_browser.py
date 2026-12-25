#!/usr/bin/env python3
"""Real browser acceptance for trap_funs. Candidate: live shared assets.
Built: exact site tree. Live: actual published HTML."""
import argparse,json,math,mimetypes,re,traceback
from pathlib import Path
from urllib.parse import urlsplit,unquote
from playwright.sync_api import sync_playwright
ap=argparse.ArgumentParser()
ap.add_argument("candidate",nargs="?",type=Path)
ap.add_argument("--base-url",required=True)
ap.add_argument("--built",type=Path)
ap.add_argument("--live",action="store_true")
a=ap.parse_args()
base=a.base_url.rstrip("/")+"/";origin=urlsplit(base);prefix=origin.path
traps=base.endswith("/traps.github.io/")
assert sum((a.candidate is not None,a.built is not None,a.live))==1
expected={"index.html","zh.html","fi.html","de.html","ja.html","fr.html"}
root=a.built.resolve() if a.built else None
pages={p.name:p.read_bytes() for p in a.candidate.parent.glob("*.html")} if a.candidate else {}
if pages:assert set(pages)==expected
out=Path("trap-funs-evidence");out.mkdir(exist_ok=True)
def route(r):
    u=urlsplit(r.request.url)
    same=(u.scheme,u.netloc)==(origin.scheme,origin.netloc)
    if root:
        if not same or not u.path.startswith(prefix):r.abort();return
        p=(root/unquote(u.path[len(prefix):])).resolve()
        if root not in p.parents and p!=root:r.abort();return
        if p.is_dir():p=p/"index.html"
        if not p.is_file():r.fulfill(status=404,body="Missing built asset");return
        r.fulfill(status=200,path=str(p),content_type=mimetypes.guess_type(str(p))[0] or "application/octet-stream");return
    if same and u.path.startswith(prefix+"trap_funs/"):
        key=u.path.rsplit("/",1)[-1] or "index.html"
        if key not in pages:r.fulfill(status=404,body="Missing candidate");return
        r.fulfill(status=200,content_type="text/html; charset=utf-8",body=pages[key]);return
    r.continue_()
def context(browser,width):
    c=browser.new_context(viewport={"width":width,"height":900},accept_downloads=True,service_workers="block")
    if not a.live:c.route("**/*",route)
    return c
# A DOM canvas can exist but remain blank if a required script was forbidden.
# Test the principal visible 2D plot after the corresponding model has initialized.
def plotted(page, section):
    page.wait_for_function("""selector=>{
      const box=document.querySelector(selector);if(!box)return false;
      return [...box.querySelectorAll('canvas')].filter(c=>c.clientWidth>0&&c.clientHeight>0).some(c=>{
        const ctx=c.getContext('2d');if(!ctx||c.width<10||c.height<10)return false;
        const image=ctx.getImageData(0,0,c.width,c.height).data;
        const step=4*Math.max(1,Math.floor(image.length/4/25000));const colors=new Set();
        for(let i=0;i<image.length;i+=step){if(image[i+3])colors.add(image[i]+','+image[i+1]+','+image[i+2]);if(colors.size>=4)return true;}
        return false;
      });
    }""",arg=section,timeout=30000)
keys=["penning","mr","tof","pi","rfq"]+(["laser"] if traps else [])
errors=[];results=[]
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    for width in (1200,390,1024):
        ctx=context(browser,width);p=ctx.new_page();err=[];bad=[]
        p.on("pageerror",lambda e:err.append(str(e)))
        p.on("response",lambda r:bad.append([r.status,r.url]) if r.status>=400 and urlsplit(r.url).netloc==origin.netloc else None)
        try:
            p.goto(base+"trap_funs/",wait_until="domcontentloaded",timeout=60000)
            tabs=p.locator("#tf-tabs [role=tab]")
            assert tabs.evaluate_all("(els)=>els.map(e=>e.dataset.tfTab)")==keys
            assert p.locator(".tf-author a").get_attribute("href")==base
            assert p.locator("#g-laser").count()==int(traps)
            assert p.locator("#g-ptable").count()==0
            assert p.locator("#nuclide-chart").count()==0
            assert p.locator("#tf-language option").count()==6
            assert p.locator("#tf-penning").is_visible()
            # Test the original live simulation control and data-backed tools.
            p.wait_for_function("document.querySelector('[data-trap2d]') && document.querySelector('#zg-ratio-o')?.textContent.trim()",timeout=30000)
            p.locator("#zg-ratio").fill("24")
            p.wait_for_function("Number(document.querySelector('#zg-ratio-o').textContent)===24",timeout=10000)
            assert p.locator("[data-trap3d] canvas").count()>0
            p.wait_for_function("document.querySelector('#g-hl .g-pair')?.textContent.trim() && document.querySelector('#g-quiz .g-q')?.textContent.trim()",timeout=90000)
            assert not p.locator("#g-hl").is_visible() and not p.locator("#g-quiz").is_visible()
            for k in keys[1:]:
                p.locator("#tf-tab-"+k).click()
                box=p.locator("#g-"+k)
                assert box.is_visible(),k
                assert not p.locator("#tf-penning").is_visible()
                assert p.locator("#tf-tab-"+k).get_attribute("aria-selected")=="true"
                for other in keys[1:]:
                    if k!=other:assert not p.locator("#g-"+other).is_visible(),(k,other)
                assert box.locator("canvas").count()>0,k
                if k=="mr":
                    slider=box.locator('input[type=range][name=laps]').first
                    slider.fill("40")
                    p.wait_for_function("Number(document.querySelector('#g-mr input.g-num[data-for=laps]').value)===40",timeout=10000)
                    assert box.locator(".g-msg").first.inner_text().strip()
                elif k=="tof":
                    button=box.locator('[data-act=shot]').first
                    before=box.locator(".g-msg").first.inner_text()
                    button.click()
                    p.wait_for_function("old=>document.querySelector('#g-tof .g-msg').textContent!==old",arg=before,timeout=10000)
                elif k=="pi":
                    slider=box.locator('input[type=range][name=tacc]').first
                    slider.fill("100")
                    p.wait_for_function("Number(document.querySelector('#g-pi-classic input.g-num[data-for=tacc]').value)===100",timeout=10000)
                    assert box.locator(".pi-freq").first.inner_text().strip()
                elif k=="rfq":
                    box.locator('input[type=range][name=cycles]').first.fill("80")
                    p.wait_for_function("Number(document.querySelector('#g-rfq input.g-num[data-for=cycles]').value)===80",timeout=10000)
                    assert box.locator(".rfq-out").first.inner_text().strip()
                    if traps:assert p.locator("#rfq-workbench").is_visible()
                elif k=="laser":
                    assert box.locator("[data-laser=molasses]").is_visible()
                    assert box.locator("[data-local-tab]").count()>=5
                    assert p.locator("[data-laser=molasses] canvas").count()>0
                    for name,tool in (("ground","sideband"),("sympathetic","pair")):
                        if not box.locator("[data-local-tab="+name+"]").count():continue
                        box.locator("[data-local-tab="+name+"]").click()
                        p.wait_for_selector("[data-laser-lab="+tool+"][data-ready] svg",timeout=15000)
                if k!="laser":plotted(p,"#g-"+k)
                print("TOOL PASS",width,k,flush=True)
                p.screenshot(path=str(out/f"{width}-{k}.png"))
            p.locator("#tf-tab-penning").click()
            assert p.locator("#tf-penning").is_visible()
            assert p.locator("#zg-ratio").input_value()=="24"
            # Real-data regression: manual values must not appear editable while calibrated.
            if not traps: # the calibrated Penning workbench of the Traps site has its own layout
                p.locator("#penning-fancier-tab").click()
                pp=p.locator("#penning-motion-fancier")
                p.wait_for_function("document.querySelector('#penning-motion-fancier input[name=B]')?.disabled",timeout=30000)
                plotted(p,"#penning-motion-fancier")
                for name in ("B","voltage","d"):
                    assert pp.locator(f"input[name={name}]").is_disabled(),name
                    assert pp.locator(f"input[name={name}]").locator("xpath=ancestor::label").locator(".wb-paired-range").is_disabled(),name
                pp.locator(".zg-cal-toggle").click()
                pp.locator("[name=cal-on]").uncheck()
                assert pp.locator("input[name=B]").is_enabled()
                pp.locator(".zg-cal-x").click()
                pp.locator("input[name=B]").fill("5")
                pp.locator(".zg-cal-toggle").click()
                pp.locator("[name=cal-on]").check()
                pp.locator(".zg-cal-x").click()
                assert pp.locator("input[name=B]").is_disabled()
                assert float(pp.locator("input[name=B]").input_value())==5
            # Contaminants + simulation and Bonding inside every ion-trap tool (static/js/trap-ions.js).
            for key,tool,view in (("mr","g-mr","tof"),("tof","g-tof","icr"),("pi","g-pi","pi"),("penning","penning-tools","pt")):
                p.locator("#tf-tab-"+key).click()
                p.locator(f"#{key}-contaminants-tab").click()
                panel=p.locator(f"#{tool} [data-local-panel=contaminants]")
                panel.locator("[data-play]").wait_for(timeout=60000)
                assert panel.locator("[data-view][aria-pressed=true]").get_attribute("data-view")==view
                assert urlsplit(p.url).fragment==("penning" if key=="penning" else tool)+"-contaminants"
                before=panel.locator(".pt-moment").inner_text()
                # Plan of the measurement: three methods, present and best time, picture; a wanted uncertainty ten times smaller needs a hundred times the ions.
                plan=panel.locator("[data-planner]")
                assert plan.locator("tr[data-plan-row]").count()>=6 and plan.locator("svg path").count()==3
                need=lambda: int(re.sub(r"\D","",panel.locator("[data-plan-row=icr] td").nth(6).inner_text()))
                panel.locator("[data-plan-more] > summary").click(); panel.locator("[data-plan=pl_syst]").fill("0"); panel.locator("[data-plan=pl_syst]").press("Tab")
                assert "1" in panel.locator("[data-plan-syst]").inner_text() and panel.locator("[data-plan-how]").count()==1
                many=need(); box=panel.locator("[data-plan=pl_want]"); old=float(box.input_value()); box.fill(str(old/10)); box.press("Tab")
                assert abs(need()/many-100)<1,(many,need())
                panel.locator("[data-plan=pl_want]").fill(str(old)); panel.locator("[data-plan=pl_want]").press("Tab")
                # A list of two entries gives a total and can be emptied; the second plot and a share for the reference work.
                for k in ("icr-best","pi-best"): panel.locator(f"[data-plan-add={k}]").click()
                assert panel.locator("[data-plan-list] tbody tr").count()==2 and re.search(r"\d",panel.locator("[data-plan-total]").inner_text())
                panel.locator("[data-plan-clear]").click(); assert panel.locator("[data-plan-list]").count()==0
                panel.locator("[data-plan-view]").select_option("beam"); assert panel.locator("[data-planner] svg path").count()==3; panel.locator("[data-plan-view]").select_option("time")
                panel.locator("[data-plan-share]").click(); assert need()>0 and float(panel.locator("[data-plan=pl_share]").input_value())>0
                panel.locator("[data-plan=pl_share]").fill("0"); panel.locator("[data-plan=pl_share]").press("Tab"); assert need()==many
                assert "null" not in panel.inner_text() and "NaN" not in panel.inner_text()
                panel.locator("[data-play]").click()
                p.wait_for_function("([s,t])=>document.querySelector(s).textContent!==t",arg=[f"#{tool} .pt-moment",before],timeout=10000)
                panel.locator("[data-play]").click()
                panel.locator("[data-send]").click()
                target={"mr":"#g-mr-workbench","tof":"#g-tof-workbench","pi":"#g-pi-classic","penning":"#penning-motion" if traps else "#penning-motion-advanced"}[key]
                p.locator(target).wait_for(state="visible",timeout=10000)
                assert "133Cs" in p.locator(target+(" [name=ions]" if key=="pi" else " [name=ion-0]")).first.input_value()
                if key in ("mr","tof"): # all three ions are accepted and calculated
                    p.wait_for_function("s=>{const r=document.querySelector(s),e=r.querySelector('.wb-error');return (!e||e.hidden||!e.textContent.trim())&&/Ag|Xe|1–3/.test(r.querySelector('.wb-summary').textContent)}",arg=target,timeout=10000)
                p.locator(f"#{key}-bonding-tab").click()
                p.locator(f"#{tool} [data-local-panel=bonding] .pt-bond-el").first.wait_for(timeout=30000)
                assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(width,key)
                # Measure the mass (static/js/measure-lab.js): every tool draws its pictures and gives finite numbers.
                p.locator(f"#{key}-measure-tab").click()
                panel=p.locator(f"#{tool} [data-local-panel=measure]")
                panel.locator("[data-ml-tool]").first.wait_for(timeout=60000)
                assert urlsplit(p.url).fragment==("penning" if key=="penning" else tool)+"-measure"
                names=panel.locator("[data-ml-tool]").evaluate_all("b=>b.map(x=>x.dataset.mlTool)")
                assert len(names)=={"mr":6,"tof":3,"pi":4,"penning":4}[key],names
                for name in names:
                    panel.locator(f"[data-ml-tool={name}]").click()
                    shown=panel.locator(f"[data-ml-panel={name}]")
                    shown.locator(".ml-plot svg").first.wait_for(timeout=20000)
                    assert not shown.evaluate("e=>/NaN|undefined|Infinity/.test(e.innerHTML)"),name
                    assert panel.locator("[data-ml-panel]:visible").count()==1
                    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(width,key,name)
                # The ion game: one of four answers is right, and the row counts the right ones.
                game=panel.locator("[data-ml-panel=guess]")
                game.locator("[data-ml-answer='0']").click()
                assert game.locator("[data-ml-right=true]").count()==1 and game.locator("[data-ml-answer]").count()==4
                won=game.locator("[data-ml-right=true]").get_attribute("data-ml-answer")=="0"
                assert game.locator("[data-ml-row]").get_attribute("data-ml-row")==("1" if won else "0")
                if key=="mr": # an own spectrum: two peaks 100 ns apart, times in ns, commas as decimal signs
                    mine=panel.locator("[data-ml-panel=spectrum]")
                    panel.locator("[data-ml-tool=spectrum]").click()
                    mine.locator("[data-ml=unit]").select_option("ns")
                    peak=lambda x,n,at:n*math.exp(-((x-at)/10)**2/2)
                    text="time;counts\n"+"\n".join(f"{9828000+2*i},0;{round(peak(2*i,400,100)+peak(2*i,150,200))}" for i in range(160))
                    mine.locator("[data-ml-file]").set_input_files({"name":"own.csv","mimeType":"text/csv","buffer":text.encode()})
                    p.wait_for_function("e=>e.querySelectorAll('tbody tr').length===2",arg=mine.element_handle(),timeout=20000)
                    assert "133Cs" in mine.locator("tbody tr").first.inner_text() and "9828.2" in mine.locator("tbody tr").last.inner_text()
                print("IONS PASS",width,key,flush=True)
            # Save, load and share (static/js/setup-store.js): file, undo, link and the list in this browser return the same values.
            p.locator("#tf-tab-mr").click();p.locator("#mr-advanced-tab").click()
            field=p.locator("#g-mr-workbench [name=laps]");field.wait_for(state="visible",timeout=30000)
            bar=p.locator("#g-mr > .zg-setup");bar.locator("summary").click()
            field.fill("321");field.press("Tab")
            with p.expect_download() as d:bar.locator("[data-setup=save]").click()
            saved=out/f"setup-{width}.json";d.value.save_as(str(saved))
            assert json.loads(saved.read_text(encoding="utf-8"))["values"]["laps"]=="321"
            bar.locator("[data-setup=name]").fill("mine");bar.locator("[data-setup=keep]").click()
            p.evaluate("()=>{navigator.clipboard.writeText=async t=>{window.__link=t}}")
            bar.locator("[data-setup=link]").click();p.wait_for_function("()=>window.__link");link=p.evaluate("window.__link")
            says=lambda:p.wait_for_function("()=>document.querySelector('#g-mr [data-setup=undo]')",timeout=30000)
            field.fill("222");field.press("Tab")
            bar.locator("[data-setup=file]").set_input_files(str(saved));says();assert field.input_value()=="321"
            bar.locator("[data-setup=undo]").click();p.wait_for_function("()=>document.querySelector('#g-mr-workbench [name=laps]').value==='222'",timeout=20000)
            start=p.evaluate("ZGSetup.tools.find(t=>t.host.id==='g-mr').start.get('advanced').values.laps") # as the page opened, before the contaminants filled the fields
            bar.locator("[data-setup=reset]").click();p.wait_for_function("v=>document.querySelector('#g-mr-workbench [name=laps]').value===v",arg=start,timeout=20000)
            bar.locator("[data-setup=open]").click();p.wait_for_function("()=>document.querySelector('#g-mr-workbench [name=laps]').value==='321'",timeout=20000)
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(width,"setup bar")
            p.goto("about:blank");p.goto(link,wait_until="domcontentloaded")
            p.wait_for_function("()=>document.querySelector('#g-mr-workbench [name=laps]')?.value==='321'",timeout=40000)
            assert "setup=" not in p.url and p.locator("#mr-advanced-tab").get_attribute("aria-selected")=="true",p.url
            print("SETUP PASS",width,flush=True)
            p.locator("#tf-tab-penning").click();p.locator("#penning-classic-tab").click()
            for key,sub,fragment in (("mr","advanced","g-mr-workbench"),("tof","fancier","g-tof-fancier"),("pi","fancier","g-pi-fancier")):
                p.locator("#tf-tab-"+key).click()
                p.locator("#"+key+"-"+sub+"-tab").click()
                assert urlsplit(p.url).fragment==fragment
                if key in ("mr","tof"):
                    p.wait_for_function("selector=>{const el=document.querySelector(selector+' .wb-summary');return el&&el.textContent.trim()&&!el.textContent.includes('Loading evaluated nuclear data');}",arg="#"+fragment,timeout=30000)
                plotted(p,"#"+fragment)
                if key=="tof" and not traps:
                    assert p.locator("#g-tof-fancier input[name=B]").is_disabled()
                if key=="pi" and not traps:
                    for name in ("B","u0","dch"):
                        assert p.locator(f"#g-pi-fancier input[name={name}]").is_disabled()
                p.reload(wait_until="domcontentloaded")
                assert p.locator("#tf-tab-"+key).get_attribute("aria-selected")=="true"
                assert p.locator("#"+key+"-"+sub+"-tab").get_attribute("aria-selected")=="true"
                if key!="pi":
                    p.wait_for_function("document.querySelector('[data-workbench][data-active-evaluation]')",timeout=30000)
                p.wait_for_function("document.querySelector('[data-games][data-active-evaluation]')",timeout=90000)
            assert not err,err
            assert not bad,bad
            results.append({"width":width,"tools":keys,"pass":True})
        except Exception:
            errors.append(traceback.format_exc());print("FAIL",width,errors[-1],err,bad,flush=True)
            p.screenshot(path=str(out/f"failure-{width}.png"))
        finally:ctx.close()
    ctx=context(browser,1200);p=ctx.new_page()
    p.goto(base+"trap_funs/",wait_until="domcontentloaded")
    for lang,locale in (("en","en-US"),("zh","zh-CN"),("fi","fi-FI"),("de","de-DE"),("ja","ja-JP"),("fr","fr-FR"),("en","en-US")):
        try:
            p.locator("#tf-tab-tof").click()
            p.locator("#tof-fancier-tab").click()
            dest=base+"trap_funs/"+("" if lang=="en" else lang+".html")
            sel=p.locator("#tf-language")
            if sel.input_value()!=dest:
                sel.select_option(dest)
                p.wait_for_url(lambda u:urlsplit(u).path==urlsplit(dest).path,wait_until="domcontentloaded")
            assert p.locator("html").get_attribute("lang")==locale
            assert p.locator("#tf-tab-tof").get_attribute("aria-selected")=="true"
            assert p.locator("#tof-fancier-tab").get_attribute("aria-selected")=="true"
            assert urlsplit(p.url).fragment=="g-tof-fancier"
            assert p.locator("#g-tof-fancier").is_visible()
            assert p.locator(".tf-author a").get_attribute("href")==base
            assert p.locator("#tf-tabs [role=tab]").count()==len(keys)
            assert p.locator("#g-laser").count()==int(traps)
            print("LANG PASS",lang,flush=True)
        except Exception:errors.append(traceback.format_exc());print("LANG FAIL",lang,errors[-1],flush=True)
    ctx.close();browser.close()
(out/"results.json").write_text(json.dumps({"base":base,"cases":results,"errors":errors},indent=2))
assert not errors,errors
print("TRAP FUNS ACCEPTANCE PASS",base,flush=True)
