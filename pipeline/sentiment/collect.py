"""Explicit, bounded Apify + Exa ingestion. No network in demo or replay."""
from collections import Counter
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode

from .universe import UTC, DAY, STOCKS, UNIVERSE, iso, utc
from .normalize import bars_from_rows, normalize, dedupe

ACTORS = {
    "Prices": "kestrel/yahoo-finance-price-history",
    "LIHKG": "claude_code_reviewer/lihkg-scraper-en",
    "Naver": "hgservices/naver-stock-discussion-scraper",
    "Telegram": "rel8ble/telegram-channel-scraper",
}
BASE = "https://api.apify.com/v2"
BUDGETS = {"Prices": 0.5, "LIHKG": 1.5, "Naver": 2.0, "Telegram": 0.65}


def load_env(path=Path(".env")):
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, _, value = line.strip().partition("=")
            if key in ("APIFY_TOKEN", "EXA_API_KEY", "KR_CHANNELS", "HK_CHANNELS"):
                os.environ.setdefault(key, value.strip().strip("\"'"))


def channels():
    raw = os.getenv("HK_CHANNELS", "StockIntelligence") + "," + os.getenv("KR_CHANNELS", "moneythemestock")
    names = list(dict.fromkeys(x.strip().lstrip("@") for x in raw.split(",")))
    if not all(re.fullmatch("[A-Za-z0-9_]{4,32}", x) for x in names):
        raise ValueError("Provide comma-separated public channel names in .env")
    return names


def plan(asof):
    since = asof - 10 * DAY
    hk = [s for s in STOCKS if s.market == "HKEX"]
    kr = [s for s in STOCKS if s.market == "KRX"]
    inputs = {
        "Prices": {"tickers": list(UNIVERSE), "interval": "1d", "range": "6mo",
                   "maxRowsPerTicker": 130},
        "LIHKG": {"mode": "search", "keywords": [term for s in hk for term in
                   [s.local, s.name.split()[0], s.ticker, s.code, "$" + s.code]],
                  "maxItems": 25, "order": "desc_create_time", "dateFrom": "11d",
                  "aiLabels": False},
        "Naver": {"stocks": [s.code for s in kr], "maxResults": 350,
                  "dateFrom": (since + timedelta(hours=9)).date().isoformat()},
        "Telegram": {"channels": channels(), "includeChannelInfo": True,
                     "maxPostsPerChannel": 1000, "onlyPostsNewerThan": "11 days"},
    }
    news = {s.ticker: {"query": f"Recent financial news about {s.name} {s.local} {s.ticker} shares",
                      "type": "auto", "category": "news", "numResults": 10,
                      "startPublishedDate": iso(since), "endPublishedDate": iso(asof),
                      "contents": {"highlights": True}} for s in STOCKS}
    return {"actors": ACTORS, "apify_inputs": inputs, "maxTotalChargeUsd": BUDGETS,
            "exa_inputs": news, "since": iso(since), "asof": iso(asof)}


def request(url, headers, body=None):
    payload = None if body is None else json.dumps(body).encode()
    req = Request(url, data=payload, headers={"Content-Type": "application/json", **headers})
    try:
        with urlopen(req, timeout=80) as response:
            return json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"Provider returned HTTP {exc.code}. Check access, schema and billing.") from None
    except (URLError, OSError, ValueError):
        raise RuntimeError("Provider unavailable or malformed reply. Check provider run history before retrying.") from None


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    tmp.replace(path)


def actor(name, body, token, folder):
    headers = {"Authorization": "Bearer " + token}
    slug = ACTORS[name].replace("/", "~")
    query = urlencode({"waitForFinish": 30, "timeout": 600, "maxTotalChargeUsd": BUDGETS[name]})
    run = request(f"{BASE}/actors/{slug}/runs?{query}", headers, body)["data"]
    rid = run["id"]
    write_json(folder / f"{name}-run.json", {"id": rid, "actor": ACTORS[name]})
    print(f"  {name} - run {rid}", flush=True)
    deadline = time.monotonic() + 660
    while run["status"] in ("READY", "RUNNING", "TIMING-OUT", "ABORTING"):
        if time.monotonic() > deadline:
            raise RuntimeError(f"{name} still pending. Inspect run {rid} before retrying.")
        run = request(f"{BASE}/actor-runs/{rid}?waitForFinish=45", headers)["data"]
    if run["status"] != "SUCCEEDED":
        raise RuntimeError(f"{name} returned {run['status']}. Check Apify run {rid}.")
    dataset = run["defaultDatasetId"]
    data = []
    while True:
        args = urlencode({"offset": len(data), "limit": 500, "format": "json"})
        rows = request(f"{BASE}/datasets/{dataset}/items?{args}", headers)
        if not isinstance(rows, list):
            raise RuntimeError(f"Unexpected dataset for {name}.")
        data.extend(rows)
        if len(rows) < 500:
            break
    write_json(folder / f"{name}-run.json", {"id": rid, "actor": ACTORS[name],
                                           "build": run.get("buildId"), "status": run["status"],
                                           "rows": len(data), "dataset": dataset})
    return data


