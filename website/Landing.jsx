import React,{useState,useEffect} from 'react'
const links={top:'Overview',markets:'Markets',validation:'Results',faq:'FAQ'}
// Give the opening links a longer glide. Native input always takes priority.
function glide(event){
 if(event.defaultPrevented||event.button||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey||
    matchMedia('(prefers-reduced-motion: reduce)').matches||document.body.classList.contains('paused'))return
 const link=event.target.closest('a[href="#markets"]')
 if(!link||!link.closest('header,.hero'))return
 const start=window.scrollY,section=document.getElementById('markets')
 const distance=section.getBoundingClientRect().top
 if(distance<120)return
 event.preventDefault()
 const controller=new AbortController()
 const stop=()=>controller.abort()
 for(const key of ['wheel','touchstart','keydown','pointerdown','resize','popstate']){
   window.addEventListener(key,stop,{once:true,passive:true,signal:controller.signal})
 }
 const duration=Math.min(1550,650+distance*.94)
 const begin=performance.now()
 function step(now){
   if(controller.signal.aborted)return
   const t=Math.min(1,Math.max(0,(now-begin)/duration))
   const eased=t*t*t*(10+t*(-15+6*t))
   window.scrollTo({top:start+eased*distance,behavior:'instant'})
   if(t<1){requestAnimationFrame(step);return}
   stop()
   if(location.hash!=='#markets')history.pushState(null,'','#markets')
   section.focus({preventScroll:true})
 }
 requestAnimationFrame(step)
}
export function Header({play,onToggle}){
 const [open,set]=useState(false),[active,select]=useState('top')
 useEffect(()=>{
 let frame
 function watch(){if(!frame)frame=requestAnimationFrame(()=>{frame=0;select(Object.keys(links).filter(id=>document.getElementById(id).getBoundingClientRect().top<=innerHeight*.38).pop()||'top')})}
 function key(e){if(e.key==='Escape')set(false)}
 document.addEventListener('click',glide)
 watch();window.addEventListener('scroll',watch,{passive:true});window.addEventListener('keydown',key)
 return ()=>{document.removeEventListener('click',glide);cancelAnimationFrame(frame);window.removeEventListener('scroll',watch);window.removeEventListener('keydown',key)}
 },[])
 return <header className={open?'expanded':''}><div className="between">
 <a className="logo" href="#top" onClick={()=>set(false)}><svg width="32" height="32" viewBox="0 0 32 32" aria-hidden="true"><path d="M1 26L12 6H19L8 26ZM11 26L22 6H29L18 26ZM21 26L28 13L32 20L29 26Z" fill="#ff8549"/></svg>Eastmark</a>
 <button aria-expanded={open} aria-label={open?'Close menu':'Open menu'} className="hamb" onClick={()=>set(!open)}><i/><i/></button>
 <nav>{Object.entries(links).map(([id,name],i)=><a key={id} style={{'--i':i}} aria-current={active===id?'location':undefined} href={'#'+id} onClick={()=>set(false)}>{name}</a>)}</nav>
 <button className="motion" aria-label={play?'Pause motion':'Resume motion'} onClick={onToggle}><svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor"><path d={play?'M3 2h3v12H3zM10 2h3v12h-3z':'M3 2l11 6L3 14z'}/></svg></button>
 </div></header>
}
export function Action(){return <a className="primary" href="#markets">Explore forecasts <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.6"><path d="M3 10h14m-6-6 6 6-6 6"/></svg></a>}
export function Guide(){
 return <section className="shell guide">
 <h2 className="manifest">Follow the conversation behind each forecast.</h2>
 <div className="steps">{[['Pick a stock','Choose a company to compare its latest closing price with the estimate for the next trading session.'],['Read the discussion','Open Social posts or News to see what people are talking about. Translate Chinese and Korean posts into English.'],['Check the results','Compare past estimates with the actual closes in the demo. See how often the model got the direction right.']].map(([title,body],i)=><article key={title}><small>0{i+1}</small><h3>{title}</h3><p>{body}</p></article>)}</div></section>
}
export function FAQ(){return <section className="shell lower" id="faq"><div className="questions"><h2>Common questions</h2><div>{[
 ['Are the prices and posts real?','All prices, news and posts in this demo are simulated. The research links open related searches and price histories.'],
 ['What does the estimate mean?','It is the model’s guess for the next trading day’s closing price. The latest close is the starting point.'],
 ['What does a sentiment score mean?','Scores near +1 mean the language is mostly positive. Scores near −1 mean it is mostly negative. A score near zero can mean mixed opinions or neutral language.'],
 ['Why can a positive score come with a lower estimate?','The model also uses price moves, trading volume and volatility. These can outweigh the tone of the discussion.'],
 ['How do I translate a post?','Open Social posts, choose Read all, then select Translate to English on a post or Translate all to English for the list.'],
 ['How are forecasts tested?','For each test date, the model learns from earlier sessions. Its prediction is then compared with the next closing price. These simulated tests cannot establish real world accuracy.']
 ].map(([q,a])=><details key={q}><summary>{q}</summary><p>{a}</p></details>)}</div></div>
 <div className="finish"><h2>Explore both markets</h2><p>Try the demo without connecting a brokerage account.</p><Action/></div>
 <footer className="between">Eastmark · Simulated data<a href="#top">Back to top ↑</a></footer></section>}
