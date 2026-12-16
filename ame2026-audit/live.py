from pathlib import Path
import urllib.request,sys,time,json,concurrent.futures,hashlib
D=Path('static')
R=D/'data/nuclear-references2026'
paths=[*R.glob('*.json'), D/'data/nuclear-references2026-reviewed.json',D/'js/nuclear-reference-evidence.js',D/'js/ame-display-precision.js',D/'js/ame-evaluated.js',D/'data/ame2026-mass-full.txt',D/'data/ame2026-mass-rounded.txt']
urls=['https://gezhuang0717.github.io/','https://gezhuang0717.github.io/igisol.github.io/','https://gezhuang0717.github.io/traps.github.io/','https://users.jyu.fi/~zgexy/']
def check(t):
 i,p=t
 u=urls[i]+p.relative_to(D).as_posix()
 for j in range(3):
  try:
   with urllib.request.urlopen(u+'?check='+str(time.time_ns()),timeout=40) as r:b=r.read()
   if b.startswith(b'\x1f\x8b'):b=__import__('gzip').decompress(b)
   print(i,p.name,'PASS' if b==p.read_bytes() else ('DIFFERENT',len(b),hashlib.sha256(b).hexdigest()),flush=True)
   break
  except Exception as e:
   if j==2:print(i,p.name,e,flush=True)
with concurrent.futures.ThreadPoolExecutor(5) as pool:list(pool.map(check,[(i,p) for p in paths for i in range(4)]))
