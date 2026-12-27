"""Repeatable fictional market, generated locally. No scraped content or quotes."""
from datetime import date, timedelta
import random

from .universe import DAY, STOCKS, MARKETS, cutoff, iso
from .normalize import event

END = date(2026, 12, 18)
STARTS = [452, 127, 81, 105, 38, 74300, 198000, 233000, 102000, 356000]
PHRASES = {
    "LIHKG": ("前景看淡，盈利下滑，風險增加", "今日公布業績", "看好增長，表現強勁"),
    "Naver": ("수요 감소 실적 부진 우려", "실적 발표 일정", "호실적 기대감 성장"),
    "Telegram": ("weak demand and bearish outlook", "results due next week", "strong growth and recovery"),
    "Exa": ("demand falls as losses rise", "board releases calendar", "earnings beat estimates"),
}


def generate():
    rng = random.Random(223)
    dates = [END - i * DAY for i in reversed(range(144)) if (END - i * DAY).weekday() < 5]
    bars, posts = [], []
    for slot, stock in enumerate(STOCKS):
        close, previous_tone = STARTS[slot], 0
        board, currency = MARKETS[stock.market]
        precision = 2 if currency == "HKD" else 0
        for day in dates:
            cut = cutoff(day.isoformat())
            # A weak, deliberately planted lagged effect plus substantial independent noise.
            op = round(close * (1 + rng.gauss(0, .002)), precision)
            close = round(op * (1 + previous_tone * .005 + rng.gauss(0, .013)), precision)
            high = round(max(op, close) * (1 + rng.uniform(.001, .016)), precision)
            low = round(min(op, close) * (1 - rng.uniform(.001, .016)), precision)
            bars.append(dict(ticker=stock.ticker, date=day.isoformat(), open=op, close=close,
                             low=low, high=high, volume=rng.randint(1, 40) * 100000, split=False))
            tone = rng.uniform(-1, 1)
            previous_tone = tone
            for source in [board, "Telegram", "Exa"]:
                n = rng.randint(0, 2) if source == "Exa" else rng.randint(1, 4 + slot % 5)
                for j in range(n):
                    v = tone + rng.gauss(0, .8)
                    phrase = PHRASES[source][0 if v < -.35 else 2 if v > .35 else 1]
                    when = cut - timedelta(minutes=rng.randrange(20, 1400))
                    metrics = {} if source == "Exa" else dict(likes=rng.randrange(70),
                                views=rng.randrange(3000), reposts=rng.randrange(20))
                    uid = f"sample/{stock.ticker}/{day}/{source}/{j}"
                    text = (stock.local if source == board else stock.name) + " · " + phrase
                    posts.append(event(stock, source, uid, text, when, when + timedelta(minutes=5), **metrics))
    return dict(asof=iso(cutoff(END.isoformat())), since=iso(cutoff(dates[0].isoformat()) - DAY),
                mode="demo", bars=bars, posts=posts, warnings=[], diagnostics={}, actors={})
