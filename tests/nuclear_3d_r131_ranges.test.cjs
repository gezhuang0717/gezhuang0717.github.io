const test=require('node:test'),assert=require('node:assert/strict');
const C=require('../static/js/nuclear-3d-core.js');
test('manual bounds are optional, independent and backwards-compatible',()=>{
 assert.deepEqual(C.activeRange(false,'invalid','-100'),[null,null]);
 assert.deepEqual(C.activeRange(true,'0',''),[0,null]);
 assert.deepEqual(C.activeRange('true','','2.5'),[null,2.5]);
 assert.throws(()=>C.activeRange(true,'3','2'));
 assert.throws(()=>C.activeRange(true,'x','2'));
 const migrated=C.migrateRangeSettings({xmin:'0',xmax:'3',ymin:'9',yRange:'false',chainXYXMax:'100'});
 assert.equal(migrated.xRange,'true');assert.equal(migrated.yRange,'false');assert.equal(migrated.zRange,'false');assert.equal(migrated.chainXYXRange,'true');assert.equal(migrated.chainCoordRange,'false');
 const rows=C.importTable('X,Y,Z\n0,1,2\n1,2,3\n2,3,4').rows;
 const run=enabled=>C.prepare(rows,{keys:['c0','c1','c2'],limits:[C.activeRange(enabled,'1','1'),[],[]]});
 assert.equal(run(false).points.length,3);assert.equal(run(true).points.length,1);assert.equal(run(true).excluded.range,2);
 const xy=enabled=>{const [xMin,xMax]=C.activeRange(enabled,'1','1');return C.prepareChain(rows,{type:'xy',xKey:'c0',quantity:'c1',xMin,xMax})};
 assert.equal(xy(false).points.length,3);assert.equal(xy(true).points.length,1);
 const p=C.sanitizePopupSettings({source:'ame',xRange:false,chainXYXRange:true});assert.equal(p.settings.xRange,'false');assert.equal(p.settings.chainXYXRange,'true');
});
