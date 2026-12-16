from pathlib import Path
import json,re,collections,unicodedata,hashlib
D=Path('static/data')
R=D/'nuclear-references2026'
def norm(s):return re.sub(r'\s','',unicodedata.normalize('NFKC',s)).replace('−','-').lower()
def pdf(k):return ['']+[norm(p) for p in Path('refaudit/'+k+'.txt').read_text().split('\f')[:-1]]
B,N,A,I=map(pdf,['bibliography','nubase','ame1','ame2'])
st={s['id']:s for s in json.loads((D/'nuclear-states2026.json').read_text())['states']}
states={};eq={};bib={};errors=collections.defaultdict(list);counts=collections.Counter()
def check(k,cond,*row):
 counts[k]+=1
 if not cond:errors[k].append(row)
for f in sorted(R.glob('z*.json')):
 d=json.loads(f.read_text())
 for k,v in d['bibliography'].items():
  if k in bib:check('same citation',bib[k]==v,k)
  bib[k]=v
 for k,v in d['equations'].items():
  if k in eq:check('same input',eq[k]==v,k)
  eq[k]=v
 states.update(d['states'])
print('state differences',set(st)^set(states))
for k,(p,line,*rest) in bib.items():
 check('key',norm(k) in B[int(p)],k,p)
 check('line',norm(line) in B[int(p)],k,p,line)
for k,v in states.items():
 check('identity',v[0].split('[')[0]==str(st[k]['A'])+st[k]['element'],k,v[0])
 check('page',0<int(v[1])<len(N),k)
 for t,c,r,key,bp,p,status in v[5]:
  check('ref',norm(r) in N[int(p)],k,r,p)
  if key:check('join',key in bib and bp==bib[key][0],k,key,bp)
  else:check('unresolved',False,k,r,status)
 for q,w,p,j,status in v[6]:
  check('influence',norm(w) in I[int(p)],k,q,w,p)
  check('equation',j in eq,k,j,status)
 for j in v[7]:check('mentions',j in eq,k,j)
for k,vs in eq.items():
 for p,deg,x,y,r,keys,lab in vs:
  check('ame1 page',0<int(p)<len(A),k,p)
  for key in keys:check('input citation',key in bib,k,key)
  for kind,raw in [('input',x),('adjusted',y)]:
   if raw:check(kind,norm(raw) in A[int(p)],k,p,raw)
for k,n in counts.items():print(k,n,len(errors[k]),str(errors[k][:2])[:160])
print('bib',len(bib),'eq',len(eq),'catalogue',hashlib.sha256((D/'nuclear-states2026.json').read_bytes()).hexdigest())
Path('refaudit/err.json').write_text(json.dumps(errors,indent=2))
Path('refaudit/bib.json').write_text(json.dumps(bib))
