from copy import deepcopy
import csv
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from sentiment.demo import generate
from sentiment.features import make_rows, FULL
from sentiment.ledger import update
from sentiment.model import run, walk_forward, evaluate, training_set
from sentiment.normalize import event
from sentiment.export import save
from sentiment.universe import DAY, STOCKS, utc, iso, cutoff


class ModelTests(TestCase):
    @classmethod
    def setUpClass(cls):
        with patch("urllib.request.urlopen", side_effect=AssertionError("Unexpected network")):
            cls.data = generate()
            cls.report, cls.rows = run(cls.data)
            cls.now = utc(cls.data["asof"])

    def test_five_per_market(self):
        for group in self.report["markets"].values():
            self.assertEqual(len(group["rows"]), 5)
            counts = [r["mentions"] for r in group["rows"]]
            self.assertEqual(counts, sorted(counts,reverse=True))
            for r in group["rows"]:
                self.assertEqual(r["mentions"],r["forum_posts"]+r["telegram_posts"])
                self.assertLessEqual(r["support"],r["close"])
                self.assertGreaterEqual(r["resistance"],r["close"])
                self.assertAlmostEqual(r["close"]*(1+r["change"]),r["predicted"])
                self.assertEqual(r["position"],"None")

    def test_all_folds_are_temporal(self):
        for group in self.report["markets"].values():
            self.assertEqual(group["metrics"]["n"],405)
            for v in group["checks"]:
                self.assertLessEqual(v["last_label"],v["origin"])
                self.assertLess(v["origin"],v["target_date"])
                self.assertAlmostEqual(v["error"],v["predicted"]-v["actual"])

    def test_delayed_label_is_purged(self):
        train = [{"date":"2026-12-01","target_date":"2026-12-04"},
                 {"date":"2026-12-02","target_date":"2026-12-03"}]
        self.assertEqual(training_set(train,"2026-12-03"), [train[1]])

    def test_future_shocks_do_not_change_earlier_forecasts(self):
        market = self.report["markets"]["HKEX"]
        sample = [deepcopy(r) for r in self.rows if r["market"]=="HKEX" and "actual" in r]
        dates = sorted({r["date"] for r in sample})
        split = dates[6]
        for r in sample:
            if r["target_date"]>split:
                r["actual"] *= 2
                r["target"] = r["actual"]/r["close"]-1
            if r["date"]>split:
                r["features"]["forum_score"] = -1
        new = walk_forward([r for r in sample if r["date"]<=dates[8]])
        expected = [r["predicted"] for r in market["checks"] if r["origin"]<=split]
        self.assertEqual(expected,[r["predicted"] for r in new if r["origin"]<=split])

    def test_news_and_social_really_enter_model(self):
        sample = [deepcopy(r) for r in self.rows if r["market"]=="HKEX" and "actual" in r]
        day = sorted({r["date"] for r in sample})[10]
        sample = [r for r in sample if r["date"]<=day]
        initial = walk_forward(sample)
        for feature in ("forum_score","telegram_score","news_score"):
            altered = deepcopy(sample)
            for r in altered:
                if r["date"]==day:
                    r["features"][feature] = .789
            changed = walk_forward(altered)
            self.assertNotEqual(initial[-1]["predicted"],changed[-1]["predicted"])
            self.assertEqual(initial[-1]["price_only"],changed[-1]["price_only"])

    def test_cutoff_after_hours_and_weekend(self):
        fri = cutoff("2026-12-11")
        after = fri + timedelta(seconds=1)
        posts = [event(STOCKS[0],"LIHKG",idx,"看好",when,when)
                 for idx,when in enumerate((fri,after,fri+DAY,self.now+DAY))]
        snap = dict(self.data, posts=posts)
        history, _ = make_rows(snap)
        rows = {r["date"]:r for r in history if r["ticker"]==STOCKS[0].ticker}
        self.assertEqual(rows["2026-12-11"]["daily"]["mentions"],1)
        self.assertEqual(rows["2026-12-14"]["daily"]["mentions"],2)
        self.assertEqual(rows["2026-12-11"]["target_date"],"2026-12-14")

    def test_seen_clock_keeps_backfills_out(self):
        old = self.now - 2*DAY
        p = event(STOCKS[0],"LIHKG","x","增長",old,self.now)
        history, latest = make_rows(dict(self.data,posts=[p]),"seen")
        self.assertEqual(sum(r["daily"]["mentions"] for r in history),0)
        self.assertEqual(latest[0]["daily"]["mentions"],1)

    def test_missing_text_never_creates_fake_forecast(self):
        report, _ = run(dict(self.data,posts=[]))
        for g in report["markets"].values():
            self.assertEqual(g["metrics"]["n"],0)
            self.assertIsNone(g["metrics"]["predicted"])
            self.assertTrue(all(r["predicted"] is None for r in g["rows"]))

    def test_insufficient_prices(self):
        with self.assertRaisesRegex(ValueError,"completed bars"):
            run(dict(self.data,bars=[]))

    def test_metrics(self):
        out = evaluate([dict(predicted=98,actual=99,close=100,actual_direction="Down")],"predicted")
        self.assertEqual(out,dict(mae=1,rmse=1,mae_bps=100,accuracy=1))

    def test_forecast_ledger(self):
        with TemporaryDirectory() as d:
            path = Path(d)/"ledger.json"
            with self.assertRaises(ValueError):
                update(path,self.report,self.data,self.now)
            snap = dict(self.data,mode="live")
            first = update(path,self.report,snap,self.now)
            self.assertEqual(len(first),10)
            changed = deepcopy(self.report)
            changed["markets"]["HKEX"]["rows"][0]["predicted"]=1
            self.assertEqual(first,update(path,changed,snap,self.now))
            later = self.now+3*DAY
            new = [dict(ticker=s.ticker,date=later.date().isoformat(),close=1234) for s in STOCKS]
            log = update(path,self.report,dict(snap,bars=snap["bars"]+new),later)
            self.assertTrue(all(r["status"]=="scored" for r in log))
            self.assertEqual(log[0]["error"],first[0]["predicted"]-1234)

    def test_artifacts(self):
        with TemporaryDirectory() as d:
            folder = Path(d)
            save(folder,self.report,self.rows)
            text = (folder/"report.html").read_text(encoding="utf-8")
            self.assertIn("Synthetic demo",text)
            self.assertEqual(text.count('<article class="focus"'),10)
            self.assertNotIn("https://", text)
            self.assertNotIn("APIFY_TOKEN", text)
            with (folder/"features.csv").open(encoding="utf-8-sig") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows),850)
            self.assertTrue(all(x in rows[0] for x in FULL))
            self.assertTrue(all(r["mode"]=="demo" for r in rows))

    def test_coverage_reconciles_by_source(self):
        self.assertEqual(len(self.report["coverage"]),30)
        for g in self.report["markets"].values():
            for r in g["rows"]:
                counts=[c for c in self.report["coverage"] if c["ticker"]==r["ticker"]]
                self.assertEqual(sum(x["items"] for x in counts),r["mentions"]+r["news"])
                self.assertTrue(all(0 <= x["days_with_items"] <= 10 for x in counts))
                self.assertTrue(all(x["followers_present"]==0 for x in counts))
