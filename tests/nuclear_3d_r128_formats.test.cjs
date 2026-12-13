const test=require('node:test'),assert=require('node:assert/strict');
const C=require('../static/js/nuclear-3d-core.js');
test('all reusable formats are independent of source, axes, ranges and data-specific labels',()=>{
 for(const ws of ['studio3d','chain1d']){
  const spec=C.studioFormatSpec(ws);
  for(const key of ['source','x','y','z','colour','sizecol','weight','xmin','xmax','parity','measured','classMin','classEdges','customAnnotation','highlightNuclide','chainQuantity','chainFixedZ','chainState','chainXMin','chainHighlight','chain_hidden_series'])assert.equal(Object.hasOwn(spec,key),false,key);
  const recipe=ws==='studio3d'?'projection-atlas':'chain-paper',p=C.studioFormatRecipe(ws,recipe),state={source:'local',x:'c1',y:'c2',z:'c3',chainQuantity:'c4',chainFixedZ:50,chainState:'ground',xmin:1,classEdges:'10,20',highlightNuclide:'100Sn'},before={...state};
  Object.assign(state,p);for(const [k,v] of Object.entries(before))assert.equal(state[k],v,k);
 }
});
test('all built-ins and example formats validate without forcing the example input',()=>{
 for(const id of ['scatter3d','surface3d','wireframe3d','column3d','heat2d','scatter2d','projection-atlas','count-histogram','publication'])assert.ok(Object.keys(C.studioFormatRecipe('studio3d',id)).length>0,id);
 for(const id of ['chain-paper','chain-presentation','chain-points','chain-lines'])assert.ok(Object.keys(C.studioFormatRecipe('chain1d',id)).length>0,id);
 const p=C.studioFormatRecipe('studio3d','example',{mode:'hist3d',palette:'viridis',target:'78Ni',N:[26,64],Z:[18,42],file:'x.csv',parity:'ee',composite:true});
 assert.equal(p.mode,'hist3d');assert.equal(p.composite,true);assert.equal(p.sideBasis,'axes');assert.equal(p.source,undefined);assert.equal(p.xmin,undefined);
 const q=C.studioFormatRecipe('chain1d','example',{chain_layout:{range:[1,5]},target:'11Li'});assert.equal(q.chainConnect,true);assert.equal(q.chainFixedZ,undefined);
});
test('format TXT round trip, strict bounds, malformed and private fields rejected',()=>{
 const p=C.validateStudioFormat('studio3d',{mode:'hist3d',legend:'false',font:'14',ratio:'1.35','wall-size-xy':'2.6'});
 const text=C.delimited(['key','value'],[['schema','studio-format-v1'],['workspace','studio3d'],...Object.entries(p)],'\t'),m=new Map(C.readTable(text).rows);m.delete('schema');m.delete('workspace');
 assert.deepEqual(C.validateStudioFormat('studio3d',Object.fromEntries(m)),p);
 for(const q of [{source:'local'},{x:'c0'},{classEdges:'1,2'},{legend:'yes'},{font:100},{ratio:0},{mode:'chain1d'},{'wall-size-xy':8},{__proto__:null,chainQuantity:'private'}])assert.throws(()=>C.validateStudioFormat('studio3d',q));
 assert.throws(()=>C.studioFormatRecipe('chain1d','column3d'));assert.throws(()=>C.studioFormatRecipe('studio3d','example',{mode:'invalid'}));
});
