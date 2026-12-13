const test=require('node:test'),assert=require('node:assert/strict');
const C=require('../static/js/nuclear-3d-core.js'),R=require('../static/js/nuclear-3d-render.js');
const d=C.importTable("Z,N,value,value_sigma,other,colour,state,source,measurement_id\n3,3,1,0.1,7,90,g,eval,a\n3,4,2,0.2,,10,g,eval,b\n3,5,3,,9,,g,eval,c\n3,5,4,0.4,8,50,g,eval,d\n3,6,5,0.5,6,60,g,eval,e\n3,4,6,0.6,5,20,m,eval,f\n4,4,7,0.7,,30,g,eval,g\n5,5,8,0.8,1,40,g,eval,h\n4,3,9,0.9,1,50,g,eval,i\n2,4,0,0,1,0,g,eval,j\n3,7,-2#,0.2,1,10,g,eval,k");
const p=(opts={})=>C.prepareChain(d.rows,{family:'isotope',fixed:3,observable:'c2',colourKey:'c5',...opts});
test('true one-dimensional selection needs no third observable and preserves source identities',()=>{
 const s=p({state:'ground'});assert.deepEqual(s.points.map(q=>q.row.id),['a','b','c','d','e','k']);
 assert.equal(s.points[1].raw[1],2);assert.equal(s.points[1].ds[1].s,.2);assert.equal(s.points[2].ds[1].s,null);assert.equal(s.points[2].colour,null);
 assert.equal(s.points[0].raw.length,2);assert.equal(s.domains.length,2);assert.equal(s.points[5].ds[1].estimated,true);
 assert.equal(s.excluded.chain,4);assert.equal(s.excluded.state,1);
});
test('physical isotope, isotone, isobar and N=Z families use exact varying coordinates',()=>{
 assert.deepEqual(p({family:'isotope',fixed:3,state:'ground',coordinate:'N'}).points.map(q=>q.raw[0]),[3,4,5,5,6,7]);
 assert.deepEqual(p({family:'isotone',fixed:4}).points.map(q=>q.raw[0]),[2,3,3,4]);
 assert.deepEqual(p({family:'isobar',fixed:7}).points.map(q=>q.raw[0]),[3,3,4]);
 const s=p({family:'nz'});assert.deepEqual(s.points.map(q=>q.raw[0]),[6,8,10]);assert.equal(s.chain.step,2);
 assert.equal(C.chainSegments(s.points,s.chain).length,2);
 assert.throws(()=>p({family:'isotope',coordinate:'Z'}));assert.throws(()=>p({family:'isobar',fixed:0}));assert.throws(()=>p({family:'isotope',fixed:3.5}));
});
test('duplicates remain independent and never become arbitrary connecting endpoints',()=>{
 const s=p({state:'ground'});assert.deepEqual(C.chainSegments(s.points,s.chain).map(q=>q.map(x=>x.row.id)),[['a','b'],['e','k']]);
 const a=p();assert.ok(C.chainSegments(a.points,a.chain).every(([x,y])=>x.row.state===y.row.state&&x.row.source===y.row.source));
});
test('filter on the actual observable only; missing colour is not zero or an exclusion',()=>{
 const s=p({state:'ground',measured:true,scale:'log',xLimits:[7,9],yLimits:[2,5]});assert.deepEqual(s.points.map(q=>q.row.id),['b','c','d','e']);assert.equal(s.excluded.flag,1);
 assert.equal(s.points[1].colour,null);assert.equal(s.points[0].v[1],Math.log10(2));
 const invalid={...d.rows[0],A:100};assert.equal(C.prepareChain([invalid],{observable:'c2',fixed:3}).excluded.coordinate,1);
 const unknown={...d.rows[0],state:'?'};assert.equal(C.prepareChain([unknown],{observable:'c2',fixed:3,state:'excited'}).points.length,0);
});
test('draws real XY chain without altering the source or adding a third exported observable',()=>{
 const s=p({state:'ground'}),before=JSON.stringify(s),opt={mode:'chain1d',labels:['A','Value'],units:['','keV'],integerAxes:[true,false],errorMode:'z',wallPlanes:['xy','xz','yz'],connect:true,colourLabel:'Colour'};
 for(const width of [320,850,1440]){const r=R.build(s,opt,width,600);assert.equal(r.mode,'chain1d');assert.equal(r.plane,'xy');assert.equal(r.rendered,6);assert.equal(r.chainSegmentCount,2);assert.equal(r.errorBars,5);assert.equal(r.projectedPoints,0);assert.doesNotMatch(R.svg(r),/\b(?:NaN|Infinity|undefined)\b/);}
 const [h,...rows]=C.exportRows(s,['A','Value'],['','keV'],['linear','linear']);assert.ok(!h.includes('z_value'));assert.ok(h.includes('chain_family'));assert.ok(rows.every(q=>q.length===h.length));assert.equal(rows[1][h.indexOf('y_sigma')],.2);assert.equal(rows[2][h.indexOf('y_sigma')],null);assert.equal(JSON.stringify(s),before);
});
test('manual class mapping remains independent of chain geometry and exported point count',()=>{
 const s=p({state:'ground'}),r=R.build(s,{labels:['A','Value'],units:['','keV'],colourConfig:{method:'manual',edges:'20,60',lo:'0',hi:'100'},connect:false},850,600);
 assert.deepEqual(r.colourBar.mapping.edges,[20,60]);assert.equal(r.rendered,6);assert.equal(r.chainSegmentCount,0);assert.equal(R.colourBarTable(r.colourBar).rows.length,3);
 assert.equal(C.validatedSettings({mode:'chain1d'},[]).mode,'chain1d');
 const k=C.sanitizePopupSettings({source:'ame',mode:'chain1d',chainFamily:'isotope',chainFixed:3,chainObservable:'me',chainConnect:true}).settings;assert.equal(k.chainObservable,'me');assert.equal(k.chainFixed,'3');
 const privateResult=C.sanitizePopupSettings({source:'local',chainObservable:'private column',chainFixed:3});assert.equal(privateResult.settings.chainObservable,undefined);assert.equal(privateResult.privateSource,true);
});
