const test=require('node:test'),assert=require('node:assert/strict');
const C=require('../static/js/nuclear-3d-core.js'),R=require('../static/js/nuclear-3d-render.js');
const raw='label,Flight time [us],Flight time [us]_sigma,Resolving power,Resolving power_sigma,Energy [eV],Unused,source,measurement_id\nA,1.250#,0.1,100,2,10,7,sim,a\nB,2.50,0,200,?,,,sim,b\nC,2.50,.2,300,3,20,9,sim,c\nD,-1,2,400,4,30,8,sim,d\nE,,.3,500,5,40,,sim,e\nF,4,?,,6,50,,sim,f\nG,5,.5,600#,6,60,,other,g\nH,.5,1,700,1,70,,sim,h';
const d=C.importTable(raw),o={type:'xy',xKey:'c1',quantity:'c3',colourKey:'c5'},get=(q={})=>C.prepareChain(d.rows,{...o,...q});
test('arbitrary X and Y require no nuclear coordinates or third observable',()=>{
 const p=get();assert.equal(p.points.length,6);assert.equal(p.excluded.coordinate,0);assert.equal(p.excluded.chain,0);assert.equal(p.excluded.missing,2);assert.equal(p.fixed,null);assert.equal(p.xInteger,false);assert.equal(p.points.find(x=>x.row.id==='b').colour,null);
 assert.equal(p.points.find(x=>x.row.id==='b').x,2.5);assert.equal(p.points.find(x=>x.row.id==='b').datum.v,200);
 assert.equal(get({colourKey:''}).points.length,6);assert.equal(get({measured:true}).points.length,4);
 const swapped=get({xKey:'c3',quantity:'c1'});assert.equal(swapped.points.length,6);assert.equal(swapped.points[0].x,100);assert.equal(swapped.points[0].datum.v,1.25);
 assert.equal(get({xMin:2,xMax:3,yMin:100,yMax:250}).points.length,1);assert.equal(get({xScale:'log'}).excluded.log,1);
 assert.throws(()=>get({xKey:''}));assert.throws(()=>get({xScale:'bad'}));assert.throws(()=>get({type:'toString'}));
});
test('X–Y lines are opt-in and never connect through duplicate x in a series',()=>{
 const p=get(),q=get({connectXY:true});assert.equal(p.ambiguous,1);assert.equal(p.series.flatMap(s=>s.segments).length,0);
 assert.deepEqual(q.series.flatMap(s=>s.segments.map(([a,b])=>[a.row.id,b.row.id])),[['d','h'],['h','a']]);
 assert.equal(C.prepareChain(d.rows,{type:'isotope',fixed:50,quantity:'c3'}).points.length,0);
});
test('exact X and Y raw values, units, zero and missing uncertainties survive export',()=>{
 const p=get(),t=C.chainExportRows(p,'Resolving power','',[],{label:'Energy',unit:'eV',xLabel:'Flight time',xUnit:'us'}),rows=C.readTable(C.chainDelimited(t)).rows.map(r=>Object.fromEntries(t.headers.map((h,i)=>[h,r[i]])));
 const a=rows.find(x=>x.id==='a'),b=rows.find(x=>x.id==='b'),g=rows.find(x=>x.id==='g');
 assert.equal(a.x_column,'Flight time');assert.equal(a.x_unit,'us');assert.equal(a.x_value_raw,'1.250#');assert.equal(a.x_sigma,'0.1');assert.equal(a.x_value_extrapolated,'true');
 assert.equal(b.x_value_raw,'2.50');assert.equal(b.x_sigma,'0');assert.equal(b.sigma,'');assert.equal(b.colour_value,'');assert.equal(g.value_raw,'600#');
 assert.ok(!t.headers.includes('z_value'));assert.equal(t.rows.length,6);assert.equal(t.rows.every(r=>r.length===t.headers.length),true);
 assert.equal(C.xlsx([t.headers,...t.rows])[0],80);
});
for(const w of [320,390,960,1440])test('true X–Y plot: fractional x, two error axes, stable colour and domains '+w,()=>{
 const p=get(),before=JSON.stringify(p),o={xLabel:'Flight time',xUnit:'us',quantityLabel:'Resolving power',colourLabel:'Energy (eV)',colourConfig:{method:'manual',edges:[25,55]}},a=R.buildChain(p,o,w,560),b=R.buildChain(p,{...o,xErrors:false,errors:false,legend:false,colourBar:false},w,560),q=R.buildChain(get({xScale:'log'}),o,w,560);
 assert.equal(a.rendered,6);assert.equal(a.xErrorBars,5);assert.equal(a.yErrorBars,5);assert.equal(a.errorBars,10);assert.equal(b.errorBars,0);assert.deepEqual(a.domains,b.domains);assert.deepEqual(a.colourBar,b.colourBar);assert.equal(a.segments,0);
 assert.equal(a.shapes.filter(x=>x.kind==='chainPoint'&&x.extrapolated).length,2);assert.equal(a.shapes.filter(x=>x.kind==='chainError'&&x.axis==='x').length,5);
 assert.equal(q.rendered,5);assert.equal(q.xErrorBars,3);assert.equal(q.skippedErrors,1);
 assert.match(R.svg(a),/Flight time \(us\)/);assert.match(R.svg(a),/Resolving power/);assert.doesNotMatch(R.svg(q),/\b(?:NaN|Infinity|undefined)\b/);assert.equal(JSON.stringify(p),before);
});
test('format-only files cannot carry X or Y selection, scales or data-specific bounds',()=>{
 for(const bad of [{chainX:'c1'},{chainXScale:'log'},{chainQuantity:'c3'},{chainXYConnect:true}])assert.throws(()=>C.validateFigureFormat('chain1d',bad));
 const pub=C.sanitizePopupSettings({source:'ame',workspaceMode:'chain1d',chainType:'xy',chainX:'me',chainQuantity:'s2n',chainXScale:'log'});assert.equal(pub.settings.chainX,'me');
 const priv=C.sanitizePopupSettings({source:'local',chainX:'private',chainQuantity:'secret'});assert.equal(priv.settings.chainX,undefined);
});