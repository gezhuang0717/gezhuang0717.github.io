const test=require('node:test'),assert=require('node:assert/strict');
const C=require('../static/js/nuclear-3d-core.js'),R=require('../static/js/nuclear-3d-render.js');
const d=C.importTable('Z,N,A,nuclide,state,value,sigma\n28,50,78,78Ni,g,2600,33\n28,48,76,76Ni,g,1000,20\n29,51,80,80Cu,g,0,0\n30,52,82,82Zn,m,-600,10\n32,55,87,87Ge,g,1100,?');
d.rows[0].overlays=['magic'];d.rows[1].overlays=['magic'];
const p=C.prepare(d.rows,{keys:['c1','c0','c5']});
for(const pair of ['nz','na','za'])for(const width of [320,850,1440])for(const mode of ['scatter','heat-value'])test('R11.3 '+pair+' '+width+' '+mode,()=>{
 const q=C.nuclearPlane(p,pair),opt={mode,plane:'xy',labels:[...C.nuclearPairs[pair],'Energy'],units:['','','keV'],integerAxes:[true,true,false],binMode:'unit',equalNuclear:true,highlightNuclide:'78Ni',magicGuides:true,magicPoints:true,nuclideLabels:true,labelValues:true,labelBudget:3,overlayKeys:['magic'],heatOverlay:true};
 const before=JSON.stringify(q),on=R.build(q,opt,width,620),off=R.build(q,{...opt,magicPoints:false,markersOn:false,nuclideLabels:false,highlightLabel:false,magicGuideLabels:false,tickLabels:false},width,620);
 assert.equal(JSON.stringify(q),before);assert.equal(on.rendered,off.rendered);assert.deepEqual(on.bins,off.bins);assert.deepEqual(on.colourDomain,off.colourDomain);assert.equal(on.highlightMarks,1);assert.equal(off.highlightMarks,1);
 assert.equal(on.overlayMarks,2);assert.equal(off.overlayMarks,0);assert.equal(on.magicMarks,2);assert.equal(off.magicMarks,0);assert.ok(on.magicGuideCount>0);assert.equal(on.magicGuideCount,off.magicGuideCount);
 assert.ok(on.pointLabels>0);assert.ok(on.pointLabels<=11);assert.equal(off.pointLabels,0);assert.ok(on.shapes.some(x=>x.kind==='axisTick'));assert.ok(!off.shapes.some(x=>x.kind==='axisTick'));assert.ok(!off.shapes.some(x=>x.kind==='magicGuide'));
 if(pair==='na')assert.ok(on.shapes.some(x=>x.kind==='magicGuideLine'&&x.nuclearAxis==='Z'&&x.a[0]!==x.b[0]&&x.a[1]!==x.b[1]));
 if(pair==='za')assert.ok(on.shapes.some(x=>x.kind==='magicGuideLine'&&x.nuclearAxis==='N'&&x.a[0]!==x.b[0]&&x.a[1]!==x.b[1]));
 const labels=on.shapes.filter(x=>['highlight','nuclideLabel','selectedPointLabel'].includes(x.kind));
 for(const a of labels)for(const b of labels)if(a!==b)assert.ok(a.bounds.x1<=b.bounds.x0||a.bounds.x0>=b.bounds.x1||a.bounds.y1<=b.bounds.y0||a.bounds.y0>=b.bounds.y1);
 assert.doesNotMatch(R.svg(on),/\b(?:NaN|Infinity|undefined)\b/);
});
test('heatmap master marker switch and selected identity; no automatic generic-axis magic guides',()=>{
 const q=C.nuclearPlane(p,'nz'),opt={mode:'heat-value',plane:'xy',labels:['N','Z','E'],units:['','','keV'],integerAxes:[true,true,false],binMode:'unit',magicPoints:true,magicGuides:true,overlayKeys:['magic'],heatOverlay:true,selected:q.points[0].row.id,nuclideLabels:false,labelValues:true};
 const a=R.build(q,opt,850,620),b=R.build(q,{...opt,markersOn:false},850,620),c=R.build(q,{...opt,labels:['X','Y','E']},850,620);
 assert.equal(b.overlayMarks,0);assert.equal(b.magicMarks,0);assert.equal(c.magicGuideCount,0);assert.equal(c.magicMarks,0);assert.ok(a.shapes.some(x=>x.kind==='selectedMark'));assert.ok(b.shapes.some(x=>x.kind==='selectedMark'));
 assert.ok(a.shapes.some(x=>x.kind==='selectedPointLabel'&&x.text.includes('2600')&&x.text.includes('33')));
});
