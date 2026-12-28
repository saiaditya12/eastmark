"""Extend one saved snapshot for retrospective research. No ledger or live archive writes."""
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from sentiment.collect import ACTORS, BASE, BUDGETS, actor, load_env, plan, request, write_json
from sentiment.normalize import normalize, dedupe
from sentiment.universe import DAY, UTC, iso, utc


def preflight(name, token):
    headers = {"Authorization": "Bearer " + token}
    usage = request(BASE + "/users/me/limits", headers)["data"]
    limit = min(5.0, float(usage["limits"]["maxMonthlyUsageUsd"]))
    remaining = limit - float(usage["current"]["monthlyUsageUsd"])
    if not remaining >= BUDGETS[name] + 0.10:
        raise RuntimeError("Insufficient room below the $5 usage ceiling.")
    slug = ACTORS[name].replace("/", "~")
    info = request(BASE + "/actors/" + slug, headers)["data"]
    now = datetime.now(UTC)
    active = [p for p in info["pricingInfos"] if utc(p["startedAt"]) <= now
              and (not p.get("endedAt") or now < utc(p["endedAt"]))]
    if not active or max(active, key=lambda p: utc(p["startedAt"]))["pricingModel"] != "PAY_PER_EVENT":
        raise RuntimeError("Cannot verify per-event cost cap.")


def cached(folder, key, fetch):
    result = folder / (key + ".json")
    if result.exists():
        return json.loads(result.read_text(encoding="utf-8"))
    # Never automatically repeat a potentially billed submission after a timeout.
    marker = folder / (key + ".started")
    try:
        marker.touch(exist_ok=False)
    except FileExistsError:
        raise RuntimeError("Incomplete prior request. Check provider history before retrying.") from None
    rows = fetch()
    write_json(result, rows)
    return rows


def extend(snapshot, folder):
    if snapshot["mode"] != "live":
        raise ValueError("A live archive is required.")
    end = utc(snapshot["asof"])
    start = end - 60*DAY
    until = min(utc(snapshot["since"]), end - 10*DAY)
    if until <= start:
        raise ValueError("Archive already spans 60 days. Inspect coverage before buying more.")
    folder.mkdir(parents=True, exist_ok=True)
    spec = plan(end)
    posts = list(snapshot["posts"])
    notes = list(snapshot["warnings"])
    notes.append("Retrospective backfill. Publication times assume immediate access. Older social coverage may be incomplete. Prices and forecast origins are unchanged.")
    def warn(message):
        print(message, flush=True)
        notes.append(message)

    def social(name):
        token = os.environ["APIFY_TOKEN"]
        preflight(name, token)
        body = dict(spec["apify_inputs"][name])
        if name == "Telegram":
            body.update(onlyPostsNewerThan=start.date().isoformat(), maxPostsPerChannel=1500)
        else:
            body.update(dateFrom=f"{(datetime.now(UTC)-start).days+1}d", maxItems=50)
        raw = actor(name, body, token, folder)
        return normalize(name, raw, start, until, datetime.now(UTC))[0]

    for name in ("Telegram", "LIHKG"):
        try:
            rows = cached(folder, name, lambda: social(name))
            print(name, len(rows), "older matches before deduplication", flush=True)
            posts.extend(rows)
        except (RuntimeError, KeyError, ValueError, TypeError) as exc:
            warn(f"{name} skipped: {exc}" if isinstance(exc, RuntimeError) else f"{name} skipped: check account access and actor metadata.")

    # At most five earlier ten-day windows per symbol. Stop on the first provider error.
    try:
        right = until
        while right > start:
            left = max(start, right - 10*DAY)
            for symbol, query in spec["exa_inputs"].items():
                def news():
                    body = dict(query, startPublishedDate=iso(left), endPublishedDate=iso(right))
                    data = request("https://api.exa.ai/search", {"x-api-key": os.environ["EXA_API_KEY"]}, body)
                    return normalize("Exa/"+symbol, data["results"], left, right, datetime.now(UTC))[0]
                posts.extend(cached(folder, f"news-{symbol}-{left.date()}", news))
            print("News through", right.date(), flush=True)
            right = left
    except (RuntimeError, KeyError, ValueError, TypeError):
        warn("News backfill incomplete. Check provider history and local cache.")
    merged = dedupe(posts)
    older = [p for p in merged if start < utc(p["published"]) <= until]
    if not older:
        raise RuntimeError("No older records found. Live archive unchanged.")
    print(len(older), "unique older ticker records.")
    output = dict(snapshot, posts=merged, warnings=notes, since=iso(start))
    write_json(folder/"archive.json", output)
    return output


def main():
    load_env()
    snap = json.loads(Path("private/archive.json").read_text(encoding="utf-8"))
    folder = Path("private/backfill") / utc(snap["asof"]).strftime("%Y%m%dT%H%M%S%fZ")
    if not (folder/"archive.json").exists():
        print("Apify requested caps $0.65 Telegram + $1.50 LIHKG. Up to 50 Exa searches.", flush=True)
        extend(snap, folder)
    else:
        print("Reusing saved backfill offline.")
    return subprocess.call([sys.executable, "main.py", "replay", "--store", str(folder),
                            "--out", "output/backfill"])


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        sys.exit(f"Stopped: {exc}")
