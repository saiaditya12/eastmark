"""Run from the project root. Default mode is entirely offline."""
import argparse
from datetime import datetime
import json
from pathlib import Path

from sentiment.universe import UTC
from sentiment.collect import collect, plan, load_env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", nargs="?", default="demo", choices=("demo", "plan", "live", "replay"))
    parser.add_argument("--clock", choices=("published", "seen"), default="published")
    parser.add_argument("--out", type=Path, help="Separate output directory for this run")
    parser.add_argument("--store", type=Path, default=Path("private"), help="Local live archive")
    args = parser.parse_args()
    now = datetime.now(UTC)
    if args.mode in ("plan", "live"):
        load_env()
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
    save(out, report, rows)
    print("DEMO - all data is synthetic." if args.mode == "demo" else "Source: saved provider data.")
    for market, group in report["markets"].items():
        n = sum(row["predicted"] is not None for row in group["rows"])
        print(f"{market}: {n}/5 estimates, {group['metrics']['folds']} walk-forward dates")
        for r in group["rows"]:
            if r["issues"]:
                print(" ", r["ticker"], ", ".join(r["issues"]))
    for note in report["warnings"]:
        print("Warning:", note)
    print("Open", (out / "report.html").resolve())


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, RuntimeError, OSError) as error:
        raise SystemExit(f"Run stopped: {error}") from None
