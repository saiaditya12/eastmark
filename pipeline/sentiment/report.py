"""A self-contained, progressively enhanced HTML report with inline SVG."""
from datetime import date
from html import escape as esc
from pathlib import Path
from statistics import fmean
from .universe import utc

HERE = Path(__file__).parent
NAMES = {"HKEX": "Hong Kong", "KRX": "South Korea"}


def price(x, currency):
    return "—" if x is None else f"{x:,.{2 if currency=='HKD' else 0}f}"


def pct(x):
    return "—" if x is None else f"{x:+.2%}"


def tone(x):
    return "muted" if x is None or x == 0 else ("positive" if x > 0 else "negative")


def number(x):
    return "—" if x is None else f"{x:+.2f}"


def short(day):
    return date.fromisoformat(day).strftime("%d %b")


def chart(row, checks):
    """Solid closes, dashed out-of-sample estimates and a separate future point."""
    currency = row["currency"]
    pred = {c["target_date"]: c["predicted"] for c in checks if c["ticker"] == row["ticker"]}
    values = row["trail"]
    days = row["trail_dates"]
    guessed = [pred.get(day) for day in days] + [row["predicted"]]
    all_y = values + [v for v in guessed if v is not None]
    lo, hi = min(all_y), max(all_y)
    space = max((hi-lo)*.13, hi*.001)
    lo, hi = lo-space, hi+space

    def x(i):
        return 10 + i * 27

    def y(v):
        return 14 + 128 * (hi-v)/(hi-lo)

    svg = ['<svg viewBox="0 0 640 178" role="img" aria-label="Last 20 closes, '
           'out-of-sample forecasts and next estimate">']
    for k in range(4):
        v = lo + (hi-lo)*k/3
        svg.append(f'<path d="M10 {y(v):.1f} H560" class="grid"/>'
                   f'<text x="635" y="{y(v)+4:.1f}" text-anchor="end">{price(v,currency)}</text>')
    for i in (0, 5, 10, 15, 19):
        anchor = "start" if i == 0 else "middle"
        svg.append(f'<text x="{x(i)}" y="166" text-anchor="{anchor}">{short(days[i])}</text>')
    svg.append(f'<path class="future" d="M{x(19)+13} 6 V148"/>')
    svg.append('<text x="558" y="166" class="futureLabel">n+1</text>')
    path = " ".join(f"{x(i)} {y(v):.2f}" for i, v in enumerate(values))
    svg.append(f'<path fill="#54ddbd" fill-opacity=".07" d="M10 142 L{path} L{x(19)} 142 Z"/>')
    svg.append(f'<polyline points="{path}" class="real"/>')
    for i, v in enumerate(guessed):
        if v is None:
            continue
        if i > 0 and guessed[i-1] is not None:
            svg.append(f'<path class="prediction" d="M{x(i-1)} {y(guessed[i-1]):.2f} L{x(i)} {y(v):.2f}"/>')
        when = short(days[i]) if i < 20 else "Next session"
        svg.append(f'<circle cx="{x(i)}" cy="{y(v):.2f}" r="{4.5 if i==20 else 2.4}" fill="#ffbe79">'
                   f'<title>{when} · estimate {price(v,currency)}</title></circle>')
    for i, v in enumerate(values):
        svg.append(f'<circle cx="{x(i)}" cy="{y(v):.2f}" r="{4 if i==19 else 2.5}" fill="#66e1c1">'
                   f'<title>{short(days[i])} · close {price(v,currency)}</title></circle>')
    return "".join(svg) + "</svg>"


def detail(r, checks, index):
    cur = r["currency"]
    delta = r["change"]
    change = f'<span class="move {tone(delta)}">{pct(delta)}</span>' if delta is not None else ""
    issues = esc(" · ".join(r["issues"]))
    d = r["daily"]
    note = issues or (f'Model inputs since the prior cutoff · {d["mentions"]} social / {d["news"]} news')
    return f"""
    <article class="focus" data-stock="{index}" {'hidden' if index else ''}>
      <div class="primary">
        <div class="eyebrow">{r['ticker']} &nbsp; / &nbsp; {cur} &nbsp; / &nbsp; {short(r['date'])} close</div>
        <h2>{esc(r['name'])}</h2>
        <div class="numbers">
          <div><small>Last close</small><strong>{price(r['close'],cur)}</strong></div>
          <div><small>Next close · estimate</small><strong>{price(r['predicted'],cur)} {change}</strong></div>
        </div>
        <p class="note">{note}</p>
      </div>
      <div class="chart">
        <div class="legend"><span><i></i>Observed close</span>
          <span><i class="dash"></i>Model estimate</span><span>20 sessions</span></div>
        {chart(r,checks)}
      </div>
    </article>"""