def collect(asof, store):
    if not all(os.getenv(k) for k in ("APIFY_TOKEN", "EXA_API_KEY")):
        raise ValueError("Set APIFY_TOKEN and EXA_API_KEY in the local .env file before running live.")
    spec = plan(asof)
    folder = store / "runs" / asof.strftime("%Y%m%dT%H%M%S%fZ")
    path = store / "archive.json"
    previous = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if previous and previous.get("mode") != "live":
        raise ValueError("Live archive cannot contain demonstration data.")
    write_json(folder / "requests.json", spec)
    posts, diagnostics, warnings = [], {}, []
    for name, body in spec["apify_inputs"].items():
        rows = actor(name, body, os.environ["APIFY_TOKEN"], folder)
        if name == "Prices":
            bars, skipped = bars_from_rows(rows, asof)
            clean = bars
            missing = set(UNIVERSE) - {b["ticker"] for b in bars}
            if missing:
                raise RuntimeError("Missing valid prices for " + ", ".join(sorted(missing)))
        else:
            clean, skipped = normalize(name, rows, utc(spec["since"]), asof, datetime.now(UTC))
            if not clean:
                warnings.append(f"{name} produced no usable matches for this window.")
            if name == "Naver":
                counts = Counter(str(r.get("stockCode")) for r in rows if r.get("type") == "post")
                capped = [code for code,n in counts.items() if n >= body["maxResults"]]
                if capped:
                    warnings.append(f"Naver hit its per-stock limit on {len(capped)} boards. Earlier posts may be missing.")
            if name == "Telegram":
                counts = Counter(r.get("channel") for r in rows if r.get("type") == "post")
                if any(n >= body["maxPostsPerChannel"] for n in counts.values()):
                    warnings.append("A Telegram channel reached its post limit. Check coverage.csv.")
            if name == "LIHKG" and any(n >= body["maxItems"] for n in
                                        Counter(r.get("source_query") for r in rows if r.get("source_query")).values()):
                warnings.append("A LIHKG query reached its thread limit. Earlier threads may be missing.")
            posts.extend(clean)
        diagnostics[name] = {"rows": len(rows), "accepted_before_dedupe": len(clean), "skipped": skipped}
        write_json(folder / f"{name}.json", clean)
    for symbol, query in spec["exa_inputs"].items():
        label = "Exa/" + symbol
        rows = request("https://api.exa.ai/search", {"x-api-key": os.environ["EXA_API_KEY"]}, query)["results"]
        news, skipped = normalize(label, rows, utc(spec["since"]), asof, datetime.now(UTC))
        posts.extend(news)
        diagnostics[label] = {"rows": len(rows), "accepted_before_dedupe": len(news), "skipped": skipped}
        write_json(folder / f"Exa-{symbol}.json", news)
    if not any(p["source"] == "Exa" for p in posts):
        warnings.append("Exa returned no usable news in the latest run.")
    archive = dedupe(previous.get("posts", []) + posts)
    # Keep the first closed-bar vintage for each date. Do not rewrite earlier outcomes.
    prices = {(b["ticker"], b["date"]): b for b in bars}
    prices.update({(b["ticker"], b["date"]): b for b in previous.get("bars", [])})
    snapshot = dict(mode="live", asof=iso(asof), since=previous.get("since", spec["since"]),
                    posts=archive, bars=list(prices.values()), diagnostics=diagnostics,
                    actors=ACTORS, warnings=warnings)
    write_json(folder / "diagnostics.json", diagnostics)
    write_json(path, snapshot)
    return snapshot
