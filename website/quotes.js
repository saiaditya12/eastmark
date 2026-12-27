// Compare returns across markets, keeping the original currencies for prices.
export function rank(groups, market='ALL') {
  return Object.entries(groups)
    .filter(([symbol]) => market==='ALL' || market===symbol)
    .flatMap(([,g])=>g.rows)
    .sort((a,b)=> b.change-a.change || a.ticker.localeCompare(b.ticker))
}

// Historical points are closes in the sentiment collection window.
// The sole forward point is the next trading session, including after weekends.
export function series(stock){
  const from=Date.parse(stock.date)-10*86400000
  const past=stock.trail_dates.map((day,i)=>({day,value:stock.trail[i]}))
    .filter(d=>Date.parse(d.day)>from && d.day<=stock.date)
  return [...past,{day:null,value:stock.predicted}]
}

export function pastChecks(stock,checks){
  return checks.filter(c=>c.ticker===stock.ticker && c.target_date<=stock.date)
    .sort((a,b)=>b.target_date.localeCompare(a.target_date))
}
