const test=require('node:test'),assert=require('node:assert/strict');
const C=require('../static/js/nuclear-3d-core.js'),R=require('../static/js/nuclear-3d-render.js');
test('migration preserves dataset and coordinates from previous independent chain workspace',()=>{
 const o={mode:'chain1d',source:'local',chainFamily:'nz',chainObservable:'c3',chainCoordinate:'auto',colour:'c4'};
 const p=C.migrateStudioChainSettings(o);
 assert.equal(p.workspaceMode,'chain1d');assert.equal(p.mode,'scatter');assert.equal(p.chainType,'nz');assert.equal(p.chainCoordinate,'A');assert.equal(p.chainQuantity,'c3');assert.equal(p.chainColour,'c4');assert.equal(p.source,'local');assert.equal(o.mode,'chain1d');
 assert.deepEqual(C.migrateStudioChainSettings({workspaceMode:'studio3d',mode:'hist3d'}),{workspaceMode:'studio3d',mode:'hist3d'});
});
test('independent chain colour classes, missing values and exact uncertainty survive series hiding and exports',()=>{
 const d=C.importTable('Z,N,A,nuclide,state,source,measurement_id,value,sigma,colour,colour_sigma\n50,50,100,100Sn,g,AME,a,1,.1,10,1\n50,51,101,101Sn,g,AME,b,2,0,,\n50,52,102,102Sn,g,EXPT,c,3,?,40#,2#');
 const p=C.prepareChain(d.rows,{type:'isotope',fixed:50,quantity:'c7',colourKey:'c9'}),o={colourOptions:{method:'manual',edges:[25],lo:0,hi:50},colourLabel:'Other',colourUnit:'fm'};
 assert.equal(p.points.length,3);assert.equal(p.points[1].colour,null);assert.equal(p.points[2].colourDatum.estimated,true);
 for(const w of [320,960,1440]){const a=R.buildChain(p,o,w,520),b=R.buildChain(p,{...o,hiddenSeries:[p.series[0].id],colourBar:false},w,520);
  assert.equal(a.colourMissing,1);assert.deepEqual(a.colourDomain,[0,50]);assert.deepEqual(a.domains,b.domains);assert.deepEqual(a.colourBar,b.colourBar);assert.equal(R.colourBarTable(a.colourBar).rows.length,2);
  assert.ok(a.shapes.some(x=>x.kind==='chainPoint'&&x.rowId==='b'&&x.fill==='#9ca3af'));assert.ok(a.shapes.some(x=>x.kind==='chainColourFlag'&&x.rowId==='c'));assert.doesNotMatch(R.svg(a),/\b(?:NaN|Infinity|undefined)\b/);
 }
 const t=C.chainExportRows(p,'Value','keV',[p.series[0].id],{label:'Other',unit:'fm'}),rows=t.rows.map(row=>Object.fromEntries(t.headers.map((k,i)=>[k,row[i]])));
 assert.equal(rows.length,3);assert.equal(rows.find(r=>r.id==='b').colour_value,null);assert.equal(rows.find(r=>r.id==='b').sigma,0);assert.equal(rows.find(r=>r.id==='c').colour_sigma_extrapolated,true);assert.equal(rows.find(r=>r.id==='c').colour_unit,'fm');
 assert.equal(C.readTable(C.delimited(t.headers,t.rows,'\t')).rows.length,3);
 assert.deepEqual(Array.from(C.xlsx([t.headers,...t.rows]).slice(0,4)),[80,75,3,4]);
});
test('magic-number guides retain their physical floor and expose style without altering bin statistics',()=>{
 const d=C.importTable('Z,N,A,value\n28,49,77,1\n28,50,78,10\n29,51,80,100'),p=C.prepare(d.rows,{keys:['c1','c0','c3']});
 const o={mode:'hist3d',histMetric:'mean',histHeightScale:'log',labels:['N','Z','Value'],integerAxes:[true,true,false],binMode:'unit',magicGuides:true,magicGuideStyle:'solid',magicGuideWidth:1.6,magicGuideOpacity:.5};
 const a=R.build(p,o,960,760),b=R.build(p,{...o,magicGuideStyle:'double'},960,760),g=a.shapes.filter(s=>s.kind==='magicGuideLine');
 assert.ok(g.length>=1);assert.ok(g.every(s=>s.sw===1.6&&s.opacity===.5&&Number.isFinite(s.floorBaseline)));assert.deepEqual(a.bins,b.bins);assert.equal(b.shapes.filter(s=>s.kind==='magicGuideLine').length,2*g.length);assert.doesNotMatch(R.svg(a),/\b(?:NaN|Infinity|undefined)\b/);
});
