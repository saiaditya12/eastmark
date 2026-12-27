import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {rank,series,pastChecks} from './quotes.js'
const {markets}=JSON.parse(readFileSync('data.json','utf8'))
for(const k of ['ALL','HKEX','KRX']){
 const rows=rank(markets,k)
 assert.equal(rows.length,k==='ALL'?10:5)
 assert.equal(new Set(rows.map(s=>s.ticker)).size,rows.length)
 for(const [i,r] of rows.entries()){
   if(i)assert.ok(rows[i-1].change>=r.change)
   assert.ok(Math.abs(r.predicted/r.close-1-r.change)<1e-8)
   if(k!=='ALL')assert.equal(k,r.market)
   const points=series(r),past=points.slice(0,-1)
   assert.equal(points.filter(v=>v.day===null).length,1)
   assert.equal(points.at(-1).value,r.predicted)
   assert.equal(past.at(-1).value,r.close)
   assert.equal(past.at(-1).day,r.date)
   assert.ok(past.length>1 && past.every(p=>Date.parse(r.date)-Date.parse(p.day)<10*86400000))
   assert.ok(points.every(p=>Number.isFinite(p.value)))
   const records=pastChecks(r,markets[r.market].checks)
   assert.equal(records[0].actual,r.close)
   assert.ok(records.every(c=>c.last_label<=c.origin && c.origin<c.target_date && c.target_date<=r.date))
   assert.equal(records.length,r.validation.n)
 }
 console.log(k,rows.map(s=>s.ticker).join(' '))
}

import {breakdown,termsFor} from './evidence.js'
const evidence=JSON.parse(readFileSync('evidence.json','utf8'))
const same=(a,b)=>assert.ok(Math.abs(a-b)<1e-8)
const mean=a=>a.reduce((s,i)=>s+i.score,0)/a.length
let rowsChecked=0
for (const r of rank(markets)){
 const {items,bars,effect}=evidence[r.ticker]
 rowsChecked+=items.length
 assert.equal(bars.length,20)
 assert.equal(Math.max(...bars.map(b=>b.high)),r.resistance)
 assert.equal(Math.min(...bars.map(b=>b.low)),r.support)
 const terms=termsFor(r,effect)
 assert.equal(terms.length,12)
 assert.ok(terms.every(x=>x.label&&Number.isFinite(x.amount)))
 same(terms.reduce((s,x)=>s+x.amount,0),r.change)
 for(const kind of ['news','social']){
   const {records,leaders,groups}=breakdown(items,kind)
   assert.equal(groups.reduce((n,g)=>n+g.n,0),records.length)
   assert.ok(leaders.every(t=>t.n===Math.max(...groups.map(g=>g.n))))
   assert.equal(records.length,kind==='social'?r.mentions:r.news)
   same(mean(records),r[kind+'_score'])
   assert.equal(records.filter(p=>p.modelInput).length,kind==='social'?r.daily.mentions:r.daily.news)
 }
 same([r.forum,'Exa','Telegram'].reduce((s,source)=>s+mean(items.filter(p=>p.source===source))/3,0),r.sentiment)
}
console.log(rowsChecked,'items reconciled against all 10 forecasts')
for (const {items} of Object.values(evidence)) {
 for (const record of items) {
   assert.equal(Math.sign(record.score),{growth:1,weakness:-1,calendar:0}[record.topic])
 }
}
import {english,research} from './evidence.js'
let count=0
for (const r of rank(markets)) {
 for(const p of evidence[r.ticker].items){
   if(p.source===r.forum){
    assert.match(english(p),/^[A-Za-z ]/)
    count++
   }
   const url=new URL(research(r,p.source,p.topic)[1])
   assert.equal(url.protocol,'https:')
   assert.ok(!url.search.includes('undefined'))
 }
}
console.log(count,'non-English records have translations')
