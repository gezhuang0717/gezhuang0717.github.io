/* Five independent replay sequences, on real checked-in examples and explicit synthetic fixtures. */
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const C=require('../static/js/nuclear-3d-core.js'),R=require('../static/js/nuclear-3d-render.js');
const folder=path.join(__dirname,'../static/data/examples/nudat3'),read=name=>fs.readFileSync(path.join(folder,name),'utf8');
const modes=['scatter','lines','stems','surface','wireframe','hist3d','heat-count','heat-value','heat-mean','heat-weighted','heat-median','heat-min','heat-max','heat-std','heat-sum','hist1d'];
const cases=[
 ['Literature_E2plus_NuDat3_78Ni_2019.csv',667,['N','Z','value'],320,560,-30,22],
 ['Synthetic_MRTOF_arbitrary_axes.csv',12,['laps','Initial energy [eV]','Flight time [µs]'],390,460,60,35],
 ['AME2026_derived_d5n.csv',186,['N','Z','value'],850,620,90,10],
 ['Li6_11_AMe2026_halo_charge_radii.csv',6,['N','Z','value'],1440,760,-90,40],
 ['Literature_94Ag_dVpn_ft_2026.csv',336,['N','Z','value'],960,620,25,-20]
];
const fixture='N,Z,A,nuclide,state,value,sigma,w,d5n,d5p\n50,28,78,78Ni,g,2600,33,1,1,2\n48,28,76,76Ni,g,-91652.8,20,2,0,3\n49,28,77,77Ni,g,0,0,3,-2#,\n51,29,80,80Cu,g,199320,?,4,,5\n52,30,82,82Zn,m,-10000,5,-1,2,6\n50,28,78,78mNi,m,2700,40,0,3,7\n53,30,83,83Zn,g,,2,1,,';
const key=(d,label)=>d.columns.find(c=>c.label===label)?.key;
const total=bins=>bins.reduce((s,b)=>s+b.count,0);
const finiteScene=s=>assert.ok(!/\b(?:NaN|Infinity|undefined)\b/.test(R.svg(s)),'nonfinite vector geometry');
function matrix(d,names,w,h,az,el){
 const k=names.map(n=>key(d,n));assert.ok(k.every(Boolean),'required physical axes');
 const p=C.prepare(d.rows,{keys:k}),before=JSON.stringify(d.rows);
 assert.equal(p.points.length,d.rows.filter(r=>k.every(x=>C.finite(C.field(r,x)?.v))).length);
 assert.ok(p.points.length>0);
 const nuclear=names[0]==='N'&&names[1]==='Z';
 const views=nuclear?['nz','na','za'].map(pair=>[C.nuclearPlane(p,pair),[...C.nuclearPairs[pair],names[2]]]):
 [[p,names],[C.reorderPrepared(p,[1,2,0]),[names[1],names[2],names[0]]],[C.reorderPrepared(p,[2,0,1]),[names[2],names[0],names[1]]]];
 for(const [q,labels] of views)for(const mode of modes){
  const options={mode,plane:mode.startsWith('heat-')?'xy':mode==='hist1d'?'xy':'3d',histMetric:'value',labels,integerAxes:labels.map(n=>['N','Z','A'].includes(n)),binMode:nuclear?'unit':'uniform',equalNuclear:nuclear,legend:true,camera:{az,el,zoom:1},weightKey:key(d,'w')||'',magicGuides:nuclear,magicGuideLabels:true,highlightNuclide:'78Ni',labelValues:true,autoLabelDensity:true,nuclideLabels:false};
  const s=R.build(q,options,w,h);finiteScene(s);
  if(s.bins.length)assert.equal(total(s.bins),q.points.length,mode+' count');
  else assert.equal(s.rendered,q.points.length,mode+' rendered cohort');
  assert.ok(s.shapes.filter(a=>a.type==='text'&&a.integer).every(a=>Number.isInteger(a.raw)));
  if(!nuclear&&['surface','wireframe'].includes(mode))assert.ok(!s.shapes.some(a=>a.kind==='surfaceFace'));
  if(mode==='scatter'){const a=R.build(q,{...options,plane:'xy',errorMode:'all'},w,h);finiteScene(a);assert.equal(a.rendered,q.points.length);}
 }
 assert.equal(JSON.stringify(d.rows),before,'source is immutable');
}
for(const [i,[file,n,names,w,h,az,el]] of cases.entries())test('Five-pass plot/source sequence '+(i+1)+' '+file,()=>{
 const f=C.importTable(fixture),original=JSON.stringify(f.rows),d=C.importTable(read(file),file);
 assert.equal(d.rows.length,n);matrix(d,names,w,h,az,el);
 // Source A -> filter -> alternate source B -> restore A. Raw input is immutable.
 const fk=key(f,'d5n'),v=key(f,'value'),p=C.scientificCohort(f.rows,{pairingKeys:[fk]});
 assert.equal(p.rows.length,5);const both=C.scientificCohort(f.rows,{pairingKeys:[fk,key(f,'d5p')]});assert.equal(both.rows.length,4);
 const clean=C.scientificCohort(f.rows,{quality:'known_sigma',qualityKey:v,gates:[C.numericGate(v,'','100','sigma')]});
 assert.equal(clean.rows.length,5);
 const restored=C.prepare(f.rows,{keys:[key(f,'N'),key(f,'Z'),v]});
 assert.equal(restored.points.length,6);assert.equal(JSON.stringify(f.rows),original);
 const s=R.build(restored,{mode:'hist3d',histMetric:'value',labels:['N','Z','Mass excess'],integerAxes:[true,true,false],binMode:'unit',camera:{az:-30,el:22,zoom:1},wallPlanes:['xy','xz','yz'],wallForeground:{xy:true},highlightNuclide:'76Ni',labelValues:true,magicGuides:true},850,620);
 assert.equal(total(s.bins),6);assert.ok(s.bins.some(b=>b.count===2&&b.height===null));assert.ok(s.bins.some(b=>b.height===0));
 const z=s.shapes.filter(a=>a.kind==='axisTick'&&a.axis==='height').map(a=>a.raw);assert.ok(z.some(x=>x<0)&&z.some(x=>x>0)&&z.includes(0),'signed vertical scale');
 assert.ok(s.shapes.findLastIndex(a=>a.kind==='highlight')>s.shapes.findLastIndex(a=>a.kind==='wallPoint'),'highlight above foreground walls');
 const xy=C.prepareXY(f.rows,{xKey:key(f,'N'),quantity:v});const line=R.buildChain(xy,{labelValues:true},w,h);finiteScene(line);assert.equal(line.rendered,6);
 for(const [type,fixed] of [['isotope',28],['isotone',50],['isobar',78],['nz',null]]){
  const a=C.prepareChain(f.rows,{type,fixed,quantity:v});const b=R.buildChain(a,{},w,h);finiteScene(b);assert.equal(b.rendered,a.points.length);
 }
 const layout=R.compositeLayout(320,560,['xy','xz','yz']);assert.ok(layout.boxes.main.h<560);
 assert.equal(R.compositeLayout(320,560,['xy'],{positions:{main:{heightFactor:1}}}).boxes.main.h,560);
});
test('Explicit homogeneous quantity, signed tick edge cases and physical zero coordinate',()=>{
 for(const id of ['d3n','d3p','d5n','d5p']){
  const d=C.importTable('Z,N,value,quantity\n28,50,0,'+id+'\n28,51,-1,'+id);
  assert.equal(d.pairingQuantity,id);assert.equal(C.physicalColumn(d.columns,id,d.pairingQuantity),key(d,'value'));
  assert.ok(!C.importTable('Z,N,value,quantity\n28,50,0,'+id+'\n28,51,-1,other').pairingQuantity);
 }
 for(const domain of [[-91652.8,199320],[-.001,9000],[-9000,.001],[-3,5]])for(const count of [3,6,9]){
  const t=C.axisTicks(domain,'linear',false,count).map(x=>x.raw);assert.ok(t.some(x=>x<0)&&t.some(x=>x>0)&&t.includes(0));assert.ok(t.every(x=>x>=domain[0]&&x<=domain[1]));
 }
 const d=C.importTable('N,Z,value\n0,1,1\n0,2,2'),p=C.prepare(d.rows,{keys:['c0','c1','c2']});
 for(const plane of ['3d','xy','xz']){const s=R.build(p,{mode:'scatter',plane,labels:['N','Z','value'],integerAxes:[true,true,false]},850,620);assert.ok(s.shapes.filter(x=>x.kind==='axisTick'&&x.axis===0).every(x=>x.raw>=0));}
 const big=Array.from({length:160000},(_,i)=>[i%400,Math.floor(i/400),i%31-15]),P=R.fittedProjection([[0,399],[0,399],[-15,15]],{az:-30,el:22,zoom:1},{x:0,y:0,w:800,h:600},'3d',undefined,false,big);assert.ok(Number.isFinite(P(big.at(-1)).x));
});
test('Complete catalogue source census: all declared example files and exact row counts',()=>{
 const t=C.readTable(read('catalogue.csv')),seen=new Set();assert.equal(t.rows.length,100);
 for(const row of t.rows){const [name,,,,,,count]=row;assert.ok(!seen.has(name),name);seen.add(name);const source=C.readTable(read(name));assert.equal(source.rows.length,Number(count),name);}
});

