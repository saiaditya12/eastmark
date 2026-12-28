"""Optional public forum discovery. Only dated original-platform links qualify."""
import os
import re
from datetime import datetime
from urllib.parse import urlsplit, unquote
from backfill import cached
from sentiment.collect import load_env, request, write_json
from sentiment.normalize import clean, dedupe, event
from sentiment.universe import DAY, UTC, STOCKS, iso, utc


def parse(row, stock, left, right, seen):
    url = urlsplit(row.get('url') or '')
    if url.scheme != 'https' or url.username or url.password:
        return None
    if stock.market=='KRX':
        if url.netloc not in ('teamblind.com','www.teamblind.com'):
            return None
        link = re.fullmatch(r'/kr/post/([^/]+)/?', url.path)
        source='Blind'
    else:
        if url.netloc not in ('lihkg.com','www.lihkg.com'):
            return None
        link = re.fullmatch(r'/thread/([0-9]+)(?:/[0-9]+)?/?',url.path)
        source='LIHKG'
    if not link or not row.get('publishedDate'):
        return None
    raw=row['publishedDate']
    stamp=utc(raw+'T00:00:00Z' if len(raw)==10 else raw)
    if stamp.time().isoformat()=='00:00:00':
        stamp+=DAY-datetime.resolution
    if not left<stamp<=right:
        return None
    title=clean(row.get('title'))
    # Avoid undated replies, engagement updates and search snippets from later dates.
    if not stock.matches(title):
        return None
    if source=='Blind' and not re.search(r'주식|주가|매수|매도|투자|종목|상승|하락|급등|급락',title):
        return None
    uid=unquote(link.group(1))
    return event(stock,source,uid,title,stamp,seen,url._replace(query='',fragment='').geturl())


def enrich(snapshot, folder):
    load_env()
    folder.mkdir(parents=True,exist_ok=True)
    end=utc(snapshot['asof'])
    start=max(utc(snapshot['since']),end-60*DAY)
    found=[]
    # One recent and one older query per stock. A rerun only reads completed requests.
    for stock in STOCKS:
        kr=stock.market=='KRX'
        for idx,(left,right) in enumerate(((max(start,end-10*DAY),end),(start,end-10*DAY))):
            if left>=right:
                continue
            def lookup():
                body=dict(query=stock.local+(' 주식 주가 투자' if kr else ' 港股 股價 '+stock.code),
                          includeDomains=['teamblind.com' if kr else 'lihkg.com'],
                          type='auto',numResults=10,startPublishedDate=iso(left),endPublishedDate=iso(right))
                results=request('https://api.exa.ai/search',{'x-api-key':os.environ['EXA_API_KEY']},body)
                rows=[]
                for item in results['results']:
                    try:
                        p=parse(item,stock,left,right,datetime.now(UTC))
                    except (ValueError,TypeError,OverflowError):
                        continue
                    if p:
                        rows.append(p)
                return rows
            key=f'{stock.ticker}-{idx}'
            if not os.getenv('EXA_API_KEY') and not (folder/(key+'.json')).exists():
                raise SystemExit('Missing EXA_API_KEY in pipeline/.env')
            try:
                found.extend(cached(folder,key,lookup))
            except RuntimeError as exc:
                print('Skipped',key,exc)
                if 'Incomplete prior' not in str(exc):
                    print('Stopping further searches.')
                    return merge(snapshot,found,folder)
    return merge(snapshot,found,folder)


def merge(snapshot,found,folder):
    originals=dedupe(snapshot['posts'])
    links={(p['ticker'],p.get('url','').split('?')[0].rstrip('/')) for p in originals}
    for p in originals:
        if p['source']=='LIHKG':
            match=re.search(r'/thread/(\d+)',p.get('url',''))
            if match:
                links.add((p['ticker'],'thread/'+match.group(1)))
    incoming=[p for p in found if (p['ticker'],p['url'].rstrip('/')) not in links
              and (p['source']!='LIHKG' or (p['ticker'],'thread/'+p['id']) not in links)]
    posts=dedupe(originals+incoming)
    print(len(posts)-len(originals),'additional forum records. See results for cutoff eligibility.')
    write_json(folder/'evidence.json',incoming)
    return dict(snapshot,posts=posts)
