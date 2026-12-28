"""Offline Korean coverage study. Does not replace the two-social-source model."""
from pathlib import Path
from math import log1p
from html import escape
import json

from evaluate_archive import table
from sentiment.features import make_rows, sentiment_stats
from sentiment.model import forecasts, summary, training_set
from sentiment.normalize import dedupe
from sentiment.universe import DAY, utc, UNIVERSE
from sentiment.export import csv_file, CHECK


def study(snapshot):
    history, latest = make_rows(snapshot)
    events = [(utc(p["published"]), p) for p in dedupe(snapshot['posts'])
              if p['ticker'].endswith('.KS')]
    eligible = []
    for r in history + latest:
        if r['market'] != 'KRX':
            continue
        end = utc(r['cutoff'])
        if end - 10*DAY < utc(snapshot['since']):
            continue
        window = [p for t,p in events if p['ticker']==r['ticker'] and end-10*DAY < t <= end]
        counts = sentiment_stats(window, 'Naver')
        if not counts['telegram_posts'] or not counts['news']:
            continue
        if any(x in r.get('issues',[]) for x in ('Recent split','Stale price')):
            continue
        # A fixed feature set across all dates. Naver is counted for coverage only.
        r['features'].update(forum_score=0., forum_log_count=0.,
           telegram_score=counts['telegram_score'], news_score=counts['news_score'],
           telegram_log_count=log1p(counts['telegram_posts']), news_log_count=log1p(counts['news']))
        r['window'] = counts
        eligible.append(r)
    past = [r for r in eligible if 'target_date' in r]
    checks, pending = [], []
    for date in sorted({r['date'] for r in eligible}):
        train = training_set(past,date)
        if len({r['date'] for r in train}) < 10 or len(train)<30:
            continue
        batch = [r for r in eligible if r['date']==date]
        for r,out in zip(batch,forecasts(train,batch),strict=True):
            out.update(market='KRX', has_text=True, telegram=r['window']['telegram_posts'],
                       news=r['window']['news'], naver=r['window']['forum_posts'],
                       support=r['support'], resistance=r['resistance'])
            if 'actual' in r:
                out.update(actual=r['actual'],target_date=r['target_date'],
                           error=out['predicted']-r['actual'],
                           actual_direction='Up' if r['target']>0 else 'Down' if r['target']<0 else 'Flat')
                checks.append(out)
            else:
                pending.append(out)
    return checks, sorted(pending,key=lambda r:-r['telegram'])


def render(snapshot, folder):
    checks, latest = study(snapshot)
    folder.mkdir(exist_ok=True,parents=True)
    fields = CHECK+['telegram','news','naver','support','resistance']
    for key, rows in [('checks',checks),('estimates',latest)]:
        csv_file(folder/('KRX-'+key+'.csv'), rows, fields, snapshot['mode'])
    m = summary(checks)
    scores = []
    for label,k in [('Unchanged close','unchanged'),('Price only','price_only'),('Price + Telegram + Exa','predicted')]:
        if m[k]:
            s=m[k]
            scores.append([label,f"{s['mae_bps']/100:.2f}%",f"{s['accuracy']:.1%}",f"{s['rmse']:,.0f}"])
    rows = [[UNIVERSE[r['ticker']].name,r['origin'],f"{r['close']:,.0f}",f"{r['predicted']:,.0f}",
             r['direction'],r['telegram'],r['news'],r['naver']] for r in latest]
    coverage = sum(r['naver']>0 for r in checks)
    page = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
    <title>Eastmark · Korean equities</title><style>
    body{{background:#111;color:#f3f1ee;font:16px/1.55 system-ui;margin:auto;padding:5vw;max-width:1080px}}
    h1{{font-size:clamp(36px,6vw,74px);letter-spacing:-.055em;line-height:1.05;margin:30px 0}}
    h2{{margin:42px 0 10px}}small,th,b{{color:#ffad82}}p{{color:#c7c7c7;max-width:82ch}}
    div{{overflow:auto}}table{{width:100%;border-collapse:collapse;background:#1d1d1d;font-variant-numeric:tabular-nums}}
    td,th{{padding:13px;text-align:right;white-space:nowrap;border-bottom:1px solid #383838}}
    td:first-child,th:first-child{{text-align:left}}aside{{border-left:3px solid #ffad82;padding-left:16px}}
    </style><body><small>EASTMARK / KRX / {escape(snapshot['mode'].upper())} ARCHIVE · {escape(snapshot['asof'][:10])}</small>
    <h1>Korean equities</h1><aside><b>Historical replay · partial coverage</b><br>
    Telegram is the only social input. Exa supplies news. Naver appeared in {coverage} of {len(checks)} test windows and is excluded from this model.</aside>
    <h2>{m['folds']} test dates · {m['n']} stock observations</h2>
    {table(['Model','Mean absolute error','Direction correct','RMSE (KRW)'], scores)}
    <p>Error is measured relative to the origin close. A flat prediction counts as correct only for a flat outcome.
    All models use the same eligible observations. Overlapping ten-day windows share data.</p>
    <h2>Next session after each dated close</h2>
    <p>These estimates use archived prices in KRW. They may refer to a session that has already passed.
    Counts cover the ten days through 09:00 UTC on each origin date.</p>
    {table(['Company','Origin','Close','Estimate','Direction','Telegram','Exa','Naver'],rows)}
    <h2>How the test works</h2><p>Each refit uses at least ten prior dates and 30 settled observations.
    Ridge regression combines price features with mean tone and log counts for both required inputs.
    Only stock dates with Telegram and Exa coverage qualify. Historical publication time assumes immediate access.
    Later posts cannot enter an earlier window. No forecasts here were issued in advance.</p></body></html>"""
    (folder/'KRX.html').write_text(page,encoding='utf-8')
    print(m['folds'],'dates,',len(checks),'checks,',len(latest),'historical estimates')
    print(*scores,sep='\n')
    print((folder/'KRX.html').resolve())


if __name__ == '__main__':
    paths=sorted(Path('private/backfill').glob('*/archive.json'))
    if not paths:
        raise SystemExit('No saved backfill archive.')
    render(json.loads(paths[-1].read_text(encoding='utf-8')),Path('output/backfill'))
