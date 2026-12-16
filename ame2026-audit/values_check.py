from pathlib import Path
import json,re,collections
from decimal import Decimal
D=Path('static/data');R=Path('tools/data/ame2026')
def lines(n):return ['']+(R/(n+'_1.mas26')).read_text().splitlines()
M,U,V,B=map(lines,['mass','rct1','rct2','nubase'])
E=collections.defaultdict(list);count=collections.Counter()
def verify(k,pair,rec,id):
 count[k]+=1
 raw=(rec['raw'],rec['raw_uncertainty'])
 if pair!=raw:E[k+' raw'].append((id,pair,raw))
 for s,t in zip(pair,['value','uncertainty']):
  if re.fullmatch(r'[-+0-9.#Ee]+',s) and re.search(r'[0-9]',s):
   x=Decimal(s.rstrip('#').replace('#','.')) if re.fullmatch(r'[-+]?[0-9]+(?:[.#][0-9]*)?(?:E-?[0-9]+)?#?',s) else None
   if x is None:continue
   if rec[t]==None or x!=Decimal(str(rec[t])):E[k+' numeric'].append((id,s,rec[t]))
   if ('#' in s)!=rec[t+'_extrapolated']:E[k+' flag'].append((id,s,rec[t]))
  if s in ('','*') and rec[t]!=None:E[k+' missing'].append((id,s,rec[t]))
for id,r in json.loads((D/'ame2026-reactions.json').read_text())['records'].items():
 i=r['source_lines'];m=M[i['mass']];v=r['values']
 assert (int(m[9:14]),int(m[4:9]))==(r['Z'],r['N'])
 for key,l,a,b in [('me',28,42,54),('BEA',54,67,78),('qbm',81,94,105)]:verify(key,(m[l:a].strip(),m[a:b].strip()),v[key],id)
 for t,line,keys in [('rct1',U[i['rct1']],'s2n s2p qa q2bm qep qbmn'),('rct2',V[i['rct2']],'sn sp q4bm qda qpa qna')]:
  assert (int(line[1:4]),int(line[8:11]))==(r['A'],r['Z'])
  for j,key in enumerate(keys.split()):
   p=line[12+j*22:34+j*22].split()
   verify(t,tuple((p+[''])[:2]),v[key],id)
for r in json.loads((D/'nuclear-states2026.json').read_text())['states']:
 l=B[r['source_line']];id=r['id']
 assert (int(l[:3]),int(l[4:7]),int(l[7]))==(r['A'],r['Z'],r['source_state_index'])
 for k,i,j,a,b in [('mass_excess',18,31,31,42),('excitation',42,54,54,65),('half_life',69,78,81,88)]:verify(k,(l[i:j].strip(),l[a:b].strip()),r[k],id)
 for k,x,y in [('unit',l[78:80].strip(),r['half_life']['unit']),('spin',l[88:102].strip(),r['spin_parity']),('decay',l[119:].strip(),r['decay'])]:
  if x!=y:E[k].append((id,x,y))
print(count)
for k,v in E.items():print(k,len(v),v[:2])

assert not E, "Investigate raw source mismatches"
