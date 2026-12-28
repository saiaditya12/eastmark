"""Retrospective, zero-intercept tone model with explicit source coverage."""
from pathlib import Path
import argparse
import json
from statistics import fmean
from sklearn.linear_model import Ridge
from evaluate_archive import table
from sentiment.features import make_rows
from sentiment.export import csv_file, CHECK
from sentiment.model import ALPHA, PRICE, fit_predict, training_set, direction, summary
from sentiment.normalize import dedupe
from sentiment.universe import DAY, utc, MARKETS
from sentiment.research import compare


def rows_for(snapshot, ten_day=False):
    history, latest = make_rows(snapshot)
    groups = {}
    for post in dedupe(snapshot['posts']):
        groups.setdefault(post['ticker'], []).append((utc(post['published']),post))
    result = []
    for r in history + latest:
        if any(i in ('Stale price','Recent split') for i in r.get('issues',[])):
            continue
        end = utc(r['cutoff'])
        if ten_day or r['market']=='KRX':
            if end-10*DAY < utc(snapshot['since']):
                continue
            sources = ('Naver','Blind','Telegram','Exa') if r['market']=='KRX' else ('LIHKG','Telegram','Exa')
            posts = [p for t,p in groups.get(r['ticker'],[]) if end-10*DAY<t<=end]
            scores = [[p['score'] for p in posts if p['source']==k] for k in sources]
            if not scores[-1] or not scores[-2]:
                continue
            r['x'] = [fmean(v) if v else 0. for v in scores]
            r['sources'] = [k for k,v in zip(sources,scores) if v]
        else:
            d = r['daily']
            r['x'] = [d[k] or 0. for k in ('forum_score','telegram_score','news_score')]
            r['sources'] = [name for name,n in zip(('LIHKG','Telegram','Exa'),
                            (d['forum_posts'],d['telegram_posts'],d['news'])) if n]
        result.append(r)
    return result


def run_study(snapshot, ten_day=False):
    rows = rows_for(snapshot, ten_day)
    checks, estimates = [], []
    for market in MARKETS:
        pool = [r for r in rows if r['market']==market]
        active = {r['date'] for r in pool if r['sources']}
        past = [r for r in pool if 'target' in r and r['date'] in active]
        days, minimum = (3,12) if market=='HKEX' else (10,30)
        for day in sorted({r['date'] for r in pool}):
            train = training_set(past,day)
            if len(train)<minimum or len({r['date'] for r in train})<days:
                continue
            if market=='HKEX' and not {'Telegram','LIHKG','Exa'}.issubset(
                    {src for r in train for src in r['sources']}):
                continue
            batch = [r for r in pool if r['date']==day and ('target' not in r or day in active)]
            if not batch:
                continue
            model = Ridge(alpha=ALPHA,fit_intercept=False).fit([r['x'] for r in train],
                                                               [r['target'] for r in train])
            returns = model.predict([r['x'] for r in batch])
            for r,ret,base in zip(batch,returns,fit_predict(train,batch,PRICE),strict=True):
                c = r['close']
                sources = set(r['sources'])
                out = dict(market=market, ticker=r['ticker'], origin=day, close=c,
                           predicted=c*(1+ret), price_only=c*(1+base), unchanged=c,
                           last_label=max(t['target_date'] for t in train), train_n=len(train),
                           has_text=bool(sources), sources=' + '.join(r['sources']),
                           dual=len(sources-{'Exa'})>=2, change=float(ret),direction=direction(ret))
                if 'actual' in r:
                    checks.append(dict(out,target_date=r['target_date'],actual=r['actual'],
                                       actual_direction=direction(r['target']),error=out['predicted']-r['actual']))
                else:
                    estimates.append(out)
    return checks, estimates


