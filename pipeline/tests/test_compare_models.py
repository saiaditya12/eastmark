from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from compare_models import compare, weights, ablations
from sentiment.demo import generate
from sentiment.export import save
from sentiment.model import run


class ComparisonTests(TestCase):
    def test_future_errors_ignored(self):
        past = [dict(origin=f'2026-11-{i:02}',target_date=f'2026-11-{i+1:02}',
                     close=10, actual=11, predicted=11, price_only=9) for i in range(1,11)]
        pending = dict(past[0], origin='2026-11-11', target_date='2026-11-13', actual=1)
        day = '2026-11-12'
        self.assertEqual(weights(past,day), weights(past+[pending],day))
        self.assertAlmostEqual(weights(past,day)[1],1)

    def test_reproduction(self):
        report, matrix = run(generate())
        rows = compare([dict(r, market=m, mode='demo') for m,g in report['markets'].items()
                        for r in g['checks']])
        with TemporaryDirectory() as d:
            save(Path(d),report,matrix)
            ablations(Path(d),rows)
            self.assertTrue(rows and all('no_news' in r for r in rows))
            rows[0]['predicted'] += 1
            with self.assertRaises(ValueError):
                ablations(Path(d),rows)
