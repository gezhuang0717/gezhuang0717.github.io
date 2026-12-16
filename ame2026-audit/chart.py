import sys
from concurrent.futures import ThreadPoolExecutor
from playwright.sync_api import sync_playwright
urls=['https://gezhuang0717.github.io/','https://gezhuang0717.github.io/igisol.github.io/','https://gezhuang0717.github.io/traps.github.io/','https://users.jyu.fi/~zgexy/']
def run(i):
 with sync_playwright() as a:
  b=a.chromium.launch()
  p=b.new_page()
  p.goto(urls[i]+'CoN_PT/#nuclide-chart',wait_until='domcontentloaded',timeout=90000)
  p.wait_for_function("document.querySelector('[data-nuclide-chart]')?.dataset.chartReady==='true'",timeout=90000)
  result=p.evaluate("""async()=>{
  const el=document.querySelector('[data-nuclide-chart]'),t=await(await fetch(el.dataset.reactions)).json();
  let cnt=0,errors=0;
  for (const r of Object.values(t.records)) for (const [k,v] of Object.entries(r.values)){
   if (k==='BE'||v.value==null||v.uncertainty==null) continue;
   const pair=[v.raw,v.raw_uncertainty], plus=ZGAMEPrecision.formatDisplayPair(pair,'?',{notation:'plusminus'}).replaceAll('#','').split(' ± ');
   const s=ZGAMEPrecision.formatDisplayPair(pair,'?',{notation:'parentheses'}),m=/^([+-]?[0-9.]+)(#?)\\(([0-9]+)(#?)\\)$/.exec(s);
   if (!m || +plus[0]!==v.value || +plus[1]!==v.uncertainty || +m[1]!==v.value || Number(m[3]+'e-'+(m[1].split('.')[1]||'').length)!==v.uncertainty || !!m[2]!==v.value_extrapolated || !!m[4]!==v.uncertainty_extrapolated)errors++;
   cnt++;
  }
  return [cnt,errors,el.dataset.covarianceStatus]
  }""")
  print(i,result,flush=True)
  assert result[:2]==[51403,0]
  b.close()
with ThreadPoolExecutor(4) as pool:list(pool.map(run,map(int,sys.argv[1:]) if sys.argv[1:] else range(4)))
