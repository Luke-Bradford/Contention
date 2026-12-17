// Read the independent release before looking at the rendered links or cover.
const assert=require('node:assert/strict')
const {readFileSync}=require('node:fs')

function expected(reviews,study){
 assert.ok(Array.isArray(reviews)&&reviews.includes(study),'Missing study '+study)
 const take=reviews.includes('vale.html')&&reviews.includes('junction.html')
 const cover=take?'ValeTake':reviews.includes('grit.html')?'Grit':'Slate'
 return {take,cover}
}
module.exports=(home,study)=>{
 const raw=readFileSync(new URL('latest.js',home),'utf8').trim()
 const release=/^window\.artNow\(([\s\S]+)\);$/.exec(raw)
 assert.ok(release,'Missing master release')
 return expected(JSON.parse(release[1]).data.reviews,study)
}
if(require.main===module){
 const slate=['roof.html'],grit=[...slate,'grit.html']
 assert.throws(()=>expected(slate,'grit.html'),/Missing study/)
 assert.throws(()=>expected(['grit.html'],'roof.html'),/Missing study/)
 assert.deepEqual(expected(slate,'roof.html'),{take:false,cover:'Slate'})
 assert.deepEqual(expected(grit,'roof.html'),{take:false,cover:'Grit'})
 assert.deepEqual(expected([...grit,'vale.html'],'grit.html'),{take:false,cover:'Grit'})
 assert.deepEqual(expected([...grit,'vale.html','junction.html'],'grit.html'),{take:true,cover:'ValeTake'})
}
