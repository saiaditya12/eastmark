"""Next observed close, evaluated by expanding-window refits within each market."""
from math import sqrt
from statistics import fmean
from collections import Counter
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .features import PRICE, FULL, make_rows
from .coverage import audit
from .universe import MARKETS

ALPHA = 25.0
MIN_DATES = 3
MIN_ROWS = 12


def direction(delta):
    return "Up" if delta > 0 else "Down" if delta < 0 else "Flat"


def training_set(history, origin):
    # Label at the close of origin is already known at our 09:00 UTC snapshot.
    return [r for r in history if r["date"] < origin and r["target_date"] <= origin]


def enough(train):
    return (len(train) >= MIN_ROWS and len({r["date"] for r in train}) >= MIN_DATES
            and all(any(r["daily"][k] for r in train)
                    for k in ("forum_posts", "telegram_posts", "news")))


def fit_predict(train, test, keys, explain=False):
    def matrix(rows):
        return np.array([[r["features"][k] for k in keys] for r in rows], dtype=float)
    estimator = make_pipeline(StandardScaler(), Ridge(alpha=ALPHA))
    estimator.fit(matrix(train), [r["target"] for r in train])
    x = matrix(test)
    preds = estimator.predict(x)
    if explain:
        scale, ridge = estimator.steps[0][1], estimator.steps[1][1]
        effects = scale.transform(x) * ridge.coef_
        parts = [dict(base=float(ridge.intercept_), prices=float(v[:5].sum()),
                      forum=float(v[5]+v[8]), telegram=float(v[6]+v[9]),
                      news=float(v[7]+v[10])) for v in effects]
        return preds.tolist(), parts
    return [float(pred) for pred in preds]


def forecasts(train, rows):
    returns, parts = fit_predict(train, rows, FULL, explain=True)
    control = fit_predict(train, rows, PRICE)
    last_label = max(r["target_date"] for r in train)
    for row, ret, ref, effect in zip(rows, returns, control, parts, strict=True):
        close = row["close"]
        yield dict(ticker=row["ticker"], origin=row["date"], last_label=last_label, train_n=len(train),
                   close=close, change=ret, predicted=close*(1+ret), direction=direction(ret),
                   price_only=close*(1+ref), unchanged=close, attribution=effect)


def walk_forward(history):
    """A fold is an entire market date, never a random row."""
    results = []
    for origin in sorted({r["date"] for r in history}):
        train = training_set(history, origin)
        if not enough(train):
            continue
        test = [r for r in history if r["date"] == origin]
        for r, out in zip(test, forecasts(train, test), strict=True):
            out.update(target_date=r["target_date"], actual=r["actual"],
                       actual_direction=direction(r["target"]),
                       error=out["predicted"] - r["actual"],
                       has_text=bool(r["daily"]["mentions"] + r["daily"]["news"]))
            results.append(out)
    return results


def evaluate(rows, key):
    if not rows:
        return None
    errors = [r[key] - r["actual"] for r in rows]
    return dict(mae=fmean(abs(e) for e in errors),
                rmse=sqrt(fmean(e*e for e in errors)),
                mae_bps=fmean(abs(e)/r["close"]*10000 for r,e in zip(rows, errors)),
                accuracy=fmean(direction(r[key]-r["close"]) == r["actual_direction"] for r in rows))


def summary(rows):
    return dict(n=len(rows), folds=len({r["origin"] for r in rows}),
                with_text=sum(r["has_text"] for r in rows),
                **{key: evaluate(rows, key) for key in ("predicted", "price_only", "unchanged")})


def run(snapshot, clock="published"):
    history, latest = make_rows(snapshot, clock)
    markets, warnings = {}, list(snapshot["warnings"])
    for market, (forum, currency) in MARKETS.items():
        past = [r for r in history if r["market"] == market]
        # Avoid treating unobserved stretches between archive runs as a
        # continuous stream of neutral days for the entire exchange.
        active_dates = {r["date"] for r in past if r["daily"]["mentions"] + r["daily"]["news"]}
        past = [r for r in past if r["date"] in active_dates]
        current = [r for r in latest if r["market"] == market]
        checked = walk_forward(past)
        metrics = summary(checked)
        if metrics["folds"] < 20:
            warnings.append(f"{market}: only {metrics['folds']} test dates. Treat estimates as exploratory.")
        for r in current:
            train = training_set(past, r["date"])
            if not enough(train):
                r["issues"].append("Insufficient source history for training")
            r.update(predicted=None, change=None, price_only=None, direction="Pending",
                     train_n=len(train), last_label=None)
            if not r["issues"]:
                r.update(next(forecasts(train, [r])))
            r["validation"] = summary([v for v in checked if v["ticker"] == r["ticker"]])
        current.sort(key=lambda r: (-r["mentions"], -(r["sentiment"] or 0), r["ticker"]))
        markets[market] = dict(currency=currency, forum=forum, rows=current,
                               metrics=metrics, checks=checked, trainable_rows=len(past))
    return dict(mode=snapshot["mode"], asof=snapshot["asof"], clock=clock,
                markets=markets, warnings=warnings, coverage=audit(snapshot, clock), source_rows=dict(Counter(
                p["source"] for p in snapshot["posts"])), actors=snapshot["actors"],
                diagnostics=snapshot["diagnostics"]), history + latest
