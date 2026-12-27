"""Run with the supplied Eastmark Python package available on PYTHONPATH.

Only the deterministic, fictional demo is exported. Never substitute a private archive.
"""
from pathlib import Path
import json
from math import isclose
from statistics import fmean
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

from sentiment.demo import generate, PHRASES
from sentiment.universe import DAY, utc, cutoff
from sentiment.model import training_set, ALPHA
from sentiment.features import FULL, make_rows

BASE = Path(__file__).resolve().parent
report = json.loads((BASE/'data.json').read_text())
snap = generate()
assert snap['mode'] == report['mode'] == 'demo'
assert snap['asof'] == report['asof']
history, _ = make_rows(snap)
start = utc(snap['asof']) - 10*DAY

def check(a,b):
    assert isclose(a,b,abs_tol=1e-9), (a,b)

# One phrase per topic per source in this fixture. Use the text itself to
# map the topic, independently of any model score or the next price direction.
topics = ['weakness', 'calendar', 'growth']
evidence = {}
for market, group in report['markets'].items():
    for row in group['rows']:
        sym = row['ticker']
        bars = sorted((b for b in snap['bars'] if b['ticker']==sym and b['date']<=row['date']),
                      key=lambda b:b['date'])[-20:]
        check(bars[-1]['close'],row['close'])
        check(min(b['low'] for b in bars),row['support'])
        check(max(b['high'] for b in bars),row['resistance'])
        articles = []
        for p in snap['posts']:
            if p['ticker']!=sym or not start<utc(p['published'])<=utc(snap['asof']):
                continue
            assert not p['url'] and p['id'].startswith('sample/')
            q = {k:p[k] for k in ('source','published','text','terms','score','likes','views','reposts')}
            phrase = p['text'].split(' · ',1)[1]
            q['topic']=topics[PHRASES[p['source']].index(phrase)]
            q['modelInput']=cutoff(bars[-2]['date'])<utc(p['published'])<=utc(row['cutoff'])
            articles.append(q)
        articles.sort(key=lambda p:p['published'],reverse=True)
        for source, key, field in [(row['forum'],'forum_posts','forum_score'),('Telegram','telegram_posts','telegram_score'),('Exa','news','news_score')]:
            records = [p for p in articles if p['source']==source]
            assert len(records)==row[key]
            check(fmean(p['score'] for p in records),row[field])
            daily = [p for p in records if p['modelInput']]
            assert len(daily)==row['daily'][key]
            if daily:
                check(fmean(p['score'] for p in daily), row['daily'][field])

        # Decompose exactly the same standardized ridge regression as model.py.
        pool = [h for h in history if h['market']==market]
        active = {h['date'] for h in pool if h['daily']['mentions']+h['daily']['news']}
        train = training_set([h for h in pool if h['date'] in active],row['date'])
        assert len(train)==row['train_n']
        scale=StandardScaler()
        def matrix(rs):
            return np.array([[h['features'][k] for k in FULL] for h in rs])
        model=Ridge(alpha=ALPHA).fit(scale.fit_transform(matrix(train)),[h['target'] for h in train])
        effect=dict(zip(FULL, (scale.transform(matrix([row]))[0]*model.coef_).tolist()))
        effect['intercept']=float(model.intercept_)
        check(sum(effect.values()),row['change'])
        evidence[sym]={'items':articles,'bars':bars,'effect':effect}
        print(sym,len(articles),max(FULL,key=lambda k:abs(effect[k])),sum(effect.values()))
(BASE/'evidence.json').write_text(json.dumps(evidence,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
