const test=require('node:test'),assert=require('node:assert/strict');
const CP=require('../static/js/chain-plot.js');
test('legend filtering preserves all original points and supports independent source labels',()=>{
 const p=[{styleKey:'ame',y:1},{styleKey:'loaded:新测量',y:2},{styleKey:'loaded:second',y:3},{styleKey:'loaded:新测量',y:4}];
 const before=JSON.stringify(p),k=CP.legendKey('loaded:新测量'),h=new Set([k]);
 assert.match(k,/^legend:[0-9a-f]+$/);assert.notEqual(k,CP.legendKey('loaded:second'));
 assert.deepEqual(CP.visibleLegendPoints(p,h).map(x=>x.y),[1,3]);assert.equal(JSON.stringify(p),before);
 h.delete(k);assert.deepEqual(CP.visibleLegendPoints(p,h),p);
 const restored=CP.restoreLegendHidden({[k]:false,ame:false,'legend:bad':false,[CP.legendKey('ame')]:true});assert.deepEqual([...restored],[k]);
 assert.equal(CP.visibleLegendPoints(p,new Set(p.map(x=>CP.legendKey(x.styleKey)))).length,0);
});
test('typed session format retains encoded visibility keys',()=>{
 const TD=require('../static/js/chart-typed-data.js'),key=CP.legendKey('hybrid:α;β');
 for(const format of ['csv','txt']){const raw=TD.portableDelimited('Z,N,value\\n50,66,1',{quantity:'custom'},{ame:true,[key]:false},format);assert.equal(TD.restore(raw).series[key],false);}
});
