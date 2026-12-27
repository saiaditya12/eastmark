"""Save the first live estimate per session and grade it on a later run."""
import json
from .collect import write_json
from .universe import cutoff, iso, utc, UNIVERSE, DAY
from .model import direction


def update(path, report, snapshot, issued):
    if snapshot["mode"] != "live":
        raise ValueError("Only live results can enter the forecast ledger.")
    log = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    prices = {(b["ticker"], b["date"]): b for b in snapshot["bars"] if cutoff(b["date"]) <= issued}
    dates = {m: sorted({d for sym, d in prices if UNIVERSE[sym].market == m})
             for m in report["markets"]}
    keys = {(r["ticker"], r["origin"]) for r in log}
    for entry in log:
        if entry["status"] != "pending":
            continue
        symbol = entry["ticker"]
        market = UNIVERSE[symbol].market
        target = next((d for d in dates[market] if d > entry["origin"]), None)
        if not target:
            continue
        entry["target_date"] = target
        bar = prices.get((symbol, target))
        if (not bar or bar.get("split") or cutoff(target) <= utc(entry["issued"])
                or (cutoff(target)-cutoff(entry["origin"])).days > 8):
            entry["status"] = "unscorable"
            continue
        actual = bar["close"]
        entry.update(status="scored", actual=actual, error=entry["predicted"]-actual,
                     correct=direction(actual-entry["close"]) == entry["direction"])
    for group in report["markets"].values():
        for r in group["rows"]:
            if r["predicted"] is None or (r["ticker"], r["date"]) in keys:
                continue
            # Only save calls made on the origin day after the snapshot, before
            # midnight UTC. Intraday reruns the following day are never backdated.
            cut = cutoff(r["date"])
            if not cut <= issued < cut.replace(hour=0) + DAY:
                continue
            log.append(dict(ticker=r["ticker"], origin=r["date"], issued=iso(issued),
                            close=r["close"], predicted=r["predicted"], direction=r["direction"],
                            status="pending", target_date=None, actual=None, error=None, correct=None))
    write_json(path, log)
    return log
