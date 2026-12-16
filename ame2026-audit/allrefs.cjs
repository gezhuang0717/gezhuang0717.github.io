const path=require('node:path'), assert=require('node:assert/strict');
const root=path.resolve('static'), api=require(root+'/js/nuclear-reference-evidence.js'), index=require(root+'/data/nuclear-references2026/index.json');
const counts={},addresses=new Set(),origins=new Map();
for(const part of index.shards){
  const shard=require(root+'/data/nuclear-references2026/'+part.path);
  for(const id of Object.keys(shard.states)){
    const table=api.evidenceTable(shard,id);
    assert.ok(table.length,id);
    for(const row of table){
      assert.equal(row.state_id,id);
      counts[row.section]=(counts[row.section]||0)+1;
      for(const field of Object.keys(row).filter(k=>k.endsWith('_url')&&row[k])){
        for(const str of row[field].split(/\s*[|;]\s*(?=https:)/)){
          const u=new URL(str);
          assert.equal(u.protocol,'https:');
          if(u.hash.startsWith('#page=')){
            const max=u.pathname.includes('120001')?206:u.pathname.includes('120002')?378:u.pathname.includes('120003')?469:434;
            const pg=+u.hash.slice(6);assert.ok(pg>0&&pg<=max,str)
          }
          if(!addresses.has(str)){
            addresses.add(str);origins.set(u.hostname,(origins.get(u.hostname)||0)+1)
          }
        }
      }
    }
  }
}
assert.equal(counts.state,6151);assert.equal(counts.state_property_reference,15092);console.log(counts,addresses.size,origins);
