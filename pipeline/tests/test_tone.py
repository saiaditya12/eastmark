from unittest import TestCase
from sentiment.demo import generate
from sentiment.universe import STOCKS, utc
from forums import parse
from tone import run_study


class ToneTests(TestCase):
    def test_forum(self):
        start=utc('2026-10-01T00:00:00Z')
        end=utc('2026-11-01T00:00:00Z')
        row=dict(title='주식 삼성전자 상승',url='https://www.teamblind.com/kr/post/abc',
                 publishedDate='2026-10-10')
        self.assertEqual(parse(row,STOCKS[5],start,end,end)['source'],'Blind')
        for changes in [dict(publishedDate=None),dict(publishedDate='2026-12-03'),
                        dict(title='다른 회사'),dict(url='https://example.com/kr/post/abc')]:
            self.assertIsNone(parse(dict(row,**changes),STOCKS[5],start,end,end))

    def test_cutoff_and_provenance(self):
        snap=generate()
        snap['posts']=[p for p in snap['posts'] if p['source']!='Naver']
        checks,_=run_study(snap)
        korea=[r for r in checks if r['market']=='KRX']
        self.assertTrue(korea and not any(r['dual'] for r in korea))
        self.assertTrue(all(r['last_label']<=r['origin']<r['target_date'] for r in checks))
        cutoff=korea[len(korea)//2]['origin']
        snap['posts']=[p for p in snap['posts'] if p['published'][:10]<=cutoff]
        after,_=run_study(snap)
        self.assertEqual([r for r in checks if r['origin']<=cutoff],
                         [r for r in after if r['origin']<=cutoff])
