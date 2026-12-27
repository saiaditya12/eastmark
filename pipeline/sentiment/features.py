"""Build end-of-session features without reading future social activity or prices."""
from collections import defaultdict
from bisect import bisect_left, bisect_right
from statistics import fmean, pstdev
from math import log1p

from .universe import MARKETS, STOCKS, DAY, utc, cutoff, iso
from .normalize import dedupe

PRICE = ["return_1", "return_5", "volatility_10", "range_1", "relative_volume"]
TEXT = ["forum_score", "telegram_score", "news_score",
        "forum_log_count", "telegram_log_count", "news_log_count"]
FULL = PRICE + TEXT


def mean_or_none(values):
    return fmean(values) if values else None


def sentiment_stats(posts, forum):
    groups = [[p["score"] for p in posts if p["source"] == s] for s in (forum, "Telegram", "Exa")]
    scores = [mean_or_none(g) for g in groups]
    counts = [len(g) for g in groups]
    return dict(forum_posts=counts[0], telegram_posts=counts[1], news=counts[2],
                mentions=counts[0] + counts[1], social_score=mean_or_none(groups[0] + groups[1]),
                news_score=scores[2], sentiment=mean_or_none([v for v in scores if v is not None]),
                forum_score=scores[0], telegram_score=scores[1],
                positive=sum(p["score"] > 0 for p in posts),
                negative=sum(p["score"] < 0 for p in posts),
                neutral=sum(p["score"] == 0 for p in posts))


def make_rows(snapshot, clock="published"):
    if clock not in ("published", "seen"):
        raise ValueError("Choose published or seen for the availability clock.")
    asof = utc(snapshot["asof"])
    start = utc(snapshot["since"])
    events = defaultdict(list)
    for p in dedupe(snapshot["posts"]):
        when = utc(p["published"])
        known = max(when, utc(p["seen"])) if clock == "seen" else when
        if start < when <= known <= asof:
            events[p["ticker"]].append((known, p))
    grouped = defaultdict(dict)
    for b in snapshot["bars"]:
        if cutoff(b["date"]) <= asof:
            grouped[b["ticker"]][b["date"]] = b
    market_dates = {m: sorted({d for s in STOCKS if s.market == m for d in grouped[s.ticker]})
                    for m in MARKETS}
    history, latest = [], []
    for stock in STOCKS:
        sym, market = stock.ticker, stock.market
        forum, currency = MARKETS[market]
        days = market_dates[market]
        ordered = [grouped[sym][day] for day in sorted(grouped[sym])]
        if len(ordered) < 20:
            raise ValueError(f"{sym} needs at least 20 completed bars.")
        times = [cutoff(b["date"]) for b in ordered]
        # Exclude historical days without an archived observation window.
        # A record after a cutoff joins the next observed session, weekends included.
        buckets = defaultdict(list)
        for known, post in events[sym]:
            pos = bisect_left(times, known)
            if pos < len(times):
                buckets[pos].append(post)
        for i in range(19, len(ordered)):
            bar, cut = ordered[i], times[i]
            if cut <= start and i != len(ordered)-1:
                continue
            recent = ordered[i-19:i+1]
            closes = [b["close"] for b in recent]
            last = closes[-1]
            vol = fmean(b["volume"] for b in recent)
            price = [last/closes[-2]-1, last/closes[-6]-1,
                     pstdev(closes[k]/closes[k-1]-1 for k in range(10,20)),
                     (bar["high"]-bar["low"])/last, bar["volume"]/vol if vol else 0.]
            daily = sentiment_stats(buckets[i], forum)
            tone = [daily[k] or 0. for k in TEXT[:3]]
            volume = [log1p(daily[k]) for k in ("forum_posts","telegram_posts","news")]
            feat = dict(zip(FULL, price + tone + volume, strict=True))
            base = dict(ticker=sym, market=market, date=bar["date"], cutoff=iso(cut), close=last,
                        features=feat, daily=daily, support=min(b["low"] for b in recent),
                        resistance=max(b["high"] for b in recent))
            idx = bisect_right(days, bar["date"])
            split = any(b.get("split") for b in recent)
            if i < len(ordered)-1:
                nxt = ordered[i+1]
                if split or nxt.get("split") or nxt["date"] != days[idx]:
                    continue
                if times[i-1] < start or (times[i+1]-cut).days > 8 or (cut-times[i-1]).days > 8:
                    continue
                history.append(dict(**base, target_date=nxt["date"], actual=nxt["close"],
                                    target=nxt["close"]/last-1))
            else:
                # Show ten calendar days ending at the run snapshot, separately
                # from the narrower model interval, which ends at the cutoff.
                window = [p for known, p in events[sym] if asof-10*DAY < utc(p["published"]) <= asof]
                stats = sentiment_stats(window, forum)
                eligible = [p for known,p in events[sym] if cut-10*DAY < utc(p["published"]) <= known <= cut]
                coverage = {p["source"] for p in eligible}
                missing = [s for s in (forum, "Telegram", "Exa") if s not in coverage]
                issues = []
                if idx != len(days) or (asof-cut).days > 6:
                    issues.append("Stale price")
                if split:
                    issues.append("Recent split")
                if missing:
                    issues.append("Missing before cutoff: " + ", ".join(missing))
                latest.append(dict(**base, **stats, name=stock.name, currency=currency,
                                   local=stock.local, forum=forum, issues=issues, position="None",
                                   trail=closes, trail_dates=[b["date"] for b in recent], pending_posts=sum(known > cut for known,p in events[sym])))
    return history, latest