def report(snapshot, folder, ten_day=False):
    checks, estimates = run_study(snapshot, ten_day)
    folder.mkdir(parents=True,exist_ok=True)
    for name,rows in [('checks',checks),('estimates',estimates)]:
        csv_file(folder/(name+'.csv'),rows,CHECK+['sources','dual'],snapshot['mode'])
    page = ['''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
    <title>Eastmark | Sentiment audit</title><style>
    body{background:#111;color:#f6f3ec;font:16px/1.55 system-ui;max-width:1050px;margin:auto;padding:5vw}
    h1{font-size:clamp(36px,6vw,68px);letter-spacing:-.05em;line-height:1.04}h2{margin-top:2em}
    small,th,b{color:#ffa675}p{color:#ccc;max-width:80ch}div{overflow:auto}table{width:100%;
    border-collapse:collapse;background:#1c1c1c;font-variant-numeric:tabular-nums}
    td,th{text-align:right;white-space:nowrap;padding:12px;border-bottom:1px solid #333}
    td:first-child,th:first-child{text-align:left}</style>
    <small>EASTMARK / RETROSPECTIVE RESEARCH</small><h1>Does tone improve price error?</h1>
    <p>Each market uses identical stock dates for all three forecasts. Error is the mean absolute miss
    divided by the origin close, shown in basis points. Lower is better. One basis point is 0.01%.
    This model was developed after inspecting the archive. A fresh prospective test is still needed.</p>''']
    for market in MARKETS:
        full = [r for r in checks if r['market']==market]
        dual = [r for r in full if r['dual']]
        page.append(f'<h2>{market} · {len(dual)} of {len(full)} rows with two social sources</h2>')
        print(market,len(full),'checks,',len(dual),'with two social sources')
        forum = MARKETS[market][0]
        if any(forum in row['sources'] for row in full) and not any(
                p['source']==forum and p['score'] for p in snapshot['posts']):
            note = f'{forum} appears in the archive but every tone score is zero. It contributes no signal.'
            print(note)
            page.append('<p>'+note+'</p>')
        output = []
        for name, group in [('All eligible',full),('Two social sources',dual)]:
            if not group:
                continue
            m = summary(group)
            for key,label in [('unchanged','Unchanged'),('price_only','Prices'),('predicted','Tone')]:
                st=m[key]
                output.append([name,label,m['folds'],m['n'],f"{st['mae_bps']:.2f}",f"{st['accuracy']:.1%}"])
                print(*output[-1])
        page.append(table(['Sample','Model','Dates','Rows','Error (bp)','Direction'],output))
        if full:
            ci=compare(full,'unchanged')['interval']
            if ci:
                page.append(f'<p>95% block bootstrap interval for the average daily improvement over unchanged close: {ci[0]:+.2f} to {ci[1]:+.2f} bp.</p>')
            else:
                page.append('<p>Fewer than 20 test dates. Too little history for the interval estimate.</p>')
        page.append(table(['Source','Test rows with input','Distinct stocks'],
            [[s,sum(s in r['sources'] for r in full),len({r['ticker'] for r in full if s in r['sources']})]
             for s in (['LIHKG','Telegram','Exa'] if market=='HKEX' else ['Naver','Blind','Telegram','Exa'])]))
    page.append('''<h2>Reading the test</h2><p>Ridge regression with penalty 25 and no intercept learns next-session returns
    from mean tone per source. Missing and neutral tone both contribute zero. Counts measure coverage only.
    Hong Kong uses the session window. Korea uses overlapping ten-day windows with Telegram and news.
    Exa news never counts as social. Public forum pages found through search count by their original platform.
    Publication times assume immediate availability. An unchanged prediction is directionally correct only on a flat close.
    Test rows can share a date. Repeated windows can include the same post.</p>''')
    if ten_day:
        page[-1] = page[-1].replace("Hong Kong uses the session window. Korea uses", "Both exchanges use")
        page.insert(1, '<b>Rolling ten-day windows for both exchanges</b>')
    (folder/'results.html').write_text(''.join(page),encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--forums',action='store_true',help='Use Exa credits to look up public forum posts')
    parser.add_argument('--ten-day',action='store_true',help='Use trailing ten-day windows on both exchanges')
    args=parser.parse_args()
    paths=sorted(Path('private/backfill').glob('*/archive.json'))
    if not paths:
        raise SystemExit('Missing local backfill archive.')
    data=json.loads(paths[-1].read_text(encoding='utf-8'))
    out=Path('output/ten-day' if args.ten_day else 'output/tone')
    report(data,out,args.ten_day)
    if args.forums:
        from forums import enrich
        expanded=enrich(data,paths[-1].parent/'forums')
        report(expanded,out/'forums',args.ten_day)
