const test=require('node:test'),assert=require('node:assert/strict');
const C=require('../static/js/nuclear-3d-core.js'),R=require('../static/js/nuclear-3d-render.js');
const d=C.importTable('Z,N,A,state,nuclide,value,sigma\n50,50,100,g,100Sn,2,.1\n50,52,102,g,102Sn,5,.3\n52,54,106,g,106Te,7,.1');
const p=C.prepare(d.rows,{keys:['c1','c0','c2']});
const o={labels:['N','Z','A'],integerAxes:[true,true,true],binMode:'unit',boxSizes:[.65,.85,.95],histMetric:'value'};
for(const [plane,x,y] of [['xy',.65,.85],['xz',.65,.95],['yz',.85,.95]])for(const mode of ['hist3d','heat-value']){
 test(mode+' '+plane+' sparse nuclear coordinates stay centred and width edits preserve values',()=>{
  const opt={...o,mode,histBase:plane,plane:mode==='hist3d'?'3d':plane};
  const a=R.build(p,opt),b=R.build(p,{...opt,boxSizes:[1,1,1]});
  assert.equal(a.bins.length,3);
  assert.deepEqual(a.bins.map(q=>q.value),b.bins.map(q=>q.value));
  for(const q of a.bins){
   assert.equal(q.x_bin_width,1);assert.equal(q.y_bin_width,1);
   assert.equal(q.x_box_width,x);assert.equal(q.y_box_width,y);
   assert.equal(q.count,1);assert.ok(Number.isInteger((q.x0+q.x1)/2));
  }
 });
}
test('decimal boundaries, negative values, zero and sparse bins retain all measurements',()=>{
 const pts=[-.3,-.2,0,.1,.3].map(x=>({raw:[x,x,1],v:[x,x,1],row:{label:'a'},ds:[]}));
 const cfg={widths:[.1,.1],scales:['linear','linear']};
 const b=C.bins1D(pts,[-.3,.3],24,0,cfg);
 assert.deepEqual(b.map(a=>a.count),[1,1,0,1,1,0,1]);
 assert.equal(C.bins2D(pts,[[-.3,.3],[-.3,.3]],24,24,[0,1],'',cfg).length,5);
 assert.throws(()=>C.bins1D(pts,[-.3,.3],24,0,{widths:[.0001]}),/512/);
});
test('state-specific alias and display titles do not change source data',()=>{
 const before=JSON.stringify(d.rows);
 const a=R.build(p,{...o,mode:'hist3d',plane:'3d',axisCaptions:['Neutrons','Protons','Mass number'],captionMap:new Map([['102sn[g]','Label-A']])});
 assert.ok(a.shapes.some(s=>s.text==='Label-A'));assert.ok(a.shapes.some(s=>s.text==='Neutrons'));
 assert.equal(JSON.stringify(d.rows),before);
});
