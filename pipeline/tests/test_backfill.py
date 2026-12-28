from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from backfill import cached, extend, preflight


class BackfillTest(TestCase):
    def test_uncertain_retry(self):
        with TemporaryDirectory() as d:
            with self.assertRaises(TimeoutError):
                cached(Path(d), "job", lambda: self.timeout())
            with self.assertRaises(RuntimeError):
                cached(Path(d), "job", lambda: self.fail("duplicate request"))

    def timeout(self):
        raise TimeoutError()

    @patch("backfill.request")
    def test_budget(self, request):
        request.return_value = {"data":{"limits":{"maxMonthlyUsageUsd":50},
                                        "current":{"monthlyUsageUsd":4.9}}}
        with self.assertRaises(RuntimeError):
            preflight("Telegram", "mock")
        self.assertEqual(request.call_count, 1)

    @patch.dict("os.environ", {"APIFY_TOKEN":"mock","EXA_API_KEY":"mock",
                               "KR_CHANNELS":"Korea","HK_CHANNELS":"HongKong"})
    @patch("backfill.actor")
    @patch("backfill.request")
    def test_history(self, request, actor):
        def reply(url, headers, body=None):
            if url.endswith("limits"):
                return {"data":{"limits":{"maxMonthlyUsageUsd":5},"current":{"monthlyUsageUsd":2.31}}}
            if "actors/" in url:
                return {"data":{"pricingInfos":[{"startedAt":"2020-01-01T00:00:00Z",
                                                "pricingModel":"PAY_PER_EVENT"}]}}
            return {"results":[]}
        request.side_effect = reply
        actor.side_effect = [[dict(type="post",date="2026-11-30T06:00:00Z",
                                   text="Tencent growth",postId=1,channel="HongKong")], []]
        snap = dict(mode="live",asof="2026-12-28T15:00:00Z",since="2026-12-18T15:00:00Z",
                    posts=[],warnings=[])
        with TemporaryDirectory() as d:
            result = extend(snap,Path(d))
            self.assertEqual(result,extend(snap,Path(d)))
            self.assertEqual(actor.call_count,2)
            self.assertEqual(request.call_count,54)
            self.assertEqual(len(result["posts"]),1)
            self.assertFalse(snap["posts"])
