/* Publication figure generation using the exact R11.8.2 Studio numerical and SVG renderer.
 * Run: node tools/build_studio_publication_figures.cjs [--check]
 * All figures are source-derived, not browser screenshots or reproduced publisher artwork. */
'use strict';
const SOURCE='e5d5b76b28ec816a120558134f8f158f66fc681d';
const OUT='docs/nuclear-3d-studio/figures/2026-12-12';
const DATA='static/data/examples/nudat3/';
const esc=s=>String(s??'').replace(/[<>&"']/g,x=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;',"'":'&apos;'}[x]));
const round=x=>Number(Number(x).toPrecision(8));
const fail=(ok,message)=>{if(!ok)throw Error(message);};
const datumText=d=>String(round(d.v))+(d.estimated?'#':'')+' ± '+(d.s==null?'?':String(round(d.s))+(d.sigmaEstimated?'#':''));
const text=(x,y,s,size=18,align='start',weight='normal',colour='#202c3c')=>'<text x="'+x+'" y="'+y+'" font-family="Arial, Helvetica, sans-serif" font-size="'+size+'" text-anchor="'+align+'" font-weight="'+weight+'" fill="'+colour+'">'+esc(s)+'</text>';
const svg=(w,h,title,desc,meta,body)=>'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="'+w+'" height="'+h+'" viewBox="0 0 '+w+' '+h+'"><title>'+esc(title)+'</title><desc>'+esc(desc)+'</desc><metadata>'+esc(JSON.stringify(meta))+'</metadata><rect width="'+w+'" height="'+h+'" fill="#fff"/>'+body+'</svg>\n';
function panel(R,scene,id,x,y,w,h){
 let body=R.svg(scene);
 fail(!/\b(?:NaN|Infinity|undefined)\b/.test(body),'Nonfinite vector geometry '+id);
 body=body.replace(/^<\?xml[^>]*\?>/,'').replace(/studio-data-frame/g,id+'-data-frame');
 body=body.replace(/^<svg[^>]*>/,'<svg x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" viewBox="0 0 '+scene.width+' '+scene.height+'">');
 return body;
}
function load(C,p,raw){
 const d=C.importTable(raw,p.label),key=n=>d.columns.find(c=>c.label===n)?.key;
 const keys=['N','Z','value'].map(key);fail(keys.every(Boolean),'Missing axes '+p.id);
 const prep=C.prepare(d.rows,{keys,limits:[p.N,p.Z,[]],parity:p.parity});
 const hits=prep.points.filter(q=>q.row.label===p.target);
 fail(hits.length===1,'Target not unique '+p.id);const point=hits[0],v=point.ds[2];
 fail(Math.abs(v.v-p.expected[0])<1e-9&&Math.abs(v.s-p.expected[1])<1e-9,'Value mismatch '+p.id);
 if(p.flags)fail(v.estimated===p.flags[0]&&v.sigmaEstimated===p.flags[1],'Flags mismatch '+p.id);
 if(p.scenario)fail(point.row.sourceKind==='User-defined hypothetical (not a measurement)'&&point.row.scenarioId===p.id,'Scenario provenance mismatch '+p.id);
 return {prep,point,v};
}
function generate(C,R,p,raw,blob){
 const {prep,point,v}=load(C,p,raw);
 const label=p.label,unit=p.unit==='1'?'':p.unit,units=['','',unit],caption=p.target+'  |  '+p.observable+' = '+datumText(v)+(unit?' '+unit:'');
 const provenance=p.scenario?'Hypothetical user input — not measured. Baseline: '+p.scenario.baseline[0]+'# ± '+p.scenario.baseline[1]+'# keV.':p.flags?.some(Boolean)?'Evaluated extrapolation (#); original uncertainty retained.':'Source-reported value and uncertainty; see source note.';
 const footer='N/Z selection: N '+p.N.join('–')+', Z '+p.Z.join('–')+'; '+(p.parity==='ee'?'even–even':'all parities')+'; '+prep.points.length+' plotted source rows. No interpolation.';
 const meta={source_commit:SOURCE,source_file:DATA+p.file,source_blob_sha1:blob,preset:p,target_value:v.v,target_sigma:v.s,value_extrapolated:v.estimated,sigma_extrapolated:v.sigmaEstimated,state:point.row.state||'',catalogue_state:point.row.catalogueState||null,source_line:point.row.sourceLine||null,source_kind:point.row.sourceKind||'',rows:prep.points.length};
 const opt={mode:p.mode,plane:'3d',histMetric:'value',labels:['N','Z',p.observable],units,scales:['linear','linear','linear'],integerAxes:[true,true,false],binMode:'unit',palette:p.palette,camera:{az:-30,el:22,zoom:1},equalNuclear:true,margin:.04,zAspect:.70,barWidth:.86,barEdges:true,columnOpacity:.96,autoMarker:true,size:5,opacity:.9,font:20,magicGuides:p.magic,magicPoints:false,nuclideLabels:false,labelValues:true,highlightNuclide:p.target,highlightLabel:true,labelBudget:10,selected:point.row.id,errorMode:'selected',title:'Regional '+(p.mode==='hist3d'?'3D nuclear landscape':'3D state-resolved scatter')};
 const main=R.build(prep,opt,1100,690);
 fail(main.rendered>0,'Empty figure '+p.id);
 if(p.mode==='hist3d'){
  const b=main.bins.find(x=>x.single_label===p.target);fail(b&&b.height===v.v&&b.height_sigma===v.s,'Height mismatch '+p.id);
 }
 let single=svg(1140,838,label,p.note,meta,text(24,30,label,25,'start','bold')+text(24,59,caption,20)+panel(R,main,'main',20,76,1100,690)+text(24,791,provenance,17)+text(24,817,footer,16));
 const cells=[{id:'a',title:'(a) 3D landscape',prep,opt:{...opt,title:'(a) 3D landscape',font:18}}];
 if(p.mode==='scatter'){
  for(const [id,plane,ttl] of [['b','xy','(b) N–Z coordinates'],['c','xz','(c) N–observable'],['d','yz','(d) Z–observable']])
   cells.push({id,title:ttl,prep,opt:{...opt,mode:'scatter',plane,title:ttl,font:18,errorMode:'selected'}});
 }else{
  for(const [id,pair,ttl] of [['b','nz','(b) N–Z map'],['c','na','(c) N–A map'],['d','za','(d) Z–A map']]){
   const q=C.nuclearPlane(prep,pair);
   cells.push({id,title:ttl,prep:q,opt:{...opt,mode:'heat-value',plane:'xy',title:ttl,font:18,labels:[...C.nuclearPairs[pair],p.observable],magicGuides:p.magic,magicPoints:false,referenceNZ:false}});
  }
 }
 const scenes=cells.map(q=>({id:q.id,scene:R.build(q.prep,q.opt,740,520)}));
 for(const q of scenes)fail(q.scene.rendered>0,'Empty panel '+p.id+' '+q.id);
 let compositeBody=text(24,30,label,26,'start','bold')+text(24,58,caption,20);
 scenes.forEach((q,i)=>{compositeBody+=panel(R,q.scene,p.id+'-'+q.id,10+(i%2)*750,72+Math.floor(i/2)*527,740,520);});
 compositeBody+=text(24,1150,provenance,18)+text(24,1177,footer,17);
 if(p.mode==='scatter')compositeBody+=text(24,1202,'Coincident N/Z coordinates may contain distinct states; observable projections retain the separate source rows.',16);
 const composite=svg(1510,1220,label,p.note,{...meta,panels:scenes.map(q=>({id:q.id,mode:q.scene.mode,rendered:q.scene.rendered,colour_domain:q.scene.colourDomain}))},compositeBody);
 const files={};files[p.id+'_3d.svg']=single;files[p.id+'_composite.svg']=composite;
 const entry={id:p.id,label,source:DATA+p.file,source_blob_sha1:blob,rows:prep.points.length,target:p.target,state:point.row.state||'',catalogue_state:point.row.catalogueState||'',value:v.v,sigma:v.s,value_extrapolated:v.estimated,sigma_extrapolated:v.sigmaEstimated,unit:p.unit,scenario:!!p.scenario,files:Object.keys(files),note:p.note};
 return {files,entry};
}
function comparison(C,p,raw,base,baseRaw,blob,baseBlob){
 const a=load(C,base,baseRaw),b=load(C,p,raw),old=a.v,v=b.v;fail(a.prep.points.length===b.prep.points.length,'Changed comparison cohort');
 const delta=v.v-old.v,ratio=old.s/v.s,reduction=100*(1-v.s/old.s),w=1120,h=440,left=276,right=1070,y0=145,y1=230;
 const lo=Math.min(old.v-old.s,v.v-v.s),hi=Math.max(old.v+old.s,v.v+v.s),span=hi-lo,mag=Math.pow(10,Math.floor(Math.log10(span/4))),step=[1,2,2.5,5,10].map(q=>q*mag).find(q=>q>=span/5)||10*mag;
 const min=Math.floor((lo-.06*span)/step)*step,max=Math.ceil((hi+.06*span)/step)*step,x=q=>left+(q-min)/(max-min)*(right-left);
 const t=(a,b,c,d,sw=1,col='#334155',dash='')=>'<line x1="'+a+'" y1="'+b+'" x2="'+c+'" y2="'+d+'" stroke="'+col+'" stroke-width="'+sw+'"'+(dash?' stroke-dasharray="'+dash+'"':'')+'/>';
 let s=text(24,38,p.target+' · '+p.observable+' — evaluated vs hypothetical',27,'start','bold')+text(24,70,'User-defined scenario (not measured); original evaluation unchanged.',20);
 for(let q=min;q<=max+step*1e-6;q+=step){const xx=x(q);s+=t(xx,105,xx,290,1,'#e1e6eb')+t(xx,290,xx,298,1.5)+text(xx,322,String(round(q)),18,'middle');}
 s+=t(left,290,right,290,1.5)+text((left+right)/2,351,p.observable+' (keV)',20,'middle');
 const marker=(d,y,col,hollow)=>t(x(d.v-d.s),y,x(d.v+d.s),y,3,col)+t(x(d.v-d.s),y-9,x(d.v-d.s),y+9,2,col)+t(x(d.v+d.s),y-9,x(d.v+d.s),y+9,2,col)+'<circle cx="'+x(d.v)+'" cy="'+y+'" r="7" stroke="'+col+'" stroke-width="2.5" fill="'+(hollow?'#fff':col)+'"/>';
 s+=text(24,y0-7,'Evaluated (#)',21,'start','bold','#a16207')+text(24,y0+22,datumText(old)+' keV',19)+marker(old,y0,'#a16207',true);
 s+=text(24,y1-7,'Hypothetical',21,'start','bold','#087e96')+text(24,y1+22,datumText(v)+' keV',19)+marker(v,y1,'#087e96',false);
 s+=text(24,391,'Central shift: '+(delta<0?'−':'')+Math.abs(delta)+' keV   |   uncertainty ratio: '+ratio.toFixed(3)+'×   |   reduction: '+reduction.toFixed(2)+'%',20,'start','bold')+text(24,419,'Error bars: source-reported or supplied marginal uncertainties; no covariance or significance inferred.',17);
 const name=p.id+'_comparison.svg',meta={source_commit:SOURCE,source_file:DATA+p.file,source_blob_sha1:blob,baseline_file:DATA+base.file,baseline_blob_sha1:baseBlob,target:p.target,state:b.point.row.state||'',baseline:[old.v,old.s],baseline_flags:[old.estimated,old.sigmaEstimated],scenario:[v.v,v.s],scenario_flags:[v.estimated,v.sigmaEstimated],delta_keV:delta,uncertainty_ratio:ratio,reduction_percent:reduction,kind:'hypothetical_not_measurement'};
 return {name,content:svg(w,h,p.label,'Central values and marginal error bars; not an experimental measurement.',meta,s)};
}
function main(){
 const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),C=require('../static/js/nuclear-3d-core.js'),R=require('../static/js/nuclear-3d-render.js');
 const root=path.join(__dirname,'..'),cfg=JSON.parse(fs.readFileSync(path.join(root,DATA,'scientific-presets.json'),'utf8')),check=process.argv.includes('--check'),out=path.join(root,OUT);
 const blob=bytes=>crypto.createHash('sha1').update('blob '+bytes.length+'\0').update(bytes).digest('hex');
 const read=p=>{const bytes=fs.readFileSync(path.join(root,DATA,p.file));return {raw:bytes.toString('utf8'),sha:blob(bytes)};};
 const expected=JSON.parse(fs.readFileSync(path.join(out,'figure-index.json'),'utf8'));
 const write=(name,content)=>{const f=path.join(out,name);if(check)fail(fs.readFileSync(f,'utf8')===content,'Byte mismatch '+name);else fs.writeFileSync(f,content);};
 for(const p of cfg.presets){const {raw,sha}=read(p);fail(expected.entries.find(e=>e.id===p.id)?.source_blob_sha1===sha,'Source blob mismatch '+p.id);const g=generate(C,R,p,raw,sha);for(const [n,s] of Object.entries(g.files))write(n,s);}
 for(const p of cfg.presets.filter(p=>p.scenario)){const base=cfg.presets.find(x=>x.id===p.scenario.base_id),a=read(base),b=read(p),q=comparison(C,p,b.raw,base,a.raw,b.sha,a.sha);write(q.name,q.content);}
 console.log('PASS',cfg.presets.length,'scientific presets and two comparative figures; '+(check?'byte-identical':'generated'));
}
if(typeof module!=='undefined')module.exports={generate,comparison,load,SOURCE,OUT,DATA};
if(typeof require==='function'&&require.main===module)main();