def ranking_row(r, index, maximum):
    cur, sentiment = r["currency"], r["sentiment"]
    delta, n = r["change"], r["mentions"]
    tilt = {"Up":"↗", "Down":"↘", "Flat":"→", "Pending":"–"}[r["direction"]]
    a, b = (100*r[k]/maximum for k in ["forum_posts","telegram_posts"])
    title = f"{r['forum']} {r['forum_posts']} · Telegram {r['telegram_posts']} · Exa {r['news']}"
    score = sentiment if sentiment is not None else -2
    order = {"Up":2, "Flat":1, "Down":0, "Pending":-1}[r["direction"]]
    return f"""
    <tr data-key="{index}" data-posts="{n}" data-score="{score}" data-move="{order}"
        data-change="{delta if delta is not None else -99}" class="{'selected' if not index else ''}">
      <td class="rank">{index+1:02}</td>
      <td><button class="asset" aria-pressed="{'false' if index else 'true'}">{esc(r['name'])}
          <small>{r['ticker']}</small></button></td>
      <td><div class="mentions" title="{title}"><b>{n:,}</b>
          <span class="track"><i style="width:{a:.1f}%"></i><i style="width:{b:.1f}%"></i></span></div></td>
      <td class="num {tone(sentiment)}">{number(sentiment)}</td>
      <td class="num">{price(r['close'],cur)}</td>
      <td class="num forecast">{price(r['predicted'],cur)}</td>
      <td><span class="direction {tone(delta)}">{tilt} {r['direction']}</span></td>
      <td class="num">{price(r['support'],cur)}</td>
      <td class="num">{price(r['resistance'],cur)}</td>
    </tr>"""


def validation(group):
    m, currency = group["metrics"], group["currency"]
    if not m["n"]:
        return '<p>No eligible test dates yet. Collect more sessions for the training window.</p>'
    lines = []
    for name, key in [("Prices + sentiment", "predicted"), ("Prices only", "price_only"),
                      ("Unchanged close", "unchanged")]:
        perf = m[key]
        lines.append(f"""<tr><td>{name}</td><td>{perf['mae']:,.2f}</td><td>{perf['rmse']:,.2f}</td>
                      <td>{perf['mae_bps']:.1f}</td><td>{perf['accuracy']:.1%}</td></tr>""")
    diff = m["predicted"]["mae_bps"] - m["unchanged"]["mae_bps"]
    compare = "higher" if diff > 0 else "lower"
    return f"""<div class="sub">{m['folds']} test dates · {m['n']} forecasts · {m['with_text']} with text</div>
    <div class="scroll"><table class="metrics"><thead><tr><th>Model</th><th>MAE · {currency}</th>
    <th>RMSE · {currency}</th><th>MAE · bp</th><th>Direction hit rate</th></tr></thead>
    <tbody>{''.join(lines)}</tbody></table></div>
    <p class="fine">The sentiment model’s average absolute error was {abs(diff):.2f} basis points {compare}
    than the unchanged-close baseline. Lower error is better. A flat call counts as correct only on a flat day.</p>"""


def sources(group):
    lines = []
    for s in group["rows"]:
        counts = "".join(f'<td>{s[k]}</td>' for k in ("forum_posts","telegram_posts","news","pending_posts"))
        scores = "".join(f'<td>{number(s[k])}</td>' for k in ("forum_score","telegram_score","news_score"))
        lines.append(f'<tr><td>{s["ticker"]}</td>{counts}{scores}</tr>')
    return f"""<details><summary>Source coverage and scores</summary>
    <p>Each count covers ten calendar days. Queued items arrived after the model cutoff and wait for a later session.</p>
    <div class="scroll"><table class="metrics"><thead><tr><th>Symbol</th><th>{group['forum']}</th>
    <th>Telegram</th><th>Exa</th><th>Queued</th><th>Forum tone</th><th>Telegram tone</th><th>News tone</th>
    </tr></thead><tbody>{''.join(lines)}</tbody></table></div></details>"""


