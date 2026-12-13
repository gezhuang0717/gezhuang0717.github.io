'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const C=require('../static/js/nuclear-3d-core.js'),R=require('../static/js/nuclear-3d-render.js'),W=require('../static/js/nuclear-studio-workspace.js');
const raw='Z,N,A,nuclide,state,measurement_id,value,sigma,unit,w\n50,50,100,100Sn,g,a,-2.00#,0.1,keV,1\n50,51,101,101Sn,g,b,3,?,keV,2\n50,51,101,101Sn,m,c,4,0,keV,3\n';
const rr='Z,N,A,nuclide,state,measurement_id,value,sigma,unit\n50,50,100,100Sn,g,r1,-.003,.0002,MeV\n50,51,101,101Sn,g,r2,.002,.0003,MeV\n50,51,101,101Sn,m,r3,.006,?,MeV\n51,53,104,104Sb,g,r4,.007,.0001,MeV\n';
const d={...C.importTable(raw,'Foreground'),inputRaw:raw},ref=C.importTable(rr,'Reference'),key=(d,n)=>d.columns.find(x=>x.label===n).key;
const rows=C.referenceRecords(ref.rows,key(ref,'value'),C.referenceUnitFactor('MeV','keV'),'all');
const keys=['N','Z','value'].map(n=>key(d,n)),prep=C.prepare(d.rows,{keys}),layer={mode:'value',records:rows,colour:'#64748b',opacity:.5,extend:true,label:'Independent reference'},style={labels:['N','Z','ME'],units:['','','keV'],integerAxes:[true,true,false],binMode:'unit',equalNuclear:true,weightKey:key(d,'w')};
test('reference conversion is explicit and dimensionally compatible',()=>{
 assert.equal(C.referenceUnitFactor('MeV','keV'),1000);assert.equal(C.referenceUnitFactor('keV/nucleon','MeV/nucleon'),.001);assert.equal(C.referenceUnitFactor('fm','fm'),1);
 assert.throws(()=>C.referenceUnitFactor('MeV','keV/nucleon'),/compatible/);assert.throws(()=>C.referenceUnitFactor('u','MeV'),/compatible/);assert.throws(()=>C.referenceUnitFactor('',''),/known/);
 assert.equal(rows[0].datum.v,-3);assert.equal(rows[0].datum.s,.2);assert.equal(rows[2].datum.s,null);assert.equal(rows[0].originalDatum.rawV,'-.003');
 assert.equal(C.referenceRecords(ref.rows,key(ref,'value'),1,'ground').length,3);assert.equal(C.referenceRecords(ref.rows,key(ref,'value'),1,'excited').length,1);
});
test('independent reference preserves source, picks, bins, weight and foreground colour',()=>{
 const before=JSON.stringify(prep);
 for(const [mode,plane,metric,expected,caption] of [['scatter','3d','value',4,'reference values'],['scatter','xy','value',3,'coordinate coverage'],['scatter','xz','value',4,'reference values'],['hist3d','3d','value',4,'reference values'],['hist3d','3d','count',3,'coordinate coverage'],['heat-weighted','xy','value',3,'coordinate coverage'],['heat-mean','xz','value',4,'reference values']]){
  const o={...style,mode,plane,histMetric:metric},a=R.build(prep,o,850,620),b=R.build(prep,{...o,referenceLayer:layer},850,620);
  assert.deepEqual(b.bins,a.bins);assert.deepEqual(b.colourDomain,a.colourDomain);assert.equal(b.rendered,a.rendered);assert.equal(b.picks.length,a.picks.length);
  assert.equal(b.referenceRendered,expected,mode+' '+plane);assert.equal(b.referenceCaption,caption);
  assert.equal(b.shapes.filter(x=>x.kind==='referencePoint').length,expected);assert.ok(b.shapes.filter(x=>x.kind==='referencePoint').every(x=>x.fill==='#64748b'));
  assert.ok(!/\b(?:NaN|Infinity|undefined)\b/.test(R.svg(b)));
 }
 assert.equal(JSON.stringify(prep),before);
});
test('coverage never fabricates a physical ordinate; log and view exclusions are separate',()=>{
 const cov={...layer,mode:'coverage',records:C.referenceRecords(ref.rows)};
 assert.equal(C.referenceVectors(cov,style.labels,['linear','linear','linear'],'scatter','3d').length,3);
 assert.equal(C.referenceVectors(cov,style.labels,['linear','linear','linear'],'scatter','xz').length,0);
 assert.equal(C.referenceVectors(layer,style.labels,['linear','linear','log'],'scatter','3d').length,3);
 assert.equal(C.referenceVectors(layer,['X','Y','Z'],['linear','linear','linear'],'scatter','3d').length,0);
 const b=R.build(prep,{...style,mode:'hist1d',referenceLayer:layer});assert.equal(b.referenceRendered||0,0);
 const a=R.build(prep,{...style,mode:'scatter',plane:'3d',referenceLayer:{...layer,extend:false}},850,620);assert.ok((a.referenceRendered||0)<4);
});
test('strict state-aware comparisons preserve every original row, unmatched and unknown covariance',()=>{
 const before=JSON.stringify(d),cmp=C.referenceComparison(d.rows,rows,key(d,'value'));
 assert.deepEqual(cmp.map(x=>x.delta.v),[1,1,-2]);assert.ok(cmp.every(x=>x.delta.s===null));assert.equal(cmp[0].delta.estimated,true);
 const ambiguous=C.referenceComparison(d.rows,[...rows,rows[0]],key(d,'value'));assert.equal(ambiguous[0].status,'ambiguous_reference');assert.equal(ambiguous[0].delta,null);
 const unknown=C.referenceComparison([{...d.rows[0],state:'coordinate'}],rows,key(d,'value'));assert.equal(unknown[0].status,'unassigned_state_or_coordinate');
 const mismatch=C.referenceComparison([{...d.rows[0],catalogueState:'50-50-1'}],[{...rows[0],catalogueState:'50-50-0'}],key(d,'value'));assert.equal(mismatch[0].status,'state_index_mismatch');
 const out=W.appendReferenceComparison(d,rows,key(d,'value'),'Reference','keV'),t=C.readTable(out.text),orig=C.readTable(raw);
 assert.equal(out.counts.matched,3);assert.equal(t.rows.length,3);assert.deepEqual(t.rows.map(r=>r.slice(0,orig.header.length)),orig.rows);assert.ok(t.rows.every(r=>r[t.header.indexOf('reference_difference [keV]_sigma')]===''));
 const unmatched=W.appendReferenceComparison(d,rows.slice(0,1),key(d,'value'),'Reference','keV');assert.equal(unmatched.counts.matched,1);assert.equal(unmatched.counts.unmatched,2);assert.equal(C.readTable(unmatched.text).rows.length,3);
 assert.equal(JSON.stringify(d),before);
});
test('chain reference extends display but not source or selected series',()=>{
 const p=C.prepareChain(d.rows,{type:'isotope',fixed:50,quantity:key(d,'value')});
 const pr=C.prepareChain(rows.map(r=>({...r,values:{q:r.datum}})),{type:'isotope',fixed:50,quantity:'q'});
 const a=R.buildChain(p,{quantityLabel:'ME',unit:'keV'},850,460),b=R.buildChain(p,{quantityLabel:'ME',unit:'keV',referenceChain:{points:pr.points,extend:true,label:'Reference',colour:'#64748b',opacity:.5}},850,460);
 assert.equal(b.referenceRendered,3);assert.equal(b.rendered,a.rendered);assert.deepEqual(b.series,a.series);assert.equal(b.picks.length,a.picks.length);assert.equal(b.errorBars,a.errorBars);assert.ok(b.domains[1][0]<=-3&&b.domains[1][1]>=6);
});
test('append compatible local tables retains tokens and rejects incompatible units and schema',()=>{
 const a='Z,N,A,nuclide,state,value,sigma,unit\n50,50,100,100Sn,g,-2.00#,0,keV\n';
 const b='state,nuclide,Z,N,A,value,sigma,unit\ng,102Sn,50,52,102,3,?,keV\n';
 const q=W.appendLocalTables(a,b,'First','Second'),t=C.readTable(q.text);
 assert.equal(q.total,2);assert.deepEqual(t.rows[0].slice(0,8),C.readTable(a).rows[0]);assert.equal(t.rows[0].at(-1),'First');assert.equal(t.rows[1].at(-1),'Second');
 assert.throws(()=>W.appendLocalTables(a,b.replace('keV','MeV')),/unit/);assert.throws(()=>W.appendLocalTables(a,'X,Y\n1,2'),/scientific columns/);
 const m='Z,N,value,unit,quantity\n50,50,1,keV,me\n';assert.throws(()=>W.appendLocalTables(m,m.replace(',me',',s2n')),/physical quantity/);
 const z=W.appendLocalTables(q.text,b,'Combined','Third');assert.equal(z.total,3);assert.equal(C.readTable(z.text).rows[0].at(-1),'First');
});
