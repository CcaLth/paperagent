import json, tempfile, unittest
from io import BytesIO
from unittest.mock import patch
from pathlib import Path

import pymupdf
import agent, reader, sources, models

class Checks(unittest.TestCase):
    def test_citation_ids(self):
        content=json.dumps([dict(text='Valid',refs=['P1-E1']),dict(text='Unverified',refs=['P9-E9'])])
        answer=BytesIO(json.dumps(dict(choices=[dict(message=dict(content=content))])).encode())
        with patch.object(models,'request',return_value=json.load(answer)):
            result=agent.model_review('topic',[dict(id='P1-E1')])
            self.assertEqual(result,[dict(text='Valid',refs=['P1-E1'])])

    def test_model_failure(self):
        for enabled in (False,True):
            with tempfile.TemporaryDirectory() as tmp,patch.object(agent,'OUT',Path(tmp)),patch.object(models,'current',return_value=models.Config('test',models.DEEPSEEK,'test' if enabled else '')),patch.object(models,'request',side_effect=TimeoutError()):
                r=agent.run('sample','sample',items=[sources.library()[0]],model=True)
                self.assertEqual(r['mode'],'本地摘录')
                self.assertTrue(r['review'])
                self.assertTrue(any(t['warning'] for t in r['trace']))

    def test_dedup(self):
        rows=[dict(title='Example 1',year=2018,doi='10.123/ABC',source='OpenAlex'),
              dict(title='Example 1.',year=2018,doi='10.123/abc',source='Crossref'),
              dict(title='Another topic',year=2015,source='arXiv')]
        merged=sources.merge(rows,'example',5,2016)
        self.assertEqual(len(merged),1)
        self.assertEqual(len(merged[0]['sources']),2)

    def test_chinese(self):
        found=reader.extract([(2,'摘要','本文提出了一种用于处理多语种文本的通用分类方法。实验结果表明，该模型在测试数据集上的准确率有所提高。')])
        self.assertEqual(len(found),2)
        self.assertEqual(found[0]['page'],2)

    def test_all_example_pages(self):
        for name in ['rag','transformer','agents']:
            r=json.loads((agent.OUT/name/'run.json').read_text())
            for p in r['papers']:
                with pymupdf.open(agent.CACHE/p['local']) as doc:
                    for c in p['claims']:
                        self.assertIn(c['quote'],reader.normalize(doc[c['page']-1].get_text()))
                        self.assertTrue(c['url'].endswith('#page='+str(c['page'])))

    def test_abstract_only(self):
        paper=agent.study(dict(title='Test',source='OpenAlex',abstract='We introduce an efficient new model for summarizing research papers.'),lambda *a:None)
        self.assertEqual(paper['level'],'摘要')
        self.assertIsNone(paper['claims'][0]['page'])

if __name__=='__main__':unittest.main()
