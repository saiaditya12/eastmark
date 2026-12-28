import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from sentiment.research import compare, annotate
from sentiment.dashboard import safe_link, references, render_dashboard
from sentiment.demo import generate
from sentiment.model import run


class ReportTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snap = generate()
        cls.report, _ = run(cls.snap)
        annotate(cls.report)

    def test_exact_contributions(self):
        for group in self.report["markets"].values():
            for row in group["checks"]+group["rows"]:
                self.assertAlmostEqual(sum(row["attribution"].values()),row["change"],places=12)

    def test_pairs_count_dates_not_companies(self):
        def record(t,p):
            return dict(last_label=t, origin=t,target_date=t+1,
                        close=100,actual=100,predicted=p,price_only=101)
        result=compare([record(1,100),record(1,100),record(2,102)],"price_only")
        self.assertEqual(result,dict(dates=2,wins=1,gain_bps=0,interval=None))
        self.assertIsNone(compare([], "price_only"))

    def test_block_resampling(self):
        for g in self.report["markets"].values():
            self.assertEqual(compare(g["checks"],"price_only"),g["paired"]["price_only"])
            self.assertEqual(compare(g["checks"],"predicted")["interval"],[0.,0.])

    def test_leakage_rejected(self):
        with self.assertRaises(ValueError):
            compare([dict(last_label=3,origin=2,target_date=3)],"price_only")

    def test_no_demo_in_forward(self):
        for g in self.report["markets"].values():
            self.assertEqual(g["forward"]["issued"],0)
            self.assertIsNone(g["forward"]["accuracy"])

    def test_safe_links(self):
        for url in ["javascript:alert(0)", "https://u:p@test.org","https://test.org/?api_key=a",None]:
            self.assertIsNone(safe_link(url))
        self.assertEqual(safe_link("https://example.org/1"),"https://example.org/1")

    def test_live_export_omits_raw_content(self):
        refs=references(dict(self.snap,mode="live"),"published")
        self.assertTrue(refs)
        for items in refs.values():
            for p in items:
                self.assertNotIn("text",p)
                self.assertNotIn("id",p)

    def test_portable_page(self):
        with TemporaryDirectory() as d:
            path=Path(d)
            (path/'validation.csv').write_text("mode")
            report=dict(self.report,warnings=['</script><script>alert(0)</script>'])
            render_dashboard(path,report,self.snap)
            html=(path/'dashboard.html').read_text(encoding='utf8')
            self.assertNotIn('src="main.js"',html)
            self.assertNotIn('</script><script>alert(0)',html)
            data=json.loads(html.split('id="snapshot">',1)[1].split('</script>',1)[0])
            self.assertEqual(data["warnings"],report["warnings"])
            self.assertEqual(sum(map(len,data["references"].values())),653)
