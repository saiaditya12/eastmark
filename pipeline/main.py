"""Run from the project root. Default mode is entirely offline."""
import argparse
import os
from datetime import datetime
import json
from pathlib import Path

from sentiment.universe import UTC
from sentiment.collect import collect, plan, load_env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", nargs="?", default="demo", choices=("demo", "plan", "live", "replay", "doctor"))
    parser.add_argument("--clock", choices=("published", "seen"), default="published")
    parser.add_argument("--out", type=Path, help="Separate output directory for this run")
    parser.add_argument("--store", type=Path, default=Path("private"), help="Local live archive")
    args = parser.parse_args()
    now = datetime.now(UTC)
    if args.mode in ("plan", "live", "doctor"):
        load_env()
    if args.mode == "doctor":
        from sentiment.dashboard import DIST
        spec = plan(now)
        ready = True
        for name in ("APIFY_TOKEN", "EXA_API_KEY"):
            present = bool(os.getenv(name, "").strip())
            print(name, "present" if present else "missing")
            ready &= present
        for name in ("research.js", "style.css", "landing.css", "research.css", "font.woff2"):
            if not (DIST/name).is_file():
                ready = False
                print("Missing asset", name)
        print("Planned actor limits USD", round(sum(spec["maxTotalChargeUsd"].values()),2))
        print("Exa searches", len(spec["exa_inputs"]))
        print("Offline check only. Authentication and billing have not been tested.")
        if not ready:
            raise SystemExit(1)
        return
    if args.mode == "plan":
        print(json.dumps(plan(now), indent=2, ensure_ascii=True))
        return
    from sentiment.model import run
    from sentiment.export import save
    from sentiment.demo import generate
    from sentiment.ledger import update
    out = args.out or Path("output") / args.mode / args.clock
    if args.mode == "demo":
        snapshot = generate()
    elif args.mode == "live":
        print("Live run uses Apify and Exa credits. The plan command is offline.")
        snapshot = collect(now, args.store)
    else:
        path = args.store / "archive.json"
        if not path.is_file():
            parser.error("No archive yet. Run demo, or configure live credentials first.")
        snapshot = json.loads(path.read_text(encoding="utf-8"))
    report, rows = run(snapshot, args.clock)
    report["execution"] = args.mode
    ledger = args.store / f"ledger-{args.clock}.json"
    if args.mode == "live":
        report["ledger"] = update(ledger, report, snapshot, datetime.now(UTC))
    elif args.mode == "replay" and ledger.exists():
        report["ledger"] = json.loads(ledger.read_text(encoding="utf-8"))
    from sentiment.research import annotate
    from sentiment.dashboard import render_dashboard
    if args.mode in ("live", "replay"):
        from evaluate_archive import build
        print("Exploratory price and partial-text comparisons")
        build(snapshot, out, args.clock)
        report["warnings"].append("See audit.html alongside this dashboard for separate price and partial-text tests. These do not validate the full model.")
        print("Full sentiment model")
    annotate(report)
    save(out, report, rows)
    render_dashboard(out, report, snapshot)
    print("DEMO - all data is synthetic." if args.mode == "demo" else "Source: saved provider data.")
    for market, group in report["markets"].items():
        n = sum(row["predicted"] is not None for row in group["rows"])
        print(f"{market}: {n}/5 estimates, {group['metrics']['folds']} walk-forward dates")
        for r in group["rows"]:
            if r["issues"]:
                print(" ", r["ticker"], ", ".join(r["issues"]))
    for note in report["warnings"]:
        print("Warning:", note)
    print("Open", (out / "dashboard.html").resolve())


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, RuntimeError, OSError) as error:
        raise SystemExit(f"Run stopped: {error}") from None
