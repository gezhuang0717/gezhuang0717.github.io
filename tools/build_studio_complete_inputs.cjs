/* Build complete, lossless-column AME2026/NUBASE2026 teaching inputs.
 * Node.js 20+, no third-party packages. Original evaluations are read-only.
 * CSV and tab-delimited TXT have identical cells; raw records/qualifiers retained.
 */
'use strict';
const MASS_KEYS=['ME [keV]','BE/A [keV/nucleon]','Q(beta-) [keV]','Atomic mass [u]'];
const REACTION_KEYS=['S2n [keV]','S2p [keV]','Q(alpha) [keV]','Q(2beta-) [keV]','Q(ECp) [keV]','Q(beta-n) [keV]','Sn [keV]','Sp [keV]','Q(4beta-) [keV]','Q(d,alpha) [keV]','Q(p,alpha) [keV]','Q(n,alpha) [keV]'];
const NUBASE_KEYS=['State ME [keV]','Excitation energy [keV]','Half-life [s]'];
const SOURCES={'mass':'tools/data/ame2026/mass.mas26','rct1':'tools/data/ame2026/rct1.mas26','rct2':'tools/data/ame2026/rct2.mas26','nubase':'tools/data/ame2026/nubase.mas26'};
const STEMS={ame:'AME2026_full_evaluation',nubase:'NUBASE2026_all_states'};
const FOLDER='static/data/examples/nudat3/';
const PIN={mass:'599310803ed9103db03ebd3c133d8b5320ded417',rct1:'a7065bc1a215556b1a1219d6f0d51c51ceefc120',rct2:'bc7e994f732b4f0e30bb6c2a17e6e9c465b455cc',nubase:'e8f6a92a8668543a1a2fcd92d9ed6f4d04056dbf'};
const FACTORS={ys:'0.000000000000000000000001',zs:'0.000000000000000000001',as:'0.000000000000000001',fs:'0.000000000000001',ps:'0.000000000001',ns:'0.000000001',us:'0.000001',ms:'0.001',s:'1',m:'60',h:'3600',d:'86400',y:'31556926.08',ky:'31556926080',My:'31556926080000',Gy:'31556926080000000',Ty:'31556926080000000000',Py:'31556926080000000000000',Ey:'31556926080000000000000000',Zy:'31556926080000000000000000000',Yy:'31556926080000000000000000000000'};
const token=s=>/^[+-]?\d+(?:(?:\.\d*)?#?|#\d+)$/.test(String(s??'').trim());
const clean=s=>String(s??'').trim();
const unflag=s=>clean(s).endsWith('#')?clean(s).slice(0,-1):clean(s).replace('#','.');
const numeric=s=>token(s)?Number(unflag(s)):null;
function parts(raw){if(!token(raw))throw Error('Not a decimal token: '+raw);const s=unflag(raw),m=/^([+-]?)(\d+)(?:\.(\d*))?$/.exec(s);return {n:BigInt((m[1]==='-'?'-':'')+m[2]+(m[3]||'')),scale:(m[3]||'').length,flag:clean(raw).includes('#')};}
function decimal(n,scale,flag=false){const sign=n<0n?'-':'',d=(n<0n?-n:n).toString().padStart(scale+1,'0');return sign+(scale?d.slice(0,-scale)+'.'+d.slice(-scale):d)+(flag?'#':'');}
function multiply(a,b){const x=parts(a),y=parts(b);return decimal(x.n*y.n,x.scale+y.scale,x.flag||y.flag);}
function shift(a,exp){const x=parts(a);let scale=x.scale-exp,n=x.n;if(scale<0){n*=10n**BigInt(-scale);scale=0;}return decimal(n,scale,x.flag);}
function atom(whole,frac,sigma){const x=parts(frac),scale=x.scale+6;return [decimal(BigInt(whole)*10n**BigInt(scale)+x.n,scale,x.flag),token(sigma)?shift(sigma,-6):sigma];}
function lines(raw){return String(raw).split(/\r?\n/);}
function cell(l,a,b){return l.slice(a,b).trim();}
function pair(row,keys,key,v,s){if(!keys.includes(key))throw Error('Unexpected quantity');row[key]=v;row[key+'_sigma']=s;if(token(s)&&numeric(s)<0)throw Error('Negative source uncertainty');}
function delimited(headers,rows,sep=','){const enc=v=>{const s=String(v??'');return s.includes(sep)||/["\r\n]/.test(s)?'"'+s.replace(/"/g,'""')+'"':s;};return [headers,...rows.map(r=>headers.map(k=>r[k]??''))].map(r=>r.map(enc).join(sep)).join('\n')+'\n';}
const cols=keys=>keys.flatMap(k=>[k,k+'_sigma']);
function generate(input){
 const mass=new Map(),reactionSeen=[new Set(),new Set()],states=new Set();
 const identity=(z,n)=>z+','+n;
 for(const [i,l] of lines(input.mass).entries()){
  const n=cell(l,4,9),z=cell(l,9,14),a=cell(l,14,19);
  if(![n,z,a].every(x=>/^\d+$/.test(x)))continue;
  const N=+n,Z=+z,A=+a,key=identity(Z,N),element=cell(l,20,23);
  if(A!==Z+N||A<1||mass.has(key))throw Error('Invalid AME mass identity at '+(i+1));
  const r={Z,N,A,nuclide:A+element,state:'g',source_state_index:0,measurement_id:'AME2026-'+Z+'-'+N+'-0',source_kind:'AME2026 published ground-state evaluation',reference:'https://amdc.impcas.ac.cn/masstables/Ame2026/',mass_source_line:i+1,origin:cell(l,23,27),beta_direction:cell(l,72,75),mass_raw_record:l};
  pair(r,MASS_KEYS,MASS_KEYS[0],cell(l,28,42),cell(l,42,54));
  pair(r,MASS_KEYS,MASS_KEYS[1],cell(l,54,65),cell(l,65,72));
  pair(r,MASS_KEYS,MASS_KEYS[2],cell(l,75,86),cell(l,86,96));
  const a0=l.slice(96).trim().split(/\s+/);if(a0.length!==3||!a0.every(token))throw Error('Invalid AME atomic token at '+(i+1));
  pair(r,MASS_KEYS,MASS_KEYS[3],...atom(...a0));r.atomic_integer_raw=a0[0];r.atomic_micro_u_raw=a0[1];r.atomic_sigma_micro_u_raw=a0[2];
  if(r.beta_direction!=='B-')throw Error('Unexpected beta direction');
  mass.set(key,r);
 }
 for(const [j,src] of ['rct1','rct2'].entries())for(const [i,l] of lines(input[src]).entries()){
  const a=cell(l,1,4),z=cell(l,8,11);if(![a,z].every(x=>/^\d+$/.test(x)))continue;
  const A=+a,Z=+z,N=A-Z,key=identity(Z,N),r=mass.get(key);
  if(!r||reactionSeen[j].has(key)||r.nuclide!==A+cell(l,5,8))throw Error('Reaction/mass identity mismatch at '+src+':'+(i+1));
  reactionSeen[j].add(key);r[src+'_source_line']=i+1;r[src+'_raw_record']=l;
  for(let k=0;k<6;k++){const a=cell(l,12+k*18,30+k*18).split(/\s+/);
   if(a.length===1&&a[0]==='*')pair(r,REACTION_KEYS,REACTION_KEYS[j*6+k],'*','');
   else if(a.length===2&&a.every(token))pair(r,REACTION_KEYS,REACTION_KEYS[j*6+k],...a);
   else throw Error('Invalid '+src+' token at '+(i+1)+' field '+k);}
 }
 const nrows=[];
 for(const [i,l] of lines(input.nubase).entries()){
  if(!/^\d{3} \d{4} /.test(l))continue;
  const A=+l.slice(0,3),Z=+l.slice(4,7),N=A-Z,index=+l.slice(7,8),key=Z+','+N+','+index;
  if(A<1||N<0||states.has(key))throw Error('Invalid/duplicate NUBASE identity at '+(i+1));states.add(key);
  const label=cell(l,16,17),element=cell(l,11,16).replace(/^\d+/,'');
  const rawLife=cell(l,69,78),rawSigma=cell(l,81,88),unit=cell(l,78,80),factor=FACTORS[unit];
  const r={Z,N,A,nuclide:A+element,state:index===0?'g':label||'state-'+index,source_state_index:index,measurement_id:'NUBASE2026-'+Z+'-'+N+'-'+index,source_kind:'NUBASE2026 published state evaluation',reference:'https://doi.org/10.1088/1674-1137/aebced',source_line:i+1,state_label_raw:label,excitation_origin:cell(l,65,67),ordering_uncertain:cell(l,67,68),ordering_inverted:cell(l,68,69),half_life_raw:rawLife,half_life_unit:unit,half_life_uncertainty_raw:rawSigma,half_life_status:rawLife==='stbl'?'stable':!rawLife?'missing':token(rawLife)&&factor?'finite': 'qualified / unconverted',spin_parity:cell(l,88,102),ensdf_year_raw:cell(l,102,104),branching_and_abundance_raw:cell(l,119,l.length),raw_record:l};
  pair(r,NUBASE_KEYS,NUBASE_KEYS[0],cell(l,18,31),cell(l,31,42));
  pair(r,NUBASE_KEYS,NUBASE_KEYS[1],cell(l,42,54),cell(l,54,65));
  // Stable, limits, missing, qualified/asymmetric uncertainties remain raw;
  // never turn them into zero or a symmetric error.
  pair(r,NUBASE_KEYS,NUBASE_KEYS[2],r.half_life_status==='finite'?multiply(rawLife,factor):'',r.half_life_status==='finite'&&token(rawSigma)?multiply(rawSigma,factor):'');
  nrows.push(r);
 }
 if(mass.size!==3723||reactionSeen.some(s=>s.size!==mass.size)||nrows.length!==6151)throw Error('Unexpected complete source coverage');
 const mrows=[...mass.values()],common=['Z','N','A','nuclide','state'];
 const mh=[...common,...cols([...MASS_KEYS,...REACTION_KEYS]),'source_state_index','measurement_id','source_kind','reference','mass_source_line','rct1_source_line','rct2_source_line','origin','beta_direction','atomic_integer_raw','atomic_micro_u_raw','atomic_sigma_micro_u_raw','mass_raw_record','rct1_raw_record','rct2_raw_record'];
 const nh=[...common,...cols(NUBASE_KEYS),'source_state_index','measurement_id','source_kind','reference','source_line','state_label_raw','excitation_origin','ordering_uncertain','ordering_inverted','half_life_raw','half_life_unit','half_life_uncertainty_raw','half_life_status','spin_parity','ensdf_year_raw','branching_and_abundance_raw','raw_record'];
 const sets={ame:{headers:mh,rows:mrows,quantities:[...MASS_KEYS,...REACTION_KEYS]},nubase:{headers:nh,rows:nrows,quantities:NUBASE_KEYS}};
 const files={};for(const [k,d] of Object.entries(sets))for(const [ext,sep] of [['csv',','],['txt','\t']])files[STEMS[k]+'.'+ext]=delimited(d.headers,d.rows,sep);
 const summary=Object.fromEntries(Object.entries(sets).map(([k,d])=>[k,{rows:d.rows.length,columns:d.headers.length,numeric:Object.fromEntries(d.quantities.map(q=>[q,{values:d.rows.filter(r=>token(r[q])).length,uncertainties:d.rows.filter(r=>token(r[q+'_sigma'])).length,value_flags:d.rows.filter(r=>token(r[q])&&r[q].includes('#')).length,uncertainty_flags:d.rows.filter(r=>token(r[q+'_sigma'])&&r[q+'_sigma'].includes('#')).length}]))}]));
 return {files,summary,sets};
}
module.exports={generate,delimited,SOURCES,PIN,FOLDER,STEMS,MASS_KEYS,REACTION_KEYS,NUBASE_KEYS,token,numeric};
if(require.main===module){
 const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),root=path.resolve(__dirname,'..'),check=process.argv.includes('--check'),input={};
 for(const [key,p] of Object.entries(SOURCES)){const b=fs.readFileSync(path.join(root,p)),sha=crypto.createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');if(sha!==PIN[key])throw Error('Source Git blob mismatch: '+p);input[key]=b.toString('utf8');}
 const out=generate(input);for(const [name,raw] of Object.entries(out.files)){const p=path.join(root,FOLDER,name);if(check){if(!fs.readFileSync(p).equals(Buffer.from(raw)))throw Error('Generated data mismatch: '+name);}else fs.writeFileSync(p,raw);}
 console.log(JSON.stringify(out.summary,null,2));
}
