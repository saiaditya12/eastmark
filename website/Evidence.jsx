import React,{useRef,useState,useEffect} from 'react'
import data from './evidence.json'
import {breakdown,topics,termsFor,english,research} from './evidence.js'

const fixed=(n,d=2)=>n.toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d})
const signed=(v,d=2)=>(v>0?'+':'')+fixed(v,d)
const tone=v=>v>0?'pos':v<0?'neg':'minor'
const day=t=>new Date(t.slice(0,10)+'T00:00:00Z').toLocaleDateString('en-GB',{day:'numeric',month:'short',timeZone:'UTC'})
const value=(r,n)=>fixed(n,r.currency==='KRW'?0:2)
const sources=r=>[[r.forum,r.forum_posts,r.forum_score],['Telegram',r.telegram_posts,r.telegram_score],['Exa',r.news,r.news_score]]
const names={social:'Social posts',news:'News',sentiment:'Combined sentiment',prices:'Price levels',forecast:'Forecast inputs'}
const mood=n=>Math.abs(n)<.05?'Mixed':Math.abs(n)<.15?(n>0?'Slightly positive':'Slightly negative'):(n>0?'Positive':'Negative')
const angle=<svg className="chev" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path d="M3 6l5 5 5-5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round"/></svg>

function Fold({name,state,children,title}) {
 const {active,setActive}=state
 const open=active===name
 return <div className={'fold fold-'+name}>
   <button aria-controls={'reason-'+name} aria-expanded={open} onClick={()=>setActive(open?null:name)}>{title}{angle}</button>
   <div className="reason" id={'reason-'+name} hidden={!open}>{children}</div>
 </div>
}

function EvidenceLink({name,state,children,filter}){
 return <button className="recordsLink" onClick={()=>state.show({name,filter})}>{children}</button>
}

function Topic({name,r,state}){
 const {groups,leaders,records}=breakdown(data[r.ticker].items,name)
 const tied=leaders.length>1
 const social=name==='social'
 const score=social?r.social_score:r.news_score
 const total=records.length
 const most=leaders[0]
 const wording=social?{
   growth:'expect the business to grow',weakness:'raise concerns about sales or profits',calendar:'discuss when results will be announced'
 }:{growth:'say profits beat expectations',weakness:'report weaker demand and higher losses',calendar:'cover the company’s calendar'}
 const good=records.filter(p=>p.score>0).length
 const bad=records.filter(p=>p.score<0).length
 return <Fold name={name} state={state} title={<><span>{names[name]} <small>{records.length}</small></span><b className={tone(score)}>{mood(score)}</b></>}>
   <p>{tied?<>Two topics tied for first place. <mark>{leaders.map(x=>x.label).join(' and ')}</mark> each appeared {most.n} times.</>:<><mark>{most.n} of {total}</mark> {social?'posts':'headlines'} {wording[most.key]}.</>}</p>
   <p>{good} positive · {bad} negative · {total-good-bad} neutral</p>
   <small>Choose a topic to read the examples.</small>
   <div className="counts">{groups.map(({key,label,n})=>
    <EvidenceLink name={name} filter={key} state={state} key={key}><span>{label}</span><b>{n}</b></EvidenceLink>)}</div>
   <div className="recordfoot"><span>{social?r.forum+' + Telegram':'Exa'} · Demo</span><EvidenceLink name={name} state={state}>Read all {records.length}</EvidenceLink></div>
 </Fold>
}

