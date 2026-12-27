"""Report which signals actually arrived. A day with no matches isn't proof of inactivity."""
from collections import defaultdict
from .universe import DAY, STOCKS, MARKETS, iso, utc
from .normalize import dedupe


def audit(snapshot, clock):
    asof = utc(snapshot["asof"])
    groups = defaultdict(list)
    for post in dedupe(snapshot["posts"]):
        published = utc(post["published"])
        if asof-10*DAY < published <= asof and (clock == "published" or utc(post["seen"]) <= asof):
            groups[post["ticker"],post["source"]].append(post)
    out = []
    for stock in STOCKS:
        for source in (MARKETS[stock.market][0], "Telegram", "Exa"):
            rows = groups[stock.ticker,source]
            times = [r["published"] for r in rows]
            # Ten rolling 24-hour buckets anchored at the query time.
            days = {(asof-utc(t)).days for t in times}
            filled = {k+"_present": sum(r.get(k) is not None for r in rows)
                      for k in ("likes","reposts","views","followers","channel_subscribers","reactions")}
            out.append(dict(market=stock.market, ticker=stock.ticker, source=source,
                       requested_from=iso(asof-10*DAY), requested_until=iso(asof),
                       items=len(times), days_with_items=len(days), oldest=min(times,default=None),
                       newest=max(times,default=None), matched_lexicon=sum(bool(r["terms"]) for r in rows),
                       **filled))
    return out