def section(market, group):
    rows = group["rows"]
    maximum = max(1, max(r["mentions"] for r in rows))
    plots = "".join(detail(r, group["checks"], i) for i,r in enumerate(rows))
    table = "".join(ranking_row(r,i,maximum) for i,r in enumerate(rows))
    warnings = "".join(f'<p class="alert">{r["ticker"]} · {esc(" / ".join(r["issues"]))}</p>'
                       for r in rows if r["issues"])
    return f"""
    <section id="{market}">
    <h2 class="fallback">{NAMES[market]} · {market}</h2>
    <div class="panels" aria-live="polite">{plots}</div>
    <div class="block">
      <div class="blocktitle"><h2>Stock rankings</h2><div class="key">
      <span><i></i>{group['forum']}</span><span><i></i>Telegram</span></div></div>
      <div class="scroll">
      <table class="rankings"><thead><tr><th>#</th><th>Company</th>
      <th aria-sort="descending"><button data-sort="posts">Social posts <span>↓</span></button></th>
      <th><button data-sort="score">Sentiment <span>↕</span></button></th><th>Close</th>
      <th>Next close</th><th><button data-sort="move">Direction <span>↕</span></button></th>
      <th>Support</th><th>Resistance</th></tr></thead>
      <tbody>{table}</tbody></table></div>
      <div class="fine">Select a company to change the chart. Social posts exclude news. Sentiment ranges from −1 to +1.
      Prices in {group['currency']}. Position field set to none for research.</div>
      {warnings}
    </div>
    <div class="block"><h2>Walk-forward results</h2>{validation(group)}{sources(group)}</div>
    </section>"""


def render(report):
    demo = report["mode"] == "demo"
    tag = "Synthetic demo" if demo else ("Archive replay" if report.get("execution") == "replay" else "Provider data")
    stamp = utc(report["asof"]).strftime("%d %b %Y · %H:%M UTC")
    note = ("All prices, posts and scores are fictional. Results only demonstrate how the pipeline works."
            if demo else "Coverage depends on available posts and provider limits. Review source counts before interpreting results.")
    clock = ("Publication-time replay. Later edits and retrieval bias can affect results."
             if report["clock"] == "published" else "Text enters the model when first collected. Price history can be revised.")
    tabs = "".join(f'<button data-market="{k}" aria-pressed="{str(i==0).lower()}">{v}</button>'
                   for i,(k,v) in enumerate(NAMES.items()))
    parts = "".join(section(k,v) for k,v in report["markets"].items())
    warnings = "".join(f'<p class="alert">{esc(w)}</p>' for w in report["warnings"])
    ledger = report.get("ledger", [])
    graded = [e for e in ledger if e["status"] == "scored"]
    score = f' · {fmean(e["correct"] for e in graded):.1%} direction hit rate' if graded else ""
    forward = (f'<p class="alert">Saved calls · {len(graded)} scored out of {len(ledger)}{score}. '
               'See forward.csv for each outcome.</p>' if ledger else "")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Eastmark | {tag} | Equity sentiment</title><style>{(HERE/'report.css').read_text('utf-8')}</style></head>
    <body><header><div class="wrap mast">
    <div class="brand"><svg width="34" height="28" viewBox="0 0 34 28" aria-hidden="true">
    <path fill="#007a66" d="M0 25 5 12H12L7 25ZM10 25 18 3H25L17 25Z"/>
    <path fill="#ee8953" d="M20 25 26 9H33L27 25Z"/></svg>Eastmark</div>
    <div class="tag">{tag}</div><time>{stamp}</time></div></header>
    <main class="wrap"><div class="headline"><div><div class="kicker">ASIA EQUITIES &nbsp; / &nbsp; 10-DAY WINDOW</div>
    <h1>Sentiment monitor</h1></div><nav aria-label="Choose exchange">{tabs}</nav></div>
    <div class="notice">{note}</div>{warnings}{forward}{parts}
    <footer><b>Method</b> &nbsp; Each exchange has its own ridge regression for the next observed close.
    Model inputs use the interval between consecutive 09:00 UTC snapshots. The ten-day score averages
    each available source’s mean. Support and resistance use the low and high over 20 sessions.
    MAE is mean absolute error. RMSE is root mean squared error. One basis point is 0.01% of the prior close.
    {clock} For research only.</footer></main>
    <script>{(HERE/'report.js').read_text('utf-8')}</script></body></html>"""
