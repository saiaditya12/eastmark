"""Local outputs. Raw social posts and credentials never enter the HTML or CSVs."""
import csv

from .collect import write_json
from .report import render
from .features import FULL

FIELDS = ["market", "ticker", "name", "currency", "date", "close", "mentions", "forum",
          "forum_posts", "telegram_posts", "news", "positive", "neutral", "negative",
          "forum_score", "telegram_score", "social_score", "news_score", "sentiment",
          "direction", "predicted", "change", "support", "resistance", "position",
          "train_n", "last_label", "issues", "pending_posts"]
CHECK = ["market", "ticker", "origin", "target_date", "train_n", "last_label", "close",
         "predicted", "price_only", "unchanged", "actual", "error", "change",
         "direction", "actual_direction", "has_text"]


def csv_file(path, rows, fields, mode):
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        w = csv.DictWriter(file, fieldnames=["mode", *fields], extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for row in rows:
            w.writerow({**row, "mode": mode})


def save(folder, report, rows):
    folder.mkdir(parents=True, exist_ok=True)
    mode = report["mode"]
    write_json(folder / "report.json", report)
    (folder / "report.html").write_text(render(report), encoding="utf-8")
    csv_file(folder / "coverage.csv", report["coverage"], list(report["coverage"][0]), mode)
    ranks = [dict(r, issues=" | ".join(r["issues"])) for g in report["markets"].values() for r in g["rows"]]
    csv_file(folder / "rankings.csv", ranks, FIELDS, mode)
    csv_file(folder / "validation.csv", [dict(r, market=m) for m, g in report["markets"].items()
                                         for r in g["checks"]], CHECK, mode)
    matrix = [dict(r, **r["features"]) for r in rows]
    csv_file(folder / "features.csv", matrix, ["market", "ticker", "cutoff", "close", *FULL,
                                               "target_date", "target", "actual"], mode)
    if report.get("ledger"):
        csv_file(folder / "forward.csv", report["ledger"], list(report["ledger"][0]), mode)
