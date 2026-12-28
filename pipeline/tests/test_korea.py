from unittest import TestCase
from sentiment.demo import generate
from korea import study


class KoreaTests(TestCase):
    def test_coverage_and_dates(self):
        data = generate()
        checks, latest = study(data)
        self.assertTrue(checks)
        self.assertEqual(len(latest), 5)
        self.assertTrue(all(r['last_label'] <= r['origin'] < r['target_date'] for r in checks))
        data['posts'] = [p for p in data['posts'] if p['source']!='Naver']
        other, recent = study(data)
        self.assertEqual([r['predicted'] for r in checks+latest],
                         [r['predicted'] for r in other+recent])
        data['posts'] = [p for p in data['posts'] if p['source']!='Telegram']
        self.assertEqual(study(data), ([],[]))