export function Signals({r,state}){
 const {bars}=data[r.ticker]
 const low=bars.find(b=>b.low===r.support),high=bars.find(b=>b.high===r.resistance)

 return <aside className="signals">
 <div className="between"><h3>Market signals</h3><span className="minor">Position · {r.position}</span></div>
 <Fold name="prices" state={state} title={<span className="pair"><span><small>Support</small><b>{value(r,r.support)} {r.currency}</b></span><span><small>Resistance</small><b>{value(r,r.resistance)} {r.currency}</b></span></span>}>
 <p>Here, <mark>support</mark> is the lowest price in the last 20 trading sessions ({day(low.date)}). <mark>Resistance</mark> is the highest ({day(high.date)}).</p>
 <EvidenceLink name="prices" state={state}>See daily highs and lows</EvidenceLink>
 </Fold>
 <div className="between signalHeader"><span>Last 10 days</span><span>Overall tone</span></div>
 <Topic r={r} name="social" state={state}/>
 <Topic r={r} name="news" state={state}/>
 <Fold name="sentiment" state={state} title={<><span>Combined sentiment</span><b className={tone(r.sentiment)}>{mood(r.sentiment)}</b></>}>
 <p><mark>{mood(r.sentiment)}</mark> describes how people write about {r.name}. We average the three scores below. Positive numbers mean optimism, negative numbers mean concern. This score is not a predicted price change.</p>
 <div className="counts">{sources(r).map(([label,n,v])=><div className="between" key={label}><span>{label} · {n}</span><b className={tone(v)}>{signed(v)}</b></div>)}</div>
 <EvidenceLink name="sentiment" state={state}>Read the posts and headlines</EvidenceLink>
 </Fold>
 <small className="signalNote">Tap a row to see why. All examples are simulated.</small>
 <div className="related"><small>Explore real data</small><ResearchLink r={r} source="Exa"/><ResearchLink r={r} source="prices"/></div>
 </aside>
}

export function ForecastReason({r,state}){
 const terms=termsFor(r,data[r.ticker].effect)
 const driver=terms.find(t=>t.key!=='intercept'&&Math.sign(t.amount)===Math.sign(r.change))||terms[0]
 return <Fold name="forecast" state={state} title={<span>Why this forecast?</span>}>
  <p>The model expects {r.name} to close <mark>{value(r,Math.abs(r.predicted-r.close))} {r.currency} {r.change>0?'higher':'lower'}</mark> next session. The strongest push in that direction came from <b>{driver.label}</b>.</p>
  <p>The latest session included {r.daily.mentions} social {r.daily.mentions===1?'post':'posts'} and {r.daily.news} news {r.daily.news===1?'item':'items'}.</p>
  <EvidenceLink name="forecast" state={state}>See the calculation and posts used</EvidenceLink>
 </Fold>
}

function ResearchLink({r,source,topic}){
 const [label,url]=research(r,source,topic)
 return <a className="deepLink" href={url} target="_blank" rel="noopener noreferrer">{label}<svg width="14" height="14" viewBox="0 0 16 16" aria-hidden="true"><path d="M9 2h5v5M14 2L7 9M6 3H2v11h11v-4" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round"/></svg></a>
}

function Post({post:p,r,translateAll}){
 const translation=english(p)
 const [override,setOverride]=useState(null)
 const translated=translation&&(override??translateAll)
 const language=p.source==='Naver'?'Korean':'Chinese'
 return <article>
  <div className="between"><strong>{p.source} · {day(p.published)} · {p.published.slice(11,16)} UTC</strong><b className={tone(p.score)}>{p.score>0?'Positive':p.score<0?'Negative':'Neutral'}</b></div>
  <p lang={translated?'en':p.source==='Naver'?'ko':p.source==='LIHKG'?'zh-Hant':'en'}>{translated?translation:p.text.split(' · ')[1]}</p>
  <div className="rowTools">
  {translation&&<button className="translate" onClick={()=>setOverride(!translated)}>{translated?'Show '+language:'Translate to English'}</button>}
  <ResearchLink r={r} source={p.source} topic={p.topic}/>
  </div>
  {p.modelInput&&<small>Included in the next-close forecast</small>}
 </article>
}

