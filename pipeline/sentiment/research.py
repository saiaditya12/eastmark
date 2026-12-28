"""Paired historical evaluation, separate from predictions recorded before outcomes."""
from collections import defaultdict
from statistics import fmean
import numpy as np


def compare(checks, reference):
    if not checks:
        return None
    by_date = defaultdict(list)
    for c in checks:
        if not c["last_label"] <= c["origin"] < c["target_date"]:
            raise ValueError("Invalid validation chronology")
        gain = abs(c[reference]-c["actual"]) - abs(c["predicted"]-c["actual"])
        by_date[c["origin"]].append(10000*gain/c["close"])
    # Give each date equal weight. Keep all companies on a date together.
    d = np.array([fmean(by_date[t]) for t in sorted(by_date)])
    n = len(d)
    out = dict(gain_bps=float(d.mean()), dates=n, wins=int((d>0).sum()), interval=None)
    if n >= 20:
        # Circular moving blocks preserve some short range serial dependence.
        rng = np.random.default_rng(2026)
        starts = rng.integers(0,n,(2000,(n+4)//5))
        ids = ((starts[:,:,None]+np.arange(5))%n).reshape(2000,-1)[:,:n]
        out["interval"] = np.quantile(d[ids].mean(axis=1),[.025,.975]).tolist()
    return out


def annotate(report):
    for market,g in report["markets"].items():
        g["paired"] = {k: compare(g["checks"],k) for k in ("price_only","unchanged")}
        tickers = {r["ticker"] for r in g["rows"]}
        log = [v for v in report.get("ledger",[]) if v["ticker"] in tickers]
        scored = [v for v in log if v["status"]=="scored"]
        g["forward"] = dict(issued=len(log), scored=len(scored),
            pending=sum(v["status"]=="pending" for v in log),
            unscorable=sum(v["status"]=="unscorable" for v in log),
            mae=fmean(abs(v["error"]) for v in scored) if scored else None,
            accuracy=fmean(v["correct"] for v in scored) if scored else None)
