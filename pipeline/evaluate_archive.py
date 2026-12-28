"""Offline expanding-window comparison for archives with short text histories."""
from pathlib import Path
import json
from html import escape

import numpy as np
from sklearn.linear_model import Ridge
from sentiment.features import make_rows, PRICE, TEXT
from sentiment.model import fit_predict, training_set, direction, evaluate, ALPHA
from sentiment.export import csv_file
from sentiment.universe import MARKETS, DAY, iso, cutoff, utc

FIELDS = ['market','ticker','origin','target_date','last_label','train_n','text_train_n',
          'sources','close','price_only','adjusted','actual','actual_direction']


def signals(row):
    return [row['features'][k] for k in TEXT]


def compare(snapshot, clock='published'):
    # The long window is for price features only. Retain original text boundaries.
    bars = snapshot['bars']
    start = min(cutoff(b['date']) for b in bars) - DAY
    history, _ = make_rows(dict(snapshot, since=iso(start), posts=[]), clock)
    short, current = make_rows(snapshot, clock)
    text = {(r['ticker'], r['date']): r for r in short + current
            if r['daily']['mentions'] or r['daily']['news']}
    checks, estimates = [], []
    for market, (forum, _) in MARKETS.items():
        past = [r for r in history if r['market'] == market]
        recent = [r for r in current if r['market'] == market
                  and not any(issue in ('Stale price', 'Recent split') for issue in r['issues'])]
        errors = []
        for day in sorted({r['date'] for r in past + recent}):
            train = training_set(past, day)
            if len({r['date'] for r in train}) < 20:
                continue
            batch = [r for r in past + recent if r['date'] == day]
            base = fit_predict(train, batch, PRICE)
            # Errors come from earlier out-of-sample predictions, never in-sample fits.
            known = [(x,y) for end,x,y in errors if end <= day]
            correction = None
            if known:
                x, y = zip(*known)
                correction = Ridge(alpha=ALPHA, fit_intercept=False).fit(x, y)
            for r, ret in zip(batch, base, strict=True):
                row = text.get((r['ticker'], day))
                names = [name for name,key in zip((forum,'Telegram','Exa'),
                         ('forum_posts','telegram_posts','news')) if row and row['daily'][key]]
                close = r['close']
                adjusted = None
                if row and correction is not None:
                    adjusted = close*(1+ret+float(correction.predict([signals(row)])[0]))
                out = dict(market=market, ticker=r['ticker'], origin=day, close=close,
                           last_label=max(t['target_date'] for t in train), train_n=len(train),
                           text_train_n=len(known), sources=' + '.join(names),
                           price_only=close*(1+ret), adjusted=adjusted)
                if 'actual' in r:
                    checks.append(dict(out, target_date=r['target_date'], actual=r['actual'],
                                       actual_direction=direction(r['target'])))
                    if row:
                        errors.append((r['target_date'], signals(row), r['target']-ret))
                else:
                    estimates.append(out)
    return checks, estimates


def display(value):
    return '—' if value is None else f'{value:,.2f}'


def table(headers, rows):
    head = ''.join(f'<th>{escape(h)}</th>' for h in headers)
    body = ''.join('<tr>'+''.join(f'<td>{escape(str(v))}</td>' for v in row)+'</tr>' for row in rows)
    return f'<div><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def build(snapshot, folder, clock='published'):
    checks, estimates = compare(snapshot, clock)
    folder.mkdir(exist_ok=True, parents=True)
    for name, rows in [('benchmark',checks),('estimates',estimates)]:
        csv_file(folder/(name+'.csv'), rows, FIELDS, snapshot['mode'])
    content = ['''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
    <title>Eastmark | Forecast audit</title><style>
    body{background:#121212;color:#faf6ee;font:16px/1.55 system-ui;max-width:1080px;margin:auto;padding:5vw}
    h1{font-size:clamp(36px,6vw,70px);letter-spacing:-.05em;line-height:1}h2{margin:2em 0 .5em}
    small,th,b{color:#ffac79}p{color:#c5c5c5;max-width:78ch}div{overflow:auto}table{width:100%;
    border-collapse:collapse;background:#191919;font-variant-numeric:tabular-nums}
    td,th{text-align:right;white-space:nowrap;padding:12px;border-bottom:1px solid #333}
    td:first-child,th:first-child{text-align:left}</style>''',
    f'<small>EASTMARK / {escape(snapshot["mode"].upper())} / {escape(snapshot["asof"])} / {escape(clock)}</small>',
    '<h1>Did sentiment help?</h1><p>Separate exploratory model. A price model trains on at least 20 previous dates. '
    'A second ridge regression learns to correct its past errors from available daily tone and post counts. '
    'It can use fewer sources than the main dashboard. Only compare models within the same sample.</p>',
    '<p>Publication time assumes immediate availability. Historical results are retrospective. '
    'Fewer than 20 test dates give very little evidence. Multiple tickers on one date share market conditions.</p>']
    for market in MARKETS:
        full = [r for r in checks if r['market']==market]
        paired = [r for r in full if r['adjusted'] is not None]
        scores = []
        for label, sample, keys in [('Price history', full, ['close','price_only']),
                                    ('Matched text', paired, ['close','price_only','adjusted'])]:
            if not sample:
                continue
            dates = len({r['origin'] for r in sample})
            for key in keys:
                score = evaluate(sample,key)
                name = {'close':'Unchanged','price_only':'Prices','adjusted':'Prices + available text'}[key]
                scores.append([label,name,dates,len(sample),display(score['mae_bps']),
                               display(score['rmse']),f"{score['accuracy']:.1%}"])
        content.append(f'<h2>{market} · {MARKETS[market][1]}</h2>')
        content.append(table(['Sample','Model','Dates','Rows','MAE (bp)','RMSE','Direction'], scores))
        if paired:
            diff = evaluate(paired,'price_only')['mae_bps']-evaluate(paired,'adjusted')['mae_bps']
            note = f'Adding text changed mean absolute error by {-diff:+.2f} bp. Lower is better.'
        else:
            note = 'No eligible text comparisons yet.'
        print(market, len(full), 'price checks,', len(paired), 'paired checks.', note)
        dual = sum('Telegram' in r['sources'] and MARKETS[market][0] in r['sources'] for r in paired)
        content.append(f'<p>{note} Both social sources appeared together in {dual} of {len(paired)} matched rows.</p>')
        output = []
        for r in estimates:
            if r['market'] != market:
                continue
            old = (utc(snapshot['asof'])-cutoff(r['origin'])).days >= 3
            output.append([r['ticker'],r['origin']+(' • older close' if old else ''),display(r['close']),
                           display(r['price_only']), display(r['adjusted']), r['sources'] or '—'])
        content.append(table(['Ticker','Origin','Close','Prices only','With text','Text at origin'],output))
    content.append('<p>Estimates refer to the session after the displayed origin. Older closes may already '
                   'have been superseded. A dash means unavailable. Only sources observed by the cutoff are listed. '
                   'One basis point is 0.01% of the origin close. RMSE is in local currency.</p>')
    page = folder/'audit.html'
    page.write_text(''.join(content),encoding='utf-8')
    print('Open',page.resolve())


if __name__ == '__main__':
    data = json.loads(Path('private/archive.json').read_text(encoding='utf-8'))
    build(data, Path('output/replay/published'))
