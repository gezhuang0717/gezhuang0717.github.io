const test=require('node:test'),assert=require('node:assert/strict');
const C=require('../static/js/nuclear-3d-core.js'),R=require('../static/js/nuclear-3d-render.js');
test('uniform subscript group in Canvas and SVG',()=>{
 for(const raw of ['S₂ₙ (MeV)','S2n (MeV)','S₂n (MeV)','S2ₙ (MeV)','S_2n (MeV)']){
  const a=R.scientificTextLayout(raw,20);
  assert.deepEqual(a.map(r=>[r.text,r.kind,r.shift]),[['S','normal',0],['2n','sub',4.8],[' (MeV)','normal',0]]);
  assert.ok(Math.abs(a[1].size-14.4)<1e-12);
 }
 assert.equal(C.scientificTextRuns('S2p')[1].text,'2p');
 assert.deepEqual(C.scientificTextRuns('100Sn'),[{kind:'normal',text:'100Sn'}]);
 const scene={mode:'scatter',width:320,height:200,bg:'#fff',shapes:[{type:'text',x:160,y:40,text:'S₂ₙ (MeV)',size:20,align:'center',fill:'#111'}]};
 assert.match(R.svg(scene),/<tspan font-size="14.4" dy="4.8">2n<\/tspan><tspan font-size="20" dy="-4.8"> \(MeV\)<\/tspan>/);
 const positions=[],ctx={setTransform(){},clearRect(){},save(){},restore(){},measureText(s){return {width:s.length*10}},fillText(s,x,y){positions.push([s,x,y,this.font])}};
 R.canvas(scene,ctx);assert.equal(positions[1][0],'2n');assert.equal(positions[1][2],44.8);assert.equal(positions[2][2],40);
});
const rows=[];for(const N of [19,20,28,50,82,83])for(const Z of [19,20,28,50,51])rows.push([Z,N,Z+N,1+(N+Z)/20].join(','));
const d=C.importTable('Z,N,A,Energy\n'+rows.join('\n')),p=C.prepare(d.rows,{keys:['c1','c0','c3']}),base={plane:'3d',labels:['N','Z','S₂ₙ'],units:['','','MeV'],integerAxes:[true,true,false],binMode:'unit',histMetric:'mean',magicGuides:true,magicGuideLabels:true,magicGuideStyle:'solid',nuclideLabels:true,legend:true};
for(const [w,h] of [[320,560],[390,560],[960,760]])test('both magic families retained through cameras and modes '+w,()=>{
 const raw=JSON.stringify(p);
 for(const az of [-90,-45,0,45,90,135,180])for(const mode of ['scatter','surface','wireframe','stems','hist3d']){
  const opt={...base,mode,camera:{az,el:22,zoom:1,panX:0,panY:0}},a=R.build(p,opt,w,h),b=R.build(p,{...opt,magicGuideLabels:false},w,h);
  assert.deepEqual(a.magicGuideKeysByAxis,{N:[20,28,50,82],Z:[20,28,50]});
  assert.equal(a.magicGuideCount,7);assert.equal(b.magicGuideCount,7);
  assert.ok(a.shapes.some(x=>x.kind==='magicGuideKey'&&x.nuclearAxis==='N'));assert.ok(a.shapes.some(x=>x.kind==='magicGuideKey'&&x.nuclearAxis==='Z'));
  assert.ok(!b.shapes.some(x=>x.kind==='magicGuideKey'||x.kind==='magicGuide'));
  assert.deepEqual(a.layout.frame,b.layout.frame);assert.deepEqual(a.bins,b.bins);assert.deepEqual(a.colourBar,b.colourBar);
  assert.equal(a.rendered,b.rendered);
  const ts=a.shapes.filter(x=>x.kind==='magicGuideKey'||x.kind==='axisNameFallback');assert.ok(ts.every(x=>x.bounds.y0>=h&&x.bounds.y1<=a.height&&x.bounds.x0>=0&&x.bounds.x1<=w));
  assert.doesNotMatch(R.svg(a),/\b(?:NaN|Infinity|undefined)\b/);
 }
 assert.equal(JSON.stringify(p),raw);
});
test('N/Z switches and nonphysical planes remain independent',()=>{
 const a=R.build(p,{...base,mode:'scatter',magicN:false});assert.deepEqual(a.magicGuideKeysByAxis,{N:[],Z:[20,28,50]});assert.equal(a.magicGuideCount,3);
 const b=R.build(p,{...base,mode:'scatter',magicZ:false});assert.deepEqual(b.magicGuideKeysByAxis,{N:[20,28,50,82],Z:[]});assert.equal(b.magicGuideCount,4);
 const c=R.build(p,{...base,mode:'scatter',labels:['X','Y','Energy']});assert.equal(c.magicGuideCount,0);
 const q=C.prepare(d.rows,{keys:['c1','c2','c3']}),s=R.build(q,{...base,mode:'scatter',labels:['N','A','Energy']});
 assert.ok(s.shapes.some(x=>x.kind==='magicGuideLine'&&x.nuclearAxis==='Z'&&x.coefficients[0]===-1&&x.coefficients[1]===1));
});
