import re,json,subprocess,concurrent.futures,urllib.parse
from pathlib import Path
src=Path('static/js/nuclear-reference-evidence.js').read_text()
doi=set(re.findall(r'"(10\.\d+/[^"]+)"',src))|{v[2] for v in json.load(open('refaudit/bib.json')).values() if len(v)>2}|{'10.1088/1674-1137/aebce'+c for c in 'bcd'}
def test(u):
 r=subprocess.run(['curl','-fsSL','--max-time','35','--retry','1','-w','\n%{http_code} %{url_effective}',u],capture_output=True)
 s,_,meta=r.stdout.rpartition(b'\n')
 if 'crossref' in u and r.returncode==0:
  d=json.loads(s)['message'];print(u,d.get('title',[''])[0][:80],d.get('volume'),d.get('page'),flush=True)
 else: print(u,meta.decode()[:105],len(s),flush=True)
with concurrent.futures.ThreadPoolExecutor(4) as p:list(p.map(test,['https://api.crossref.org/works/'+d for d in doi]+['https://doi.org/'+d for d in doi]+['https://www.nndc.bnl.gov/nsr/nsrlink.jsp?'+k+',H' for k in ['1982DE03','2004VO16','1997PR02']]+re.findall(r'"(https://[^"]+)"',src[0:src.index('const relatedResources')+130])[-9:]))
