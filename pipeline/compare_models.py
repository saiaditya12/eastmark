"""Offline model comparison on the full model's saved walk-forward rows."""
import argparse
import csv
from pathlib import Path
from scipy.optimize import nnls
import numpy as np

from sentiment.model import evaluate, fit_predict, training_set
from sentiment.features import FULL, PRICE, TEXT

KEYS = ('unchanged', 'price_only', 'predicted', 'quarter_text', 'adaptive')


def weights(history, day):
    # Fit nonnegative return weights on settled, earlier dates only.
    known = [r for r in history if r['origin'] < day and r['target_date'] <= day]
    if len({r['origin'] for r in known}) < 10:
        return 0., 0.
    x = np.array([[r[k]/r['close']-1 for k in ('price_only','predicted')] for r in known])
    y = np.array([r['actual']/r['close']-1 for r in known])
    w, _ = nnls(x, y)
    if w.sum() > 1:  # constrained solution on the edge between the two forecasts
        delta = x[:,1]-x[:,0]
        share = np.clip(delta @ (y-x[:,0]) / (delta @ delta), 0, 1) if delta.any() else 0.
        return 1-share, share
    return tuple(w)


def compare(rows):
    output = []
    for market in sorted({r['market'] for r in rows}):
        group = [r for r in rows if r['market'] == market]
        if len({r['mode'] for r in group}) != 1:
            raise ValueError('Mixed data modes')
        for day in sorted({r['origin'] for r in group}):
            p, s = weights(group, day)
            for r in group:
                if r['origin'] != day:
                    continue
                c = r['close']
                output.append(dict(r, price_weight=p, full_weight=s,
                                   quarter_text=.75*r['price_only']+.25*r['predicted'],
                                   adaptive=c+p*(r['price_only']-c)+s*(r['predicted']-c)))
    return output


def ablations(folder, results):
    """Exclude each source in turn. Reproduce original predictions before comparison."""
    with (folder/'features.csv').open(encoding='utf-8-sig', newline='') as file:
        features = [dict(market=r['market'], date=r['cutoff'][:10], target_date=r['target_date'],
                         ticker=r['ticker'], target=float(r['target']),
                         features={k:float(r[k]) for k in FULL}) for r in csv.DictReader(file) if r['target']]
    active = {(r['market'],r['date']) for r in features if any(r['features'][k] for k in TEXT[3:])}
    keys = {'no_'+src:[k for k in FULL if not k.startswith(src+'_')] for src in ('forum','telegram','news')}
    for market, day in sorted({(r['market'],r['origin']) for r in results}):
        group = [r for r in features if r['market']==market and (market,r['date']) in active]
        train = training_set(group,day)
        subset = [r for r in results if r['origin']==day and r['market']==market]
        lookup = {r['ticker']:r for r in group if r['date']==day}
        batch = [lookup[r['ticker']] for r in subset]
        for name, cols in dict(predicted=FULL, price_only=PRICE, **keys).items():
            for r, change in zip(subset,fit_predict(train,batch,cols),strict=True):
                value = r['close']*(1+change)
                if name in ('predicted','price_only'):
                    if not np.isclose(value,r[name],rtol=1e-8,atol=1e-8):
                        raise ValueError('Cannot reproduce saved forecasts. Check input files.')
                else:
                    r[name] = value
    return tuple(keys)


def main(folder):
    with (folder/'validation.csv').open(encoding='utf-8-sig', newline='') as file:
        rows = list(csv.DictReader(file))
    for r in rows:
        for k in ('close','price_only','predicted','unchanged','actual'):
            r[k] = float(r[k])
        if not r['last_label'] <= r['origin'] < r['target_date']:
            raise ValueError('Invalid label date')
    results = compare(rows)
    if not results:
        raise SystemExit('No full-model validation rows.')
    extra = ablations(folder,results)
    with (folder/'comparison.csv').open('w', encoding='utf-8-sig', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    for market in sorted({r['market'] for r in results}):
        data = [r for r in results if r['market']==market]
        dates = sorted({r['origin'] for r in data})
        n = len(dates)//3
        for title, sample in [('All',data), ('Last third',[r for r in data if n and r['origin']>=dates[-n]])]:
            if not sample:
                continue
            print(market, data[0]['mode'], title, sample[0]['origin'], 'to', sample[-1]['origin'], len(sample), 'rows')
            print('Model           MAE (bp)  Direction   RMSE   Flat forecasts')
            for key in KEYS + extra:
                stat = evaluate(sample,key)
                flat = sum(r[key]==r['close'] for r in sample)
                print(f"{key:15} {stat['mae_bps']:8.2f} {stat['accuracy']:9.1%} {stat['rmse']:8.2f} {flat:5}")
    print('Retrospective comparison only. Flat forecasts count as correct only for flat outcomes.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', nargs='?', type=Path, default=Path('output/backfill'))
    main(parser.parse_args().folder)
