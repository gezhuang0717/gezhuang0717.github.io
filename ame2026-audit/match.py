import json,re,unicodedata,collections
from pathlib import Path
def clean(s):return ''.join(c for c in unicodedata.normalize('NFKD',s).casefold() if c.isalnum() and not unicodedata.category(c).startswith('Lm'))
d=json.load(open('refaudit/err.json'))
b=['']+list(map(clean,Path('refaudit/bibliography.txt').read_text().split('\f')))
left=[(k,p,s) for k,p,s in d['line'] if clean(s) not in b[int(p)]]
print(len(left),left[:3])
a=['']+Path('refaudit/ame1.txt').read_text().replace('−','-').split('\f')
for kind in ['input','adjusted']:
 for k,p,s in d[kind]:
  l=s.replace('−','-').split()
  if not any(all(t in row for t in l) for row in [' '.join(a[int(p)].splitlines()[i:i+2]) for i in range(len(a[int(p)].splitlines()))]):print(k,p,s)
print('short codes',len(set(k for q,k in d['input citation'])))