test('Cartesian imports preserve X/Y/Z axes, weighted bins and decimal Z coordinates',()=>{
 const raw='X,Y,Z,w,comment\n0,0,-2,1,synthetic\n0,0,2,3,synthetic\n1,1,4,-1,negative\n2,2,6,,missing';
 const d=C.importTable(raw),nuclear=d.rows.some(C.validNuclearIdentity),keys=C.defaultPlotAxes(d.columns,nuclear);
 assert.equal(nuclear,false);assert.deepEqual(keys,['c0','c1','c2']);
 assert.equal(C.plotIntegerColumn('c2','Z',nuclear),false);
 const p=C.prepare(d.rows,{keys}),o={mode:'heat-weighted',plane:'xy',labels:['X','Y','Z'],binMode:'uniform'};
 for(let pass=0;pass<5;pass++)for(const [weightKey,expected] of [['c3',1],['',0]]){
  const scene=R.build(p,{...o,weightKey},850,620);assert.equal(total(scene.bins),4);
  const target=scene.bins.find(b=>b.count===2);assert.ok(target);assert.equal(target.weightedMean,expected);
  assert.equal(target.weightCount,2);finiteScene(scene);
 }
 const frac=C.importTable('X [eV],Y [us],Z [fm]\n1,2,-0.5\n2,3,0.125');
 assert.deepEqual(C.defaultPlotAxes(frac.columns,frac.rows.some(C.validNuclearIdentity)),['c0','c1','c2']);
 const q=C.prepare(frac.rows,{keys:['c0','c1','c2']});
 const s=R.build(q,{mode:'scatter',plane:'xz',labels:['X','Y','Z']},850,620);
 assert.ok(s.shapes.filter(a=>a.kind==='axisTick'&&a.axis===2).some(a=>!Number.isInteger(a.raw)));
 assert.ok(s.shapes.filter(a=>a.kind==='axisTick'&&a.axis===2).some(a=>a.raw<0));
 const n=C.importTable('Z,N,A,value,sigma\n50,50,100,1,0.1\n50,51,101,2,0.2');
 assert.deepEqual(C.defaultPlotAxes(n.columns,n.rows.some(C.validNuclearIdentity)),['c1','c0','c3']);
 assert.equal(C.plotIntegerColumn('c0','Z',true),true);
 assert.deepEqual(C.defaultPlotAxes([{key:'N',label:'N'},{key:'Z',label:'Z'},{key:'A',label:'A'},{key:'me',label:'Mass excess'}],true),['N','Z','me']);
 assert.deepEqual(C.defaultPlotAxes(C.importTable('Time [us],Time [us]_sigma,Signal [mV],Signal [mV]_sigma\n1,0.1,2,0.2').columns,false),['c0','c2','c2']);
});
