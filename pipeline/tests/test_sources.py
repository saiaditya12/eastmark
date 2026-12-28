"""Contract examples for each external schema, no network or credentials."""
import json
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from sentiment.collect import ACTORS, actor, collect, plan
from sentiment.demo import generate
from sentiment.lexicon import score
from sentiment.normalize import bars_from_rows, dedupe, normalize
from sentiment.universe import STOCKS, DAY, cutoff, iso, utc
from sentiment.model import run

NOW = cutoff("2026-12-18")
START = NOW-10*DAY


class SourceTests(TestCase):
    def test_plan(self):
        spec = plan(NOW)
        self.assertEqual(len(spec["exa_inputs"]), 10)
        self.assertEqual(set(spec["apify_inputs"]), set(ACTORS))
        self.assertIn("$0700",spec["apify_inputs"]["LIHKG"]["keywords"])
        self.assertIn("005930",spec["apify_inputs"]["Naver"]["stocks"])

    def test_language_and_tickers(self):
        for phrase in ("bullish", "看好", "강세", "not weak"):
            self.assertGreater(score(phrase)[0], 0)
        for phrase in ("bearish", "看跌", "하락", "not strong"):
            self.assertLess(score(phrase)[0], 0)
        self.assertEqual(score("uprisen")[0], 0)
        self.assertTrue(STOCKS[0].matches("騰訊控股"))
        self.assertTrue(STOCKS[5].matches("$005930.KS"))
        self.assertFalse(STOCKS[0].matches("100700123"))

    def test_naver(self):
        r = dict(type="post", postType="normal", stockCode="005930", postId=1,
                 title="급등", text="기대감", writtenAt="2026-12-18T18:00:00+09:00", views=34, likes=0)
        rows, stats = normalize("Naver", [r, dict(r, postType="itemNewsPrice"),
                                            {"type":"notice"}], START, NOW, NOW)
        self.assertEqual(stats["metadata_or_excluded"], 2)
        self.assertEqual(rows[0]["published"], iso(NOW))
        self.assertEqual(rows[0]["likes"], 0)
        self.assertEqual(rows[0]["views"], 34)
        self.assertIsNone(rows[0]["followers"])

    def test_lihkg(self):
        raw = dict(title="騰訊", own_text="看淡", content="看好", thread_id=2, like_count=1,
                   created_at="2026-12-17T17:00:00+08:00")
        rows, _ = normalize("LIHKG", [raw], START, NOW, NOW)
        self.assertLess(rows[0]["score"], 0)
        self.assertEqual(rows[0]["likes"], 1)
        revised = dict(rows[0], seen=iso(NOW+DAY), text="revision")
        self.assertEqual(dedupe([revised, *rows]), rows)

    def test_telegram(self):
        info = dict(type="channel", username="example", subscribers=900)
        post = dict(type="post", channel="Example", postId=54, text="Tencent and $000660.KS",
                    timestamp=int(NOW.timestamp()), views=51, forwards=4,
                    reactions=[dict(emoji="👍",count=3)], reactionsTotal=9)
        rows, _ = normalize("Telegram", [info, post, dict(post, edited=True)], START, NOW, NOW)
        self.assertEqual(len(rows), 2)
        self.assertEqual([rows[0][k] for k in ("channel_subscribers","likes","reposts","reactions")],
                         [900,3,4,9])
        self.assertIsNone(rows[0]["followers"])

    def test_exa_dates(self):
        item = dict(title="Xiaomi earnings", highlights=["strong results"], publishedDate="2026-12-17",
                    url="https://example.org/x")
        rows, skipped = normalize("Exa/1810.HK", [item,dict(item,publishedDate=iso(START)),
                        dict(item,publishedDate=iso(NOW+DAY)),dict(item,publishedDate=None),
                        dict(item,title="Other stock")], START, NOW, NOW)
        self.assertEqual(len(rows),1)
        self.assertGreater(rows[0]["score"],0)
        self.assertIn("23:59:59", rows[0]["published"])
        self.assertEqual(skipped, {"out_of_window":2,"invalid":1,"unmatched":1})

    def test_invalid_and_incomplete_bars(self):
        bar = dict(ticker="0700.HK",date="2026-12-18",open=101,high=104,low=100,
                   close=102,volume=12,currency="HKD")
        rows, skipped = bars_from_rows([bar,dict(bar,currency="USD"),dict(bar,low=None),
                        dict(bar,close=float("nan")),dict(bar,date="2026-12-19")], NOW)
        self.assertEqual(len(rows),1)
        self.assertEqual(skipped, {"invalid_bar":3, "not_closed":1})

    def test_no_key_means_no_network(self):
        with patch.dict("os.environ", {}, clear=True), patch("sentiment.collect.request") as network:
            with self.assertRaisesRegex(ValueError, "APIFY_TOKEN"):
                collect(NOW, Path("private"))
            network.assert_not_called()

    def test_actor_pagination_and_auth(self):
        replies = [{"data":{"id":"X", "status":"RUNNING"}},
                   {"data":{"id":"X", "status":"SUCCEEDED", "defaultDatasetId":"D"}},
                   [{"type":"post"}]*500, [{"type":"post"}]]
        with TemporaryDirectory() as d, patch("sentiment.collect.request",side_effect=replies) as req:
            rows = actor("Naver", {"stocks":["005930"]}, "test-secret", Path(d))
            self.assertEqual(len(rows),501)
            self.assertIn("offset=500",req.call_args.args[0])
            for call in req.call_args_list:
                self.assertNotIn("test-secret",call.args[0])
                self.assertEqual(call.args[1]["Authorization"], "Bearer test-secret")
            self.assertNotIn("test-secret",(Path(d)/"Naver-run.json").read_text(encoding="utf-8"))

    def test_actor_failure_is_visible(self):
        with TemporaryDirectory() as d, patch("sentiment.collect.request",
                return_value={"data":{"id":"X", "status":"FAILED"}}):
            with self.assertRaisesRegex(RuntimeError,"FAILED"):
                actor("LIHKG",{}, "test-secret",Path(d))

    def test_ten_day_provider_flow(self):
        # Simulate the complete collection boundary with raw actor and Exa shapes.
        demo=generate()
        records = {source: [] for source in ACTORS}
        for b in demo["bars"]:
            rec = dict(b,currency="HKD" if b["ticker"].endswith(".HK") else "KRW")
            records["Prices"].append(rec)
        for stock in STOCKS:
            for i in range(10):
                stamp = iso(NOW-i*DAY-timedelta(minutes=15))
                if stock.market == "HKEX":
                    records["LIHKG"].append(dict(thread_id=f"{stock.code}-{i}", created_at=stamp,
                                      title=stock.local+" 增長"))
                else:
                    records["Naver"].append(dict(type="post",stockCode=stock.code,postId=i+1,
                                                 writtenAt=stamp,title="상승"))
                records["Telegram"].append(dict(type="post",channel="example",postId=f"{i}-{stock.code}",
                                                date=stamp,text=stock.ticker+" growth"))
        def exa(url, headers, payload):
            return {"results":[dict(title=payload["query"],url=f"https://example.org/{i}",
                           publishedDate=iso(NOW-i*DAY-timedelta(hours=1))) for i in range(10)]}
        with TemporaryDirectory() as d, patch.dict("os.environ", {"APIFY_TOKEN":"A","EXA_API_KEY":"B"}), \
                patch("sentiment.collect.actor", side_effect=lambda name,*_: records[name]), \
                patch("sentiment.collect.request",side_effect=exa):
            snap = collect(NOW,Path(d))
            self.assertEqual(snap, json.loads((Path(d)/"archive.json").read_text(encoding="utf-8")))
            output, _ = run(snap)
            self.assertEqual(len(snap["posts"]),300)
            for g in output["markets"].values():
                self.assertGreater(g["metrics"]["folds"],0)
                for r in g["rows"]:
                    self.assertEqual(r["mentions"],20)
                    self.assertEqual(r["news"],10)
                    self.assertIsNotNone(r["predicted"])