function Records({r,items,name,filter}){
 const [translateAll,translate]=useState(false)
 const [src,setSource]=useState('All')
 const [topic,setTopic]=useState(filter||'All')
 const list=name==='social'||name==='news'?breakdown(items,name).records:items
 const shown=list.filter(p=>(src==='All'||src===p.source)&&(topic==='All'||topic===p.topic))
 const sources=[...new Set(list.map(p=>p.source))]
 return <>
 <div className="recordFilters">
 {sources.length>1&&<label>Source <select value={src} onChange={e=>setSource(e.target.value)}>{['All',...sources].map(s=><option key={s}>{s}</option>)}</select></label>}
 {topics[name]&&<label>Topic <select value={topic} onChange={e=>setTopic(e.target.value)}><option value="All">All</option>{Object.entries(topics[name]).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>}
 <small aria-live="polite">{shown.length} of {list.length} records</small></div>
 {shown.some(english)&&<button className="translate bulk" onClick={()=>translate(!translateAll)}>{translateAll?'Show original posts':'Translate all to English'}</button>}
 <div className="items">
 {shown.length===0&&<p>No matching records. Try another source or topic.</p>}
 {shown.map((p,i)=><Post key={[p.source,p.published,i,translateAll].join('-')} post={p} r={r} translateAll={translateAll}/>)}
 </div>
 </>
}
function Contributions({r,pack}){
 const terms=termsFor(r,pack.effect)
 return <>
 <p>Positive numbers push the forecast up. Negative numbers pull it down. Add these numbers to get the predicted percentage change.</p>
 <div className="scroll"><table><thead><tr><th>Input</th><th>Contribution</th></tr></thead><tbody>
 {terms.map(t=><tr key={t.key}><td>{t.label}</td><td className={tone(t.amount)}>{signed(100*t.amount,3)}</td></tr>)}
 <tr><td>Predicted change</td><td>{signed(r.change*100,3)}%</td></tr></tbody></table></div>
 <p>Each input is compared with its training average and multiplied by its fitted weight after scaling. Even zero posts can affect the estimate. These values explain the model, not what caused a market move.</p>
 <h3>Latest session records</h3>
 <Records r={r} name="inputs" items={pack.items.filter(p=>p.modelInput)}/>
 </>
}

export function SourceDialog({r,state}){
 const ref=useRef()
 const {name,filter}=state.modal
 const pack=data[r.ticker]
 useEffect(()=>{
   const dlg=ref.current
   dlg.showModal()
   const before=document.body.style.overflow
   document.body.style.overflow='hidden'
   return ()=>{document.body.style.overflow=before;dlg.close()}
 },[])
 const file={mode:'synthetic',ticker:r.ticker,currency:r.currency,cutoff:r.cutoff,
   ...(name==='forecast'?{modelFeatures:r.features,returnContributions:pack.effect,forecast:r.predicted,close:r.close}:{}),
   ...(name==='prices'||name==='forecast'?{bars:pack.bars}:{}),
   ...(name==='prices'?{}:{records:name==='forecast'?pack.items.filter(p=>p.modelInput):topics[name]?breakdown(pack.items,name).records:pack.items})}
 return <dialog className="sourceDialog" aria-labelledby="evidence-title" ref={ref} onCancel={()=>state.show(null)} onClick={e=>{if(e.target===ref.current)state.show(null)}}>
 <div className="dialogBody">
 <div className="between"><span className="eyebrow">{r.ticker}　/　SYNTHETIC DEMO</span><button aria-label="Close sources" className="exit" onClick={()=>state.show(null)}>×</button></div>
 <h3 id="evidence-title">{r.name} · {names[name]}</h3>
 <p className="disclaimer">{name==='prices'?'These price bars were generated for the demo.':'These examples are fictional. Search links open related real-world results, not original sources.'}</p>
 <a className="getfile" href={'data:application/json;charset=utf-8,'+encodeURIComponent(JSON.stringify(file,null,2))} download={r.ticker+'-'+name+'-demo.json'}>Download sample data (.json)</a>
 {name==='prices'?<div className="scroll"><table><thead><tr><th>Session</th><th>Low</th><th>High</th><th>Close · {r.currency}</th></tr></thead><tbody>
 {[...pack.bars].reverse().map(b=><tr key={b.date}><td>{day(b.date)}</td><td className={b.low===r.support?'levelHit':''}>{value(r,b.low)}</td><td className={b.high===r.resistance?'levelHit':''}>{value(r,b.high)}</td><td>{value(r,b.close)}</td></tr>)}
 </tbody></table></div>:name==='forecast'?<Contributions r={r} pack={pack}/>:<Records name={name} filter={filter} items={pack.items} r={r}/>}
 </div></dialog>
}
