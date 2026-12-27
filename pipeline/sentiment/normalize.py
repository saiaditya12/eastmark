"""Map public provider records to a small, auditable schema without usernames."""
from collections import Counter
from datetime import timedelta
import html
import math
import re

from .universe import UNIVERSE, MARKETS, STOCKS, iso, utc, cutoff
from .lexicon import score


def clean(*parts):
    raw = " ".join(str(p) for p in parts if p)
    return " ".join(html.unescape(re.sub("<[^>]*>", " ", raw)).split())


def count(value):
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = int(str(value).replace(",", ""))
        return number if number >= 0 else None
    except ValueError:
        return None


def event(stock, source, uid, text, when, observed, url="", **metrics):
    value, hits = score(re.sub(r"https?://\S+", "", text))
    return dict(ticker=stock.ticker, source=source, id=str(uid), text=text,
                published=iso(when), seen=iso(observed), url=url or "",
                score=value, terms=hits,
                **{k: count(metrics.get(k)) for k in
                   ("likes", "views", "reposts", "followers", "channel_subscribers", "reactions")})


def decode(row, source, subscribers):
    """Return candidate symbols and post fields. Use stock-specific boards directly."""
    metrics = dict(likes=row.get("likes"), views=row.get("views"),
                   reposts=row.get("reposts", row.get("forwards")),
                   followers=row.get("authorFollowers", row.get("followersCount")))
    url = row.get("url", "")
    if source == "LIHKG":
        body = row.get("own_text")
        text = clean(row.get("title"), row.get("content") if body is None else body)
        when = row.get("created_at")
        url = row.get("thread_url") or url
        uid = row.get("reply_id") or row.get("thread_id") or url
        metrics["likes"] = row.get("like_count")
        stocks = [s for s in STOCKS if s.market == "HKEX" and s.matches(text)]
    elif source == "Naver":
        if row.get("type") != "post" or row.get("postType") == "itemNewsPrice":
            return None
        text = clean(row.get("title"), row.get("text"))
        when, uid = row.get("writtenAt"), row.get("postId") or url
        code = str(row.get("stockCode", "")).zfill(6)
        stocks = [UNIVERSE[code + ".KS"]]
    elif source == "Telegram":
        if row.get("type") != "post" or row.get("edited"):
            return None
        text = clean(row.get("text"))
        when = row.get("date") or row.get("timestamp")
        channel = (row.get("channel") or "").lower().lstrip("@")
        uid = url or (f"{channel}/{row['postId']}" if row.get("postId") else None)
        metrics["channel_subscribers"] = subscribers.get(channel)
        metrics["reactions"] = row.get("reactionsTotal")
        # An aggregate reaction is not necessarily a like.
        if metrics["likes"] is None and row.get("reactions"):
            metrics["likes"] = sum(count(r.get("count")) or 0 for r in row["reactions"]
                                   if r.get("emoji") in ("👍", "❤", "❤️"))
        stocks = [s for s in STOCKS if s.matches(text)]
    elif source.startswith("Exa/"):
        s = UNIVERSE[source.split("/")[1]]
        text = clean(row.get("title"), *(row.get("highlights") or [])[:2])
        stocks = [s] if s.matches(text) else []
        when, uid = row.get("publishedDate"), url.split("#")[0]
        if when and len(when) == 10:
            when += "T23:59:59.999999Z"
        elif when and utc(when).time().isoformat() == "00:00:00":
            # Midnight is often an estimated date without an actual time.
            when = utc(when) + timedelta(hours=23, minutes=59, seconds=59, microseconds=999999)
    else:
        raise ValueError("Unrecognized source")
    if not when or not text or not uid:
        raise ValueError("Missing time, identifier or text")
    return stocks, uid, text, utc(when), url, metrics


def normalize(source, records, since, until, observed):
    subs = {(r.get("username") or "").lower().lstrip("@"): r.get("subscribers")
            for r in records if r.get("type") == "channel"}
    posts, reasons = [], Counter()
    for row in records:
        try:
            fields = decode(row, source, subs)
            if fields is None:
                reasons["metadata_or_excluded"] += 1
                continue
            stocks, uid, text, when, url, metrics = fields
            if not since < when <= until:
                reasons["out_of_window"] += 1
            elif not stocks:
                reasons["unmatched"] += 1
            else:
                for stock in stocks:
                    posts.append(event(stock, source.split("/")[0], uid, text,
                                       when, observed, url, **metrics))
        except (ValueError, TypeError, KeyError, OverflowError, AttributeError):
            reasons["invalid"] += 1
    return posts, dict(reasons)


def dedupe(posts):
    # Keep the earliest retrieved text for an ID, even when an edited copy arrives.
    by_id = {}
    for p in sorted(posts, key=lambda e: e["seen"]):
        by_id.setdefault((p["ticker"], p["source"], p["id"]), p)
    return sorted(by_id.values(), key=lambda p: (p["published"], p["ticker"], p["id"]))


def bars_from_rows(records, asof):
    bars, rejected = {}, Counter()
    for row in records:
        try:
            sym, day = row["ticker"], row["date"]
            if cutoff(day) > asof:
                rejected["not_closed"] += 1
                continue
            if row.get("currency") != MARKETS[UNIVERSE[sym].market][1]:
                raise ValueError("Wrong currency")
            nums = {k: float(row[k]) for k in ("open", "low", "high", "close", "volume")}
            if not all(math.isfinite(v) for v in nums.values()) or nums["volume"] < 0:
                raise ValueError("Invalid bar")
            if nums["low"] <= 0 or not all(nums["low"] <= nums[k] <= nums["high"]
                                            for k in ("open", "close")):
                raise ValueError("Inconsistent OHLC")
            bars[sym, day] = dict(ticker=sym, date=day, **nums,
                                  split=bool(row.get("split_ratio")))
        except (ValueError, KeyError, TypeError, OverflowError):
            rejected["invalid_bar"] += 1
    return list(bars.values()), dict(rejected)
