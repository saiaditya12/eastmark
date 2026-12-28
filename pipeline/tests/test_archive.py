import unittest
from sentiment.demo import generate
from sentiment.universe import DAY, iso, utc
from evaluate_archive import compare


class ArchiveTest(unittest.TestCase):
    def test_short_history(self):
        snap = generate()
        snap['since'] = iso(utc(snap['asof']) - 10*DAY)
        checks, latest = compare(snap)
        self.assertEqual(len(latest), 10)
        paired = [r for r in checks if r['adjusted'] is not None]
        self.assertTrue(0 < len(paired) < len(checks))
        for r in checks:
            self.assertLessEqual(r['last_label'], r['origin'])
            self.assertLess(r['origin'], r['target_date'])
        for r in paired:
            self.assertTrue(r['sources'] and r['text_train_n'])
        # Alter the last outcome and remove later posts. Earlier fits must be identical.
        day = max(r['origin'] for r in paired)
        for bar in snap['bars']:
            if bar['date'] > day:
                bar['close'] *= 1.02
        snap['posts'] = [p for p in snap['posts'] if p['published'][:10] <= day]
        again, _ = compare(snap)
        keys = ('origin','ticker','price_only','adjusted')
        def earlier(rows):
            return [tuple(r[k] for k in keys) for r in rows if r['origin'] <= day]
        self.assertEqual(earlier(checks), earlier(again))

    def test_no_text(self):
        snap = generate()
        snap['posts'] = []
        checks, latest = compare(snap)
        self.assertTrue(checks and latest)
        self.assertTrue(all(r['adjusted'] is None for r in checks+latest))
