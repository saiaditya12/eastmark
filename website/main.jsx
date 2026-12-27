import {Header,Action,Guide,FAQ} from './Landing.jsx'
import React,{useState,useRef,useEffect} from 'react'
import {createRoot} from 'react-dom/client'
import gsap from 'gsap'
import {create} from './scene'
import {Signals,ForecastReason,SourceDialog} from './Evidence.jsx'
import {markets} from './data.json'

import {rank,series,pastChecks} from './quotes.js'
const all=rank(markets)
const fmt=(n,d=2)=>n.toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d})
const sign=n=>(n>0?'+':'')+fmt(n)
const price=(r,n)=>fmt(n,r.currency==='HKD'?2:0)
const pct=r=>sign(r.change*100)+'%'
const tone=n=>n>0?'pos':'neg'
function graph(a,w,h,lo=Math.min(...a),hi=Math.max(...a)){
 return a.map((v,i)=>(i?'L':'M')+i*w/(a.length-1)+' '+(h-((v-lo)/(hi-lo||1))*h)).join(' ')
}
function Spark({r}){
 return <svg className="spark" viewBox="0 0 90 30"><path d={graph(series(r).slice(0,-1).map(p=>p.value),90,26)} transform="translate(0 2)" fill="none" stroke="currentColor" strokeWidth="1.8"/></svg>
}
function Stage({running,r}){
 const can=useRef()
 useEffect(()=>create(can.current,running,series(r).map(p=>p.value)),[r.ticker])
 return <button className="stage" aria-label="Scatter and reassemble the hologram" ref={el=>{if(el)el.onpointermove=e=>{let box=el.getBoundingClientRect();el.style.setProperty('--dx',((e.clientX-box.left)/box.width-.5)*18+'px')}}}>
 <canvas ref={can}/><svg className="trace" viewBox="0 0 210 100" aria-hidden="true">
 <defs><linearGradient id="fade" x2="0" y2="1"><stop stopColor="#ff904f" stopOpacity=".55"/><stop offset="1" stopColor="#ff904f" stopOpacity="0"/></linearGradient></defs>
 <path d={graph(series(r).slice(0,-1).map(p=>p.value),202,74)+' L202 100 H0Z'} fill="url(#fade)"/>
 <path d={graph(series(r).slice(0,-1).map(p=>p.value),202,74)} fill="none" stroke="white" strokeWidth="2.6" strokeLinejoin="round"/>
 </svg></button>
}
function shortDate(v){
 return new Date(v+'T00:00:00Z').toLocaleDateString('en-GB',{day:'numeric',month:'short',timeZone:'UTC'})
}
function Chart({r,state}){
 const [hover,focus]=useState(null)
 const points=series(r),last=points.length-1
 const values=points.map(p=>p.value)
 const min=Math.min(...values),max=Math.max(...values)
 const x=i=>i*600/last, y=v=>16+122*(max-v)/(max-min||1)
 const point=hover??last
 const label=i=>i===last?'Next session':shortDate(points[i].day)
 function inspect(e){
   const box=e.currentTarget.getBoundingClientRect()
   const fraction=(e.clientX-box.left)/box.width
   focus(Math.round(Math.max(0,Math.min(1,fraction))*last))
 }
 const path=graph(values.slice(0,-1),x(last-1),122,min,max)
 return <div className="history">
 <div className="between stockhead"><h3>{r.name}</h3><span className="minor">{r.ticker}</span></div>
 <div className="priceHead" aria-live="polite">
   <div><div className="minor">Latest close · {shortDate(r.date)}</div>
   <div className="quote">{price(r,r.close)} <small>{r.currency}</small></div></div>
   <div><div className="minor">Predicted next close</div>
   <div className="quote">{price(r,r.predicted)} <small>{r.currency}</small></div></div>
   <div className="movement"><div className="minor">Forecast change</div><b className={tone(r.change)}>{r.direction} {pct(r)}</b></div>
 </div>
 <div className="plotkey"><span>Daily close</span><span>Forecast</span><strong>{label(point)} · {price(r,values[point])} {r.currency}</strong></div>
 <svg viewBox="0 0 600 154" className="bigchart" tabIndex="0" role="slider" aria-label="Daily closing prices and next-session forecast" aria-valuemin="0" aria-valuemax={last} aria-valuenow={point} aria-valuetext={label(point)+', '+price(r,values[point])+' '+r.currency}
 onPointerMove={inspect} onPointerDown={inspect} onPointerLeave={e=>{if(e.pointerType==='mouse')focus(null)}} onBlur={()=>focus(null)}
 onKeyDown={e=>{if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();focus(Math.min(last,Math.max(0,point+(e.key==='ArrowRight'?1:-1))))}}}>
 <defs><linearGradient id="closeFill" x2="0" y2="1"><stop stopColor="#72ecd7" stopOpacity=".19"/><stop offset="1" stopColor="#72ecd7" stopOpacity="0"/></linearGradient></defs>
 {[16,57,98,139].map(i=><path key={i} d={'M0 '+i+'H600'} stroke="#ffffff14"/>)}
 <path d={'M'+x(last-1)+' 0v154'} stroke="#ffffff45" strokeDasharray="3 4"/>
 <path transform="translate(0 16)" d={path+' L'+x(last-1)+' 138 H0 Z'} fill="url(#closeFill)"/>
 <path transform="translate(0 16)" d={path} fill="none" stroke="#72ecd7" strokeWidth="2.6" strokeLinejoin="round"/>
 <path d={'M'+x(last-1)+' '+y(r.close)+' L600 '+y(r.predicted)} stroke="#ff904f" strokeDasharray="6 5" strokeWidth="2.8"/>
 {values.map((v,i)=><circle key={i} cx={x(i)} cy={y(v)} r={i>=last-1?5:3.5} fill={i===last?'#ff904f':'#72ecd7'}/>)}
 <circle cx={x(point)} cy={y(values[point])} r="9" fill="none" stroke={point===last?'#ff904f':'#72ecd7'}/>
 </svg><div className="between minor"><span>{label(0)}</span><span style={{color:'#ff904f'}}>Next session</span></div>
 <ForecastReason r={r} state={state}/>
 </div>
}
function Checks({r,checks}){
 const records=pastChecks(r,checks)
 return <div className="backtests"><h3>{r.name} · Past forecasts</h3>
 <p className="minor">Each forecast was made using data through the previous session. Error is the forecast minus the simulated close.</p>
 <div className="scroll"><table><thead><tr><th>Date</th><th>Forecast · {r.currency}</th><th>Simulated close</th><th>Error</th><th>Direction</th></tr></thead>
 <tbody>{records.slice(0,5).map(c=><tr key={c.target_date}><td>{shortDate(c.target_date)}</td><td>{price(r,c.predicted)}</td><td>{price(r,c.actual)}</td><td>{price(r,c.error)}</td><td>{c.direction===c.actual_direction?'Correct':'Missed'}</td></tr>)}</tbody></table></div></div>
}
function App(){
 const [market,setMarket]=useState('ALL'),[r,select]=useState(all[0])
 const [active,setActive]=useState(null), [modal,show]=useState(null)
 const state={active,setActive,modal,show}
 function pick(v,field=null){
   select(v);setActive(field);show(null)
 }
 function openField(e,v,field){
   e.stopPropagation()
   pick(v,field)
   requestAnimationFrame(()=>{
     const el=document.querySelector('.fold-'+field)
     el.querySelector('button').focus({preventScroll:true})
     el.scrollIntoView({block:'center'})
   })
 }
 const running=useRef(!matchMedia('(prefers-reduced-motion: reduce)').matches),[play,toggle]=useState(running.current)
 const ranking=rank(markets,market), g=markets[r.market], m=g.metrics
 function choose(k){setMarket(k);pick(rank(markets,k)[0])}
 useEffect(()=>{
   if(!running.current)return
   gsap.from('.intro>*',{y:22,opacity:0,stagger:.08,duration:.75,ease:'power3.out'})
 },[])
 useEffect(()=>{
 document.body.classList.toggle('paused',!play)
 },[play])
 return <>
 <Header play={play} onToggle={()=>{running.current=!play;toggle(!play)}}/>
 <main id="top"><section className="hero shell">
 <Stage r={r} running={running}/>
 <div className="intro">
 <div className="eyebrow"><i/> Simulated market data</div>
 <h1>From sentiment<br/>to forecast</h1>
 <p>See how social posts and news shape the next closing price estimate for stocks in Hong Kong and South Korea.</p>
 <div className="actions"><Action/></div>
 <div className="proof">10 stocks <b/> 2 exchanges <b/> 653 posts and articles</div>
 </div>
 <div className="hint"><span/> Scroll to explore markets</div>
 </section>
 <div className="ticker"><div className="shell strip" aria-label="Latest close and predicted move">{ranking.map(v=><a href="#markets" onClick={()=>pick(v)} key={v.ticker}><div><strong>{v.ticker}</strong><span>{price(v,v.close)} {v.currency}</span><small className={tone(v.change)}>Est. {pct(v)}</small></div><Spark r={v}/></a>)}</div></div>
 <section id="markets" tabIndex={-1} className="shell lower">
 <div className="eyebrow">18 DEC 2026　 /　 09:00 UTC　 /　 SYNTHETIC DATA</div>
 <div className="between heading"><h2>Next session forecasts</h2><div className="switch">{['ALL','HKEX','KRX'].map((k,i)=><button key={k} aria-pressed={k===market} onClick={()=>choose(k)}>{['All markets','Hong Kong','South Korea'][i]}</button>)}</div></div>
 <div className="dash"><Chart key={r.ticker} r={r} state={state}/>
 <Signals r={r} state={state}/></div>
 {modal&&<SourceDialog r={r} state={state}/>}
 <div className="rankingHead"><h3>Forecast ranking</h3>
 <p className="minor">Stocks with the largest predicted rise appear first. Select an underlined number to see why.</p></div>
 <div className="scroll"><table className="ranktable"><thead><tr>{['Rank','Company','Predicted move','Latest close','Forecast close','Price trend','Social posts','Sentiment'].map(t=><th key={t}>{t}</th>)}</tr></thead>
 <tbody>{ranking.map((v,i)=><tr key={v.ticker} className={v===r?'on':''} onClick={()=>{pick(v);document.querySelector('.dash').scrollIntoView({block:'nearest'})}}>
 <td>{String(i+1).padStart(2,'0')}</td><td><button aria-pressed={v===r}>{v.name}<small>{v.ticker}</small></button></td>
 <td><button className={'fieldLink '+tone(v.change)} onClick={e=>openField(e,v,'forecast')} aria-label={v.name+' forecast explanation'}>{v.direction} {pct(v)}</button></td>
 <td>{price(v,v.close)} <span className="unit">{v.currency}</span></td><td>{price(v,v.predicted)} <span className="unit">{v.currency}</span></td>
 <td><Spark r={v}/></td><td><button className="fieldLink" onClick={e=>openField(e,v,'social')} aria-label={v.name+' social post topics'}>{v.mentions}</button></td>
 <td><button className={'fieldLink '+tone(v.sentiment)} onClick={e=>openField(e,v,'sentiment')} aria-label={v.name+' sentiment breakdown'}>{sign(v.sentiment)}</button></td></tr>)}</tbody></table></div>
 <p className="minor">Sentiment measures the tone of posts and news. −1 means very negative, 0 means neutral and +1 means very positive.</p>
 </section>
 <Guide/><section className="shell lower" id="validation"><div className="eyebrow">{r.market==='HKEX'?'HONG KONG':'SOUTH KOREA'}　 /　 {m.folds} TEST DATES　 /　 {m.n} FORECASTS</div>
 <div className="between heading"><h2>Past forecast results</h2><a href="validation.csv" download>Download both markets (.csv)</a></div>
 <div className="scroll"><table><thead><tr><th>Model</th><th>MAE · {r.currency}</th><th>RMSE · {r.currency}</th><th>MAE · basis points</th><th>Direction accuracy</th></tr></thead>
 <tbody>{[['Prices + sentiment','predicted'],['Prices only','price_only'],['Unchanged close','unchanged']].map(([name,k])=><tr key={k}><td>{name}</td><td>{fmt(m[k].mae)}</td><td>{fmt(m[k].rmse)}</td><td>{fmt(m[k].mae_bps)}</td><td>{fmt(m[k].accuracy*100,1)}%</td></tr>)}</tbody></table></div>
 <p>Each test uses earlier sessions to train a ridge regression model. Lower mean absolute error (MAE) and root mean squared error (RMSE) indicate closer predictions.</p>
 <Checks r={r} checks={g.checks}/>
 <details><summary>How the forecast works</summary><p>At 09:00 UTC, the model combines recent returns, volatility and volume with the count and average tone of messages since the previous snapshot. It estimates the next return and applies it to the latest close. The dashboard separately shows ten days of sentiment averaged across sources.</p></details>
 </section><FAQ/></main></>

}
createRoot(document.getElementById('root')).render(<App/>)
