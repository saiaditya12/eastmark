import React from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {Report} from './research.jsx'
const html=readFileSync('../Eastmark.html','utf8')
const data=JSON.parse(html.split('id="snapshot">')[1].split('</script>')[0])
const render=()=>renderToStaticMarkup(<Report data={data}/>)
assert.match(render(),/Did sentiment help/)
assert.match(render(),/Translate to English/)
data.mode='live'
data.execution='replay'
for(const group of Object.values(data.markets)){
 group.metrics={folds:0,n:0,with_text:0}
 for(const r of group.rows)Object.assign(r,{predicted:null,change:null,issues:['Insufficient history'],direction:'Pending'})
}
const page=render()
assert.match(page,/Insufficient history/)
assert.match(page,/Archive replay/)
assert.doesNotMatch(page,/NaN|Infinity|Translate to English/)
console.log('React render checks passed for complete and pending states')
