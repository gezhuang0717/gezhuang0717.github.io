/* Nuclear Data 3D Studio, pure scientific plotting core. */
(function(host,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;if(host)host.ZGNuclear3DCore=api;})(typeof window!=='undefined'?window:null,function(){
'use strict';

const finite=v=>typeof v==='number'&&Number.isFinite(v);
function number(v){if(finite(v))return v;if(typeof v!=='string')return null;const t=v.trim();return /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(t)&&Number.isFinite(Number(t))?Number(t):null;}
function datum(value,sigma=null,estimated=false,sigmaEstimated=false,basis=''){const v=number(value),s=number(sigma);return v===null?null:{v,s:s!==null&&s>=0?s:null,estimated:!!estimated,sigmaEstimated:!!sigmaEstimated,basis:String(basis||'')};}
function field(row,key){return row?.values?.[key]??null;}


function readTable(text){
 const raw=String(text).replace(/^\uFEFF/,'');if(raw.length>16000000)throw Error('Table exceeds 16 MB');
 const first=raw.split(/\r?\n/,1)[0],sep=first.includes('\t')?'\t':',';
 let rows=[],row=[],cell='',quoted=false;
 const push=()=>{row.push(cell);cell='';};
 const line=()=>{push();if(row.some(s=>s.trim()!==''))rows.push(row);row=[];if(rows.length>50001)throw Error('More than 50,000 rows');};
 for(let i=0;i<raw.length;i++){const c=raw[i];if(c==='"'){if(quoted&&raw[i+1]==='"'){cell+='"';i++;}else if(quoted||cell==='')quoted=!quoted;else throw Error('Unexpected quote');}else if(!quoted&&c===sep)push();else if(!quoted&&(c==='\n'||c==='\r')){if(c==='\r'&&raw[i+1]==='\n')i++;line();}else cell+=c;}
 if(quoted)throw Error('Unclosed quoted field');if(cell||row.length)line();
 const header=(rows.shift()||[]).map(x=>x.trim());if(!header.length||header.length>256||header.some(x=>!x)||new Set(header).size!==header.length)throw Error('Unique nonempty column headers required');if(rows.some(r=>r.length!==header.length))throw Error('Unequal row lengths');return {header,rows};
}
function importTable(text,source='Local table'){
 const t=readTable(text),idx=Object.fromEntries(t.header.map((h,i)=>[h.trim().toLowerCase(),i]));
 const cols=t.header.map((name,i)=>({key:'c'+i,label:name,unit:'',i,sigma:t.header.findIndex(x=>x===name+'_sigma'||x===name+'_uncertainty')})).filter(c=>t.rows.some(r=>number(r[c.i])!==null));
 if(!cols.length)throw Error('No numeric columns');
 const rows=t.rows.map((r,i)=>{const values=Object.create(null);for(const c of cols)values[c.key]=datum(r[c.i],c.sigma<0?null:r[c.sigma]);const coord=k=>idx[k]===undefined?null:number(r[idx[k]]);const Z=coord('z'),N=coord('n');return {id:'row-'+(i+1),label:idx.nuclide===undefined?'row '+(i+1):r[idx.nuclide],Z,N,A:coord('a')??(Z!==null&&N!==null?Z+N:null),state:idx.state===undefined?'':r[idx.state],source,values};});
 return {columns:cols.map(({key,label,unit})=>({key,label,unit})),rows,source};
}


function transform(v,mode='linear',threshold=1){if(!finite(v))return null;if(mode==='log')return v>0?Math.log10(v):null;if(mode==='symlog')return Math.sign(v)*Math.log10(1+Math.abs(v)/threshold);return v;}
function inverse(v,mode='linear',threshold=1){if(mode==='log')return 10**v;if(mode==='symlog')return Math.sign(v)*threshold*Math.expm1(Math.LN10*Math.abs(v));return v;}
function extent(values){const a=values.filter(finite);if(!a.length)return null;let lo=Infinity,hi=-Infinity;for(const x of a){lo=Math.min(lo,x);hi=Math.max(hi,x);}if(lo===hi){const d=Math.max(1,Math.abs(lo)*.05);return [lo-d,hi+d];}return [lo,hi];}
function normalize(v,d){return (v-d[0])/(d[1]-d[0]);}


function prepare(rows,opts){
 const {keys,scales=['linear','linear','linear'],limits=[],parity='all',measured=false,colourKey=keys[2],threshold=1}=opts;
 if(keys.length!==3)throw Error('Three axis keys required');
 const points=[],excluded={missing:0,log:0,range:0,flag:0,parity:0};
 for(const row of rows){const ds=keys.map(k=>field(row,k));if(ds.some(d=>!d||!finite(d.v))){excluded.missing++;continue;}if(measured&&ds.some(d=>d.estimated||d.sigmaEstimated)){excluded.flag++;continue;}if(parity!=='all'){const [z,n]=[row.Z,row.N];if(!Number.isInteger(z)||!Number.isInteger(n)||((z%2?'o':'e')+(n%2?'o':'e'))!==parity){excluded.parity++;continue;}}
 const raw=ds.map(d=>d.v),v=raw.map((x,i)=>transform(x,scales[i],threshold));if(v.some(x=>x===null||!finite(x))){excluded.log++;continue;}
 if(raw.some((x,i)=>{const [lo,hi]=limits[i]||[];return finite(lo)&&x<lo||finite(hi)&&x>hi;})){excluded.range++;continue;}
 const colour=field(row,colourKey)?.v;points.push({row,raw,v,ds,colour:finite(colour)?colour:null});}
 return {points,domains:[0,1,2].map(i=>extent(points.map(p=>p.v[i]))),excluded,total:rows.length,colourDomain:extent(points.map(p=>p.colour))};
}


function project(v,domains,camera,w,h,plane='3d'){
 const p=v.map((x,i)=>2*normalize(x,domains[i])-1),zoom=Math.min(5,Math.max(.25,camera.zoom||1)),scale=Math.min(w,h)*.31*zoom,cx=w*.50+(camera.panX||0),cy=h*.49+(camera.panY||0),map={xy:[0,1],xz:[0,2],yz:[1,2]};
 if(map[plane])return {x:cx+p[map[plane][0]]*scale,y:cy-p[map[plane][1]]*scale,depth:0};
 const az=(camera.az||0)*Math.PI/180,el=(camera.el||0)*Math.PI/180,x=Math.cos(az)*p[0]-Math.sin(az)*p[1],y=Math.sin(az)*p[0]+Math.cos(az)*p[1];
 return {x:cx+x*scale,y:cy-(Math.cos(el)*p[2]-Math.sin(el)*y)*scale,depth:Math.cos(el)*y+Math.sin(el)*p[2]};
}


function segments(points,group='Z',order='N',adjacent=true){
 const m=new Map();for(const p of points){const g=p.row[group],o=p.row[order];if(!finite(g)||!finite(o))continue;const k=String(g)+'|'+String(p.row.state||'')+'|'+String(p.row.source||'');if(!m.has(k))m.set(k,[]);m.get(k).push(p);}
 const out=[];for(const ps of m.values()){ps.sort((a,b)=>a.row[order]-b.row[order]);for(let i=1;i<ps.length;i++){const gap=ps[i].row[order]-ps[i-1].row[order];if(gap>0&&(!adjacent||gap===1))out.push([ps[i-1],ps[i]]);}}return out;
}
function mesh(points){
 const m=new Map(),duplicate=new Set();for(const p of points){const {Z,N}=p.row;if(!Number.isInteger(Z)||!Number.isInteger(N)||p.row.state&&p.row.state!=='g')continue;const k=Z+','+N;if(m.has(k))duplicate.add(k);m.set(k,p);}
 const out=[];for(const [k,p] of m){if(duplicate.has(k))continue;const {Z,N}=p.row,ids=[(Z+1)+','+N,Z+','+(N+1),(Z+1)+','+(N+1)];if(ids.every(k=>m.has(k)&&!duplicate.has(k))){const q=ids.map(k=>m.get(k));if(q.every(x=>x.row.source===p.row.source))out.push([p,q[0],q[2],q[1]]);}}return out;
}


function bins2D(points,domains,nx=24,ny=24,axes=[0,1]){
 nx=Math.max(2,Math.min(80,Math.round(nx)||24));ny=Math.max(2,Math.min(80,Math.round(ny)||24));
 const a=domains[axes[0]],b=domains[axes[1]],z=[0,1,2].find(i=>!axes.includes(i)),m=new Map();if(!a||!b||z===undefined)return [];
 for(const p of points){const fx=normalize(p.v[axes[0]],a),fy=normalize(p.v[axes[1]],b);if(!finite(fx)||!finite(fy)||fx<0||fx>1||fy<0||fy>1)continue;
 const i=Math.min(nx-1,Math.floor(fx*nx)),j=Math.min(ny-1,Math.floor(fy*ny)),key=i+','+j;let bin=m.get(key);if(!bin){bin={i,j,count:0,sum:0,x0:a[0]+i*(a[1]-a[0])/nx,x1:a[0]+(i+1)*(a[1]-a[0])/nx,y0:b[0]+j*(b[1]-b[0])/ny,y1:b[0]+(j+1)*(b[1]-b[0])/ny};m.set(key,bin);}bin.count++;bin.sum+=p.raw[z];}
 return [...m.values()].map(b=>({...b,mean:b.sum/b.count}));
}
function bins1D(points,domain,n=32,axis=2){
 n=Math.max(2,Math.min(100,Math.round(n)||32));if(!domain)return [];
 const out=Array.from({length:n},(_,i)=>({lo:domain[0]+i*(domain[1]-domain[0])/n,hi:domain[0]+(i+1)*(domain[1]-domain[0])/n,count:0}));
 for(const p of points){const t=normalize(p.v[axis],domain);if(finite(t)&&t>=0&&t<=1)out[Math.min(n-1,Math.floor(t*n))].count++;}return out;
}


const palettes={viridis:['#440154','#3b528b','#21918c','#5ec962','#fde725'],plasma:['#0d0887','#7e03a8','#cc4778','#f89540','#f0f921'],coolwarm:['#3b4cc0','#8db0fe','#dddddd','#f4987a','#b40426'],magma:['#000004','#51127c','#b73779','#fc8961','#fcfdbf'],accessible:['#0072b2','#56b4e9','#009e73','#e69f00','#d55e00']};
function color(v,domain,palette='viridis'){
 if(!finite(v)||!domain)return '#9ca3af';const p=Object.hasOwn(palettes,palette)?palettes[palette]:palettes.viridis;const t=Math.max(0,Math.min(1,normalize(v,domain))),n=t*(p.length-1),i=Math.min(p.length-2,Math.floor(n)),f=n-i;
 const a=p[i].slice(1).match(/../g).map(x=>parseInt(x,16)),b=p[i+1].slice(1).match(/../g).map(x=>parseInt(x,16));
 return '#'+a.map((x,j)=>Math.round(x+f*(b[j]-x)).toString(16).padStart(2,'0')).join('');
}


function nearest(screen,x,y,radius=14){let best=null,dist=radius**2;for(const p of screen){const d=(p.x-x)**2+(p.y-y)**2;if(d<=dist){dist=d;best=p;}}return best;}
function uncertainty(d,notation='parentheses',show=true){
 if(!d)return '—';const v=String(d.v)+(d.estimated?'#':'');if(!show)return v;if(d.s===null)return notation==='plusminus'?v+' ± ?':v+'(?)';
 const s=String(d.s)+(d.sigmaEstimated?'#':'');if(notation==='plusminus')return v+' ± '+s;
 const decimals=x=>{const [a,b='0']=String(x).toLowerCase().split('e');return Math.max(0,(a.split('.')[1]||'').length-Number(b));};
 const n=Math.max(decimals(d.v),decimals(d.s));if(n>18||Math.abs(d.v)>=1e21||Math.abs(d.s)*10**n>Number.MAX_SAFE_INTEGER)return v+' ± '+s;
 return d.v.toFixed(n)+(d.estimated?'#':'')+'('+Math.round(d.s*10**n)+(d.sigmaEstimated?'#':'')+')';
}


function delimited(headers,rows,sep=','){const enc=v=>{if(v===null||v===undefined)return '';let s=String(v);if(typeof v==='string'&&/^[\t\r\n ]*[=+\-@]/.test(s))s="'"+s;return /["\r\n,\t]/.test(s)?'"'+s.replace(/"/g,'""')+'"':s;};return [headers,...rows].map(r=>r.map(enc).join(sep)).join('\r\n')+'\r\n';}
function exportPoints(prepared,keys,units,scales,sep=','){
 const headers=['source','id','nuclide','Z','N','A','state',...['x','y','z'].flatMap(a=>[a+'_column',a+'_unit',a+'_scale',a+'_value',a+'_sigma',a+'_value_extrapolated',a+'_sigma_extrapolated',a+'_uncertainty_basis']), 'colour_value'];
 return delimited(headers,prepared.points.map(p=>[p.row.source,p.row.id,p.row.label,p.row.Z,p.row.N,p.row.A,p.row.state,...p.ds.flatMap((d,i)=>[keys[i],units[i],scales[i],d.v,d.s,d.estimated,d.sigmaEstimated,d.basis]),p.colour]),sep);
}
function validatedSettings(raw,keys){const o=raw&&typeof raw==='object'?raw:{};const axis=Array.isArray(o.keys)&&o.keys.length===3&&o.keys.every(k=>keys.includes(k))?o.keys.slice():null,scales=Array.isArray(o.scales)&&o.scales.length===3&&o.scales.every(k=>['linear','log','symlog'].includes(k))?o.scales.slice():['linear','linear','linear'],num=(x,d,lo,hi)=>finite(x)?Math.max(lo,Math.min(hi,x)):d;return {keys:axis,scales,camera:{az:num(o.camera?.az,38,-180,180),el:num(o.camera?.el,26,-85,85),zoom:num(o.camera?.zoom,1,.25,5),panX:num(o.camera?.panX,0,-2000,2000),panY:num(o.camera?.panY,0,-2000,2000)},mode:['scatter','lines','stems','surface','hist3d','heat-count','heat-mean','hist1d'].includes(o.mode)?o.mode:'scatter',plane:['3d','xy','xz','yz'].includes(o.plane)?o.plane:'3d',palette:Object.hasOwn(palettes,o.palette)?o.palette:'viridis'};}

return Object.freeze({finite,number,datum,field,readTable,importTable,transform,inverse,extent,normalize,prepare,project,segments,mesh,bins2D,bins1D,palettes,color,nearest,uncertainty,delimited,exportPoints,validatedSettings});
});
