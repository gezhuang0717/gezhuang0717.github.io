const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs');
const C=require('../static/js/nuclear-3d-core.js');
test('public example metadata excludes internal preparation narrative and preserves provenance',()=>{
 const base='static/data/examples/nudat3/',forbidden=/Matching counts|prior_audit_transcription|measurement-master transcription|await primary-table recheck|history records at|after deduplication|Publication DOIs in CSV|audit candidate/i;
 for(const p of ['static/js/nuclear-3d-ui.js','static/js/nuclide-chart.js',base+'catalogue.csv',base+'catalogue.txt',base+'README.txt',base+'JYFLTRAP_2021_2026_mass_excess.csv',base+'JYFLTRAP_2021_2026_scope.csv','static/data/jyfltrap-2021-2026/measurement_history.csv','static/data/jyfltrap-2021-2026/missing_mass_coordinates.csv','static/data/jyfltrap-2021-2026/provenance.txt'])assert.doesNotMatch(fs.readFileSync(p,'utf8'),forbidden,p);
 const csv=C.readTable(fs.readFileSync(base+'catalogue.csv','utf8')),txt=C.readTable(fs.readFileSync(base+'catalogue.txt','utf8'));assert.deepEqual(csv,txt);
 const d=C.readTable(fs.readFileSync(base+'JYFLTRAP_2021_2026_mass_excess.csv','utf8')),i=Object.fromEntries(d.header.map((k,i)=>[k,i]));
 assert.equal(d.rows.length,129);assert.equal(d.rows.filter(r=>r[i.evidence]==='provisional_compilation').length,93);
 assert.ok(d.rows.every(r=>r[i.doi]&&C.number(r[i.value])!==null&&r[i.state]));
});
