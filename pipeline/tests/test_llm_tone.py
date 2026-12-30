import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from sentiment.demo import generate
from llm_tone import classify, compare, rescore, validate


class LLMTests(TestCase):
    @patch('llm_tone.api')
    def test_cache_and_prompt(self,api):
        p=generate()['posts'][0]
        api.return_value={'message':{'content':json.dumps(dict(tone='negative',unconfirmed=False,reason='weak demand'))}}
        with TemporaryDirectory() as d:
            for _ in range(2):
                classify(p,'local','a',Path(d))
            self.assertEqual(api.call_count,1)
            sent=json.loads(api.call_args.args[1]['messages'][1]['content'])
            self.assertEqual(set(sent),{'ticker','local_name','company','post'})
            classify(p,'local','b',Path(d))
            self.assertEqual(api.call_count,2)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            validate(dict(tone='positive',unconfirmed='false',reason='test'))

    @patch('llm_tone.classify',return_value=dict(tone='positive',unconfirmed=True,reason='rumor'))
    def test_paired(self, scorer):
        data=generate()
        before=json.dumps(data)
        revised,audit=rescore(data,'local','abc',None)
        self.assertEqual(before,json.dumps(data))
        self.assertTrue(audit and all(x['source']=='LIHKG' and x['score']==0 for x in audit))
        result=compare(data,revised)
        self.assertEqual(result['KRX']['dictionary'],result['KRX']['experiment'])

    @patch('llm_tone.groq_key',return_value='test-only')
    @patch('llm_tone.CLIENT.open')
    def test_remote(self,opener,key):
        from io import BytesIO
        from llm_tone import Groq, GROQ_MODEL, GROQ_VERSION, GROQ_URL
        answer=dict(tone='neutral',unconfirmed=False,reason='No claim')
        reply={'choices':[{'message':{'content':json.dumps(answer)}}]}
        opener.return_value=BytesIO(json.dumps(reply).encode())
        remote=Groq(1)
        post=generate()['posts'][0]
        with TemporaryDirectory() as d:
            for _ in range(2):
                self.assertEqual(classify(post,GROQ_MODEL,GROQ_VERSION,Path(d),remote),answer)
            self.assertEqual(opener.call_count,1)
            req=opener.call_args.args[0]
            self.assertEqual(req.full_url,GROQ_URL)
            self.assertTrue(json.loads(req.data)['response_format']['json_schema']['strict'])
            self.assertNotIn(b'test-only',req.data)
            with self.assertRaises(SystemExit):
                remote(GROQ_MODEL,[])
