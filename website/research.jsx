import {english,research} from './evidence.js'
import React,{useState,useRef} from 'react'
import {createRoot} from 'react-dom/client'
import {Header,Action} from './Landing.jsx'
import {Stage,Chart,Spark} from './Visual.jsx'
import {pastChecks} from './quotes.js'

const num=(v,d=2)=>v==null?'—':v.toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d})
const pct=x=>x==null?'Pending':num(100*x)+'%'
const money=(r,x)=>num(x,r.currency==='HKD'?2:0)+' '+r.currency
const order=(a,b)=>(b.change??-Infinity)-(a.change??-Infinity)||a.ticker.localeCompare(b.ticker)
const groups=[['Prices + sentiment','predicted'],['Prices only','price_only'],['Unchanged close','unchanged']]
function Grid({head,rows}){
 return <div className="scroll"><table><thead><tr>{head.map(h=><th key={h}>{h}</th>)}</tr></thead>
 <tbody>{rows.map((row,i)=><tr key={i}>{row.map((v,j)=><td key={j}>{v}</td>)}</tr>)}</tbody></table></div>
}
function Inputs({r}){
 const names={base:'Training average',prices:'Price and volume',forum:r.forum,telegram:'Telegram',news:'Exa news'}
 return <details><summary>What moved this estimate?</summary>
 <p>Each line adds to the predicted return. A basis point is 0.01%. These contributions describe the model, not what caused a market move.</p>
 {Object.entries(r.attribution).map(([key,v])=><div className="between effect" key={key}><span>{names[key]}</span><b className={v<0?'neg':'pos'}>{v>0?'+':''}{num(v*10000)} bp</b></div>)}
 <p>Using prices alone, a separately fitted model estimated {money(r,r.price_only)}. The full model used {r.train_n} training examples through {r.last_label}.</p>
 </details>
}
function Signals({r,data}){
 const [translated,translate]=useState(false)
 const coverage=data.coverage.filter(c=>c.ticker===r.ticker)
 const items=data.references[r.ticker]||[]
 return <aside><h3>Market signals</h3><p>10 days · {r.mentions} posts · {r.news} articles</p>
 <div className="between effect"><span>Combined tone</span><b>{num(r.sentiment)}</b></div>
 {coverage.map((c,i)=>{
 const rows=items.filter(p=>p.source===c.source).reverse()
 const score=[r.forum_score,r.telegram_score,r.news_score][i]
 return <details key={c.source}><summary>{c.source} · {c.items} items · {num(score)}</summary>
 <p>{c.days_with_items} of 10 days covered. {c.matched_lexicon} items matched the dictionary. {c.likes_present} included likes, {c.views_present} views and {c.followers_present} follower counts.</p>
 {data.mode==='demo'&&c.source===r.forum&&<button className="recordsLink" onClick={()=>translate(!translated)}>{translated?'Show originals':'Translate to English'}</button>}
 <div className="samples">{rows.length===0?'No matching items.':rows.map((p,j)=><div key={j}>
 <small>{p.published.replace('T',' ').slice(0,16)} UTC · {num(p.score)}</small>
 {p.text&&<p>{translated?(english(p)||p.text):p.text}</p>}
 {p.terms.join(', ')||'No matched words'} {p.url&&<a href={p.url} target="_blank" rel="noopener noreferrer">Original ↗</a>}</div>)}</div>
 {data.mode==='demo'&&<a href={research(r,c.source,'')[1]} target="_blank" rel="noreferrer">Related research ↗</a>}
 </details>})}
 <p>Inputs since the previous cutoff included {r.daily.mentions} posts and {r.daily.news} articles. {r.pending_posts} arrived after the price cutoff.</p>
 <a href={research(r,"prices")[1]} target="_blank" rel="noreferrer">External price history ↗</a>
 <p>20 session low and high<br/>{money(r,r.support)} to {money(r,r.resistance)}</p><small>Position · {r.position}</small></aside>
}
function Results({r,g,data}){
 const m=g.metrics, f=g.forward
 const checks=pastChecks(r,g.checks)
 const log=(data.ledger||[]).filter(v=>v.ticker===r.ticker).reverse()
 return <section id="validation" className="shell lower">
 <div className="eyebrow">{r.market} · {m.folds} test dates · {m.n} held out forecasts · {m.with_text} with text</div>
 <div className="between heading"><h2>Did sentiment help?</h2><a download="validation.csv" href={window.validationFile}>Download both markets (.csv)</a></div>
 {!m.n?<p>More history is needed to run a chronological test.</p>:<>
 <div className="pairs">{groups.slice(1).map(([name,key])=>{
 const v=g.paired[key], band=v.interval
 return <article key={key}><small>Compared with {name.toLowerCase()}</small>
 <h3>{num(Math.abs(v.gain_bps))} bp {v.gain_bps>0?'less error':v.gain_bps<0?'more error':'difference'}</h3>
 <p>Lower error on {v.wins} of {v.dates} dates.</p>
 <p>{band?'95% range for error reduction from '+num(band[0])+' to '+num(band[1])+' bp. '+(band[0]<=0&&band[1]>=0?'The difference is inconclusive.':''):'Fewer than 20 dates. Too little history to estimate uncertainty.'}</p></article>})}</div>
 <p>Each date counts equally. Positive error reduction favors sentiment. The range uses 2,000 resamples of five consecutive test dates, keeping companies together. It describes this sample only.</p>
 <Grid head={['Model','MAE · '+r.currency,'RMSE','MAE · bp','Direction correct']} rows={groups.map(([name,k])=>[name,num(m[k].mae),num(m[k].rmse),num(m[k].mae_bps),pct(m[k].accuracy)])}/>
 <p>MAE is the average absolute miss. RMSE gives larger misses more weight. An unchanged forecast predicts a flat close every time.</p>
 <h3>{r.name} · Historical tests</h3>
 {checks.length?<Grid head={['Origin','Target','Estimate','Observed','Error','Direction']} rows={checks.slice(0,10).map(v=>[v.origin,v.target_date,num(v.predicted),num(v.actual),num(v.error),v.direction===v.actual_direction?'Correct':'Missed'])}/>:<p>No scored dates for this stock.</p>}</>}
 <h3>Forecasts recorded before the outcome</h3>
 {data.mode==='demo'?<p>Simulated tests cannot show real world accuracy. No demo entry is counted as an issued forecast.</p>:<><p>{r.market} · {f.issued} issued · {f.pending} pending · {f.scored} scored · {f.unscorable} unscorable. {f.scored>0?'MAE '+money(r,f.mae)+' · direction correct '+pct(f.accuracy):'No measured forward accuracy yet.'}</p>
 {log.length>0&&<Grid head={[r.ticker,'Status','Forecast','Observed','Error']} rows={log.slice(0,10).map(v=>[v.origin,v.status,num(v.predicted),num(v.actual),num(v.error)])}/>}</>}
 </section>
}
export function Report({data}){
 const all=Object.values(data.markets).flatMap(g=>g.rows).sort(order)
 const [market,set]=useState('ALL'),[r,pick]=useState(all[0]),[sort,by]=useState('change')
 const running=useRef(!matchMedia('(prefers-reduced-motion: reduce)').matches),[play,toggle]=useState(running.current)
 const rows=all.filter(v=>market==='ALL'||v.market===market).sort((a,b)=>(b[sort]??-Infinity)-(a[sort]??-Infinity)||order(a,b))
 const demo=data.mode==='demo', label=demo?'Simulated data':data.execution==='replay'?'Archive replay':'Provider snapshot'
 const visual=r
 const top=()=>document.querySelector('.dash').scrollIntoView({block:'start'})
 return <><Header play={play} onToggle={()=>{running.current=!play;toggle(!play);document.body.classList.toggle('paused',play)}}/>
 <main id="top" className="research"><section className="hero shell">
 {r.predicted!=null&&<Stage r={r} running={running}/>}
 <div className="intro"><div className="eyebrow"><i/>{label} · {data.asof.slice(0,10)}</div>
 <h1>From sentiment<br/>to forecast</h1><p>Compare the next closing price estimate with the latest close, then check whether posts and news improved past forecasts.</p>
 <div className="actions"><Action/></div><div className="proof">{all.length} stocks <b/> {all.filter(v=>v.predicted!=null).length} estimates <b/> {all.length-all.filter(v=>v.predicted!=null).length} pending</div></div>
 {r.predicted==null&&<aside className="waiting"><h3>{r.name}</h3><p>{r.issues.join(' · ')}</p></aside>}</section>
 <div className="ticker"><div className="shell strip">{all.map(v=><a key={v.ticker} href="#markets" onClick={()=>{set('ALL');pick(v)}}><div><strong>{v.ticker}</strong><span>{money(v,v.close)}</span><small>{pct(v.change)}</small></div><Spark r={v}/></a>)}</div></div>
 <section id="markets" tabIndex={-1} className="shell lower"><div className="eyebrow">{label} · {data.asof.slice(0,16).replace('T',' ')} UTC · {data.clock==='seen'?'First observed':'Publication time'}</div>
 <div className="between heading"><h2>Next session forecasts</h2><div className="switch">{['ALL','HKEX','KRX'].map(k=><button key={k} aria-pressed={market===k} onClick={()=>{set(k);pick(all.find(v=>k==='ALL'||v.market===k))}}>{k}</button>)}</div></div>
 {data.warnings.length>0&&<details className="notice"><summary>{data.warnings.length} data and validation notices</summary>{data.warnings.map((w,i)=><p key={i}>{w}</p>)}</details>}
 <div className="dash">{r.predicted==null?<div className="history"><h3>{r.name} · Pending</h3><p>{r.date} · {money(r,r.close)}</p>{r.issues.map(x=><p key={x}>{x}</p>)}</div>:<Chart key={r.ticker} r={visual} state={<Inputs r={r}/>}/>}
 <Signals key={r.ticker} r={r} data={data}/></div>
 <div className="between heading"><h3>Forecast ranking</h3><select aria-label="Sort ranking" value={sort} onChange={e=>by(e.target.value)}><option value="change">Predicted move</option><option value="mentions">Social mentions</option><option value="sentiment">Sentiment</option></select></div>
 <Grid head={['Company','Latest close','Forecast','Direction','Move','Posts','Tone']} rows={rows.map(v=>[<button aria-pressed={v===r} onClick={()=>{pick(v);requestAnimationFrame(top)}}>{v.name}<small>{v.ticker}</small></button>,money(v,v.close),v.predicted==null?'—':money(v,v.predicted),v.direction,pct(v.change),v.mentions,num(v.sentiment)])}/>
 </section><Results data={data} r={r} g={data.markets[r.market]}/>
 <section className="shell lower" id="faq"><h2>How to read this report</h2>
 <details><summary>What does the model learn?</summary><p>One ridge regression per exchange predicts the next return using five price features, three tone scores and three activity counts. The latest close multiplied by one plus that return gives the estimate.</p></details>
 <details><summary>What counts as evidence?</summary><p>Open a source for matched terms and links where available. An exclamation mark marks negated words. The dictionary can miss sarcasm and context. A zero may mean no match. The model uses the latest session window through 09:00 UTC, while the summaries cover ten days.</p></details>
 <details><summary>Can earlier forecasts use later posts?</summary><p>Each historical refit uses only outcomes through its origin date. Publication time assumes posts were available when published. First observed mode waits until collection and can have much less history. Only the separate ledger records forecasts before later outcomes.</p></details>
 <footer><a href="#top">Eastmark · {label} · Back to top ↑</a></footer></section></main></>
}
const payload=document.getElementById('snapshot')
if(payload)createRoot(document.getElementById('root')).render(<Report data={JSON.parse(payload.textContent)}/>)
