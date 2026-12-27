export const topics = {
  social: {growth:'Growth optimism', weakness:'Demand and profit concerns', calendar:'Earnings dates'},
  news: {growth:'Earnings above estimates',weakness:'Weaker demand and rising losses',calendar:'Board announcements'}
}
export function breakdown(items, kind) {
  const records=items.filter(p=>(p.source==='Exa')===(kind==='news'))
  const groups=Object.entries(topics[kind]).map(([key,label])=>({
    label,key,n:records.filter(p=>p.topic===key).length
  })).filter(g=>g.n).sort((a,b)=>b.n-a.n)
  return {records,groups,leaders:groups.filter(g=>g.n===groups[0]?.n)}
}
export function termsFor(r, effect) {
  const labels={
    return_1:'Last session’s return',return_5:'Five-session return',volatility_10:'Price volatility',
    range_1:'Daily price range',relative_volume:'Relative trading volume',
    forum_score:r.forum+' sentiment',telegram_score:'Telegram sentiment',news_score:'News sentiment',
    forum_log_count:r.forum+' post count',telegram_log_count:'Telegram post count',
    news_log_count:'News volume',intercept:'Model baseline'
  }
  return Object.entries(effect).map(([key,amount])=>({key,label:labels[key],amount}))
    .sort((a,b)=>Math.abs(b.amount)-Math.abs(a.amount))
}

// Exact translations of every non-English phrase in this fixed demo.
const translations = {
 '今日公布業績':'The company announces its results today.',
 '看好增長，表現強勁':'I expect growth. The company is performing well.',
 '前景看淡，盈利下滑，風險增加':'The outlook is poor. Profits are falling and risks are increasing.',
 '수요 감소 실적 부진 우려':'There are concerns about falling demand and weak results.',
 '실적 발표 일정':'Schedule for announcing earnings.',
 '호실적 기대감 성장':'Expectations of strong results are growing.'
}
export function english(p) {
 return translations[p.text.split(' · ')[1]] || null
}
export function research(r,source,topic){
 const query=({growth:'earnings growth',weakness:'weak demand profits',calendar:'earnings announcement'})[topic]||'earnings'
 const ticker=encodeURIComponent(r.ticker)
 if(source==='prices')return ['View real price history on Yahoo Finance','https://finance.yahoo.com/quote/'+ticker+'/history/']
 if(source==='Exa')return ['Search related news','https://news.google.com/search?q='+encodeURIComponent(r.name+' '+query)]
 const site=({LIHKG:'lihkg.com',Naver:'stock.naver.com',Telegram:'t.me'})[source]
 if(!site)return ['Research '+r.name,'https://finance.yahoo.com/quote/'+ticker+'/']
 const lang=source==='Naver'?['실적','수요','실적 발표']:['增長','盈利下滑','業績']
 const keyword=source==='Telegram'?query:lang[['growth','weakness','calendar'].indexOf(topic)]||''
 return ['Search '+source+' discussions','https://www.google.com/search?q='+encodeURIComponent('site:'+site+' '+(source==='Telegram'?r.name:r.local)+' '+keyword)]
}
