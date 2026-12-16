from pathlib import Path
Path("refaudit").mkdir(exist_ok=True)
import json,concurrent.futures,subprocess
def fetch(item):
 k,url=item
 subprocess.run(['curl','-fsSL','--retry','3','--max-time','160',url,'-o','refaudit/'+k+'.pdf'],check=True)
 subprocess.run(['pdftotext','-layout','refaudit/'+k+'.pdf','refaudit/'+k+'.txt'],check=True)
with concurrent.futures.ThreadPoolExecutor(4) as p:list(p.map(fetch,json.load(open('static/data/nuclear-references2026/index.json'))['sources'].items()))
