const test=require('node:test'),assert=require('node:assert/strict');
const C=require('../static/js/nuclear-3d-core.js'),R=require('../static/js/nuclear-3d-render.js');
const d=C.importTable('Z,N,value,sigma\n50,66,-2,0.1\n50,67,0,0\n51,66,2,0.2\n51,67,4,0.3\n51,69,,');
const p=C.prepare(d.rows,{keys:['c0','c1','c2']});
const opts={labels:['Z','N','ME'],units:['','','keV'],camera:{az:38,el:26,zoom:1},errorMode:'xyz'};
test('all rendering modes and projections produce finite vector geometry',()=>{
 for(const mode of ['scatter','lines','stems','surface','wireframe','hist3d','heat-count','heat-mean','heat-weighted','heat-median','heat-min','heat-max','heat-std','hist1d'])for(const plane of ['3d','xy','xz','yz']){
   const s=R.build(p,{...opts,mode,plane},960,540),svg=R.svg(s);
   assert.ok(s.rendered>0,mode+' '+plane);assert.ok(svg.startsWith('<?xml'));assert.doesNotMatch(svg,/\b(?:NaN|Infinity|undefined)\b/);assert.ok(s.shapes.length>5);
   if(mode.startsWith('heat-')||['hist3d','hist1d'].includes(mode))assert.equal(s.bins.reduce((a,b)=>a+b.count,0),p.points.length);
 }
});
test('independent markers, errors, deterministic sampling and pure render',()=>{
 const before=JSON.stringify(p),s=R.build(p,{...opts,mode:'scatter',plane:'3d',renderLimit:2});
 assert.equal(s.rendered,2);assert.ok(s.note.includes('sample'));assert.equal(JSON.stringify(p),before);assert.equal(R.build(p,{...opts,mode:'scatter',errorMode:'none'}).errorBars,0);assert.ok(R.build(p,{...opts,mode:'scatter',errorMode:'z'}).errorBars>0);
});
test('empty data and XML escaping remain valid',()=>{const e=R.build({points:[],domains:[null,null,null]},{emptyText:'<not & present>'});assert.equal(e.rendered,0);assert.match(R.svg(e),/&lt;not &amp; present&gt;/);});

test('reserved bands and responsive geometry across fourteen styles, four projections, rotations and three passes',()=>{
 const modes=['scatter','lines','stems','surface','wireframe','hist3d','heat-count','heat-mean','heat-weighted','heat-median','heat-min','heat-max','heat-std','hist1d'];
 const title='AME2026 / NUBASE2026 — measured ground-state nuclear data and reference mass excess';
 for(let pass=0;pass<3;pass++)for(const [w,h] of [[320,440],[390,470],[900,620]])for(const mode of modes)for(const plane of ['3d','xy','xz','yz']){
   const s=R.build(p,{...opts,title,labels:['Neutron number (N)','Proton number (Z)','Mass excess of nuclear ground state'],colourLabel:'Mass excess, evaluated full precision (keV)',mode,plane,padding:11+pass*5,camera:{az:[38,133,-75][pass],el:[26,65,-40][pass],zoom:1}},w,h);
   assert.ok(s.layout.frame.bottom>s.layout.frame.top,mode);
   for(const b of s.textBoxes)assert.ok(b.left>=7.9&&b.right<=s.width-7.9&&b.top>=7.9&&b.bottom<=s.height-7.9,JSON.stringify(b));
   for(let i=0;i<s.textBoxes.length;i++)for(let j=i+1;j<s.textBoxes.length;j++){
    const a=s.textBoxes[i],b=s.textBoxes[j];
    if(['tick','axis','selected'].includes(b.role)||['tick','axis','selected'].includes(a.role))assert.ok(!R.overlaps(a,b,0),JSON.stringify({mode,plane,a,b}));
   }
   for(const q of s.picks)assert.ok(q.x>=0&&q.x<=s.width&&q.y>=s.layout.frame.top-1&&q.y<=s.layout.frame.bottom+1,JSON.stringify({mode,plane,q}));
   assert.doesNotMatch(R.svg(s,2400),/\b(?:NaN|Infinity|undefined)\b/);
   assert.match(R.svg(s,2400),/width="2400"/);
 }
});
test('camera fit, clip and layout do not change numerical records',()=>{
 const before=JSON.stringify(p),s=R.build(p,{...opts,padding:22,camera:{az:120,el:80,zoom:5,panX:200,panY:100}},320,440);
 assert.equal(JSON.stringify(p),before);assert.ok(s.shapes.some(x=>x.clip));assert.match(R.svg(s),/clipPath id="studio-plot-clip"/);
});
