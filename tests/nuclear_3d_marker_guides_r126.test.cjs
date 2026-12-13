const test=require('node:test'),assert=require('node:assert/strict');
const C=require('../static/js/nuclear-3d-core.js'),R=require('../static/js/nuclear-3d-render.js');
const d=C.importTable('Z,N,A,nuclide,state,value,sigma\n28,48,76,76Ni,g,1000,20\n29,50,79,79Cu,g,0,0\n28,50,78,78Ni,g,2600,33\n29,49,78,78Cu,g,-600,10\n30,52,82,82Zn,m,1100,?');
const magic=new Set([2,8,20,28,50,82,126]);for(const x of d.rows)x.overlays=magic.has(x.N)||magic.has(x.Z)?['magic','isomer']:['isomer'];
const p=C.prepare(d.rows,{keys:['c1','c0','c5']}),opts={mode:'scatter',plane:'xy',labels:['N','Z','E'],units:['','','keV'],integerAxes:[true,true,false],binMode:'unit',magicPoints:true,magicGuides:true,overlayKeys:['magic','isomer'],markerOutlineMode:'compact',heatOverlay:true,size:2.4,autoMarker:true,legend:false};
for(const [w,h] of [[320,560],[850,620],[1440,760]])test('marker and guide consistency at '+w,()=>{
 const raw=JSON.stringify(p);
 for(const mode of ['scatter','heat-value','hist3d']){
  const o={...opts,mode,plane:mode==='hist3d'?'3d':'xy',histMetric:'value',wallPlanes:mode==='hist3d'?['xy','xz','yz']:[],histMarkers:true};
  const a=R.build(p,o,w,h),b=R.build(p,{...o,magicN:false,magicZ:false},w,h);
  assert.equal(a.rendered,b.rendered);assert.deepEqual(a.bins,b.bins);assert.equal(b.magicMarks,0);assert.equal(b.legendFacts.overlays.magic,undefined);assert.equal(b.magicGuideCount,0);
  assert.doesNotMatch(R.svg(a),/\b(?:NaN|Infinity|undefined)\b/);
  for(const s of a.shapes.filter(x=>['magicMark','overlayMark','wallOverlayMark'].includes(x.kind)))assert.ok(s.markerRadius-s.baseMarkerRadius<=.36+1e-9);
 }
 for(const pair of ['nz','na','za']){const q=C.nuclearPlane(p,pair),o={...opts,labels:[...C.nuclearPairs[pair],'E'],magicN:true,magicZ:false},a=R.build(q,{...o,magicGuideStyle:'solid'},w,h),b=R.build(q,{...o,magicGuideStyle:'double',magicGuideWidth:.6},w,h);
  const ag=a.shapes.filter(x=>x.kind==='magicGuideLine'),bg=b.shapes.filter(x=>x.kind==='magicGuideLine');
  assert.ok(ag.length>0&&ag.every(x=>x.nuclearAxis==='N'));assert.equal(bg.length,2*ag.length);assert.ok(bg.every(x=>x.guideStyle==='double'&&x.sw===.6));assert.equal(a.rendered,b.rendered);
 }
 assert.equal(JSON.stringify(p),raw);
});
test('new guide controls in public popup, without local input',()=>{const q=C.sanitizePopupSettings({source:'ame',magicGuideStyle:'double',magicGuideWidth:.6,magicGuideOpacity:.5,markerOutlineMode:'compact',local_table:'private'}).settings;assert.equal(q.magicGuideStyle,'double');assert.equal(q.magicGuideWidth,'0.6');assert.equal(q.local_table,undefined);});
