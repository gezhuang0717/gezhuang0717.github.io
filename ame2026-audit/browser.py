import sys
from concurrent.futures import ThreadPoolExecutor
from playwright.sync_api import sync_playwright
urls=['https://gezhuang0717.github.io/','https://gezhuang0717.github.io/igisol.github.io/','https://gezhuang0717.github.io/traps.github.io/','https://users.jyu.fi/~zgexy/']
import csv,io,pathlib
import json,subprocess
expected=json.loads(subprocess.check_output(['node','-e',"""const r=require('./static/js/nuclear-reference-evidence.js'),s=require('./static/data/nuclear-references2026/z040-059.json');
console.log(JSON.stringify(Object.fromEntries(['csv','txt'].map(t=>[t,r.serializeEvidence(s,'43-59-0',t)]))))"""]))
expected={k:v.lstrip(chr(65279)).replace(chr(13)+chr(10),chr(10)) for k,v in expected.items()}
def run(i):
 with sync_playwright() as a:
  b=a.chromium.launch()
  p=b.new_page()
  p.goto(urls[i]+'CoN_PT/#nuclide-chart',wait_until='domcontentloaded',timeout=90000)
  p.wait_for_function("document.querySelector('[data-nuclide-chart]')?.dataset.chartReady==='true'",timeout=90000)
  p.evaluate("""()=>{let index=document.querySelector('[data-nuclide-chart]').dataset.referenceIndex;
    for(const id of ['1-1-0','23-23-0','43-59-0','66-96-0','82-126-0','118-176-0']){
     let d=document.createElement('section');d.className='probe';document.body.appendChild(d);ZGNuclearReferenceEvidence.mount(d,index,id,'2026','en')
    }}""")
  p.wait_for_function("document.querySelectorAll('.probe[data-ref-ready]').length===6",timeout=120000)
  print(i,p.evaluate("""()=>Array.from(document.querySelectorAll('.probe'),d=>[d.dataset.refState,d.dataset.refReady,d.querySelectorAll('a').length,d.querySelectorAll('button[data-nc-evidence-save]').length,d.dataset.refReady==='false'?d.textContent:''])"""),flush=True)
  assert p.locator('.probe[data-ref-ready=true]').count()==6
  rows=[]
  for typ in ['csv','txt']:
   with p.expect_download(timeout=25000) as ev:p.locator('.probe[data-ref-state="43-59-0"] [data-nc-evidence-save='+typ+']').evaluate('b=>b.click()')
   blob=ev.value.path().read_text(encoding='utf-8-sig')
   rows.append(list(csv.reader(io.StringIO(blob),delimiter=',' if typ=='csv' else '\t')))
   assert '1982DE03' in blob and '10.1103/PhysRevC.25.146' in blob
   assert blob==expected[typ],(i,typ)
  print(i,'PASS CSV TXT',len(rows[0]),flush=True)
  b.close()
with ThreadPoolExecutor(4) as pool:list(pool.map(run,range(4)))
