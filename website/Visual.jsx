import React,{useEffect,useRef,useState} from 'react'
import {series} from './quotes.js'
import {create} from './scene'
const fmt=(n,d=2)=>n.toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d})
const sign=n=>(n>0?'+':'')+fmt(n)
const price=(r,n)=>fmt(n,r.currency==='HKD'?2:0)
const pct=r=>sign(r.change*100)+'%'
const tone=n=>n>0?'pos':'neg'
function graph(a,w,h,lo=Math.min(...a),hi=Math.max(...a)){
 return a.map((v,i)=>(i?'L':'M')+i*w/Math.max(1,a.length-1)+' '+(h-((v-lo)/(hi-lo||1))*h)).join(' ')
}
export function Spark({r}){
 return <svg className="spark" viewBox="0 0 90 30"><path d={graph(series(r).slice(0,-1).map(p=>p.value),90,26)} transform="translate(0 2)" fill="none" stroke="currentColor" strokeWidth="1.8"/></svg>
}
export function Stage({running,r}){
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
export function Chart({r,state}){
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
 {state}
 </div>
}
