import json, tempfile, unittest, zipfile
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET
import pymupdf
import agent, insights, knowledge, publishing, reader, server, pdf_layout

class InsightTests(unittest.TestCase):
    def assert_evidence(self,p,doc,ev):
        if pdf_layout.is_structure(ev['section']):
            data=knowledge.paper_layout(p)
            self.assertIn([ev['page'],ev['section'],ev['quote']],data['reading'])
            self.assertTrue(any(item['page']==ev['page'] for item in data['visuals']))
        else:
            self.assertIn(ev['quote'],reader.normalize(doc[ev['page']-1].get_text()))
    def test_abstract_only(self):
        abstract=('现有检索方法难以处理较长的文档。本文提出一种结合检索和推理的新框架。'
                  '我们采用独立的检索模块和一个生成模块。我们在测试数据集上开展实验并进行评估。'
                  '在DemoBench数据集上准确率达到92.5%。未来工作将验证在其他语言中的泛化能力。')
        p=dict(key='test',level='摘要',abstract=abstract,claims=[])
        fields=insights.profile(p,1,insights.passages(p))
        self.assertEqual(set(fields),set(insights.FIELDS))
        for field in fields.values():
            self.assertIsNone(field['page'])
            self.assertIn(field['quote'],abstract)
        self.assertIn('92.5%',fields['结果']['quote'])
        self.assertIn('准确率',fields['指标']['labels'])

    def test_no_assumed_gaps(self):
        p=dict(key='a',level='题录',claims=[])
        self.assertEqual(insights.enrich(dict(papers=[p]))['analysis'],dict(profiles=[{}],gaps=[]))
        paper=dict(key='b',level='摘要',abstract='We propose a new framework to generate answers with retrieval.',claims=[])
        result=insights.enrich(dict(papers=[p,paper,paper]))['analysis']
        self.assertEqual(result['gaps'],[])
        self.assertNotIn('不足',result['profiles'][1])
        self.assertNotIn('结果',result['profiles'][1])

    def test_evidence_and_export(self):
        r=server.record('rag')
        before=json.dumps(r)
        with tempfile.TemporaryDirectory() as tmp,patch.object(knowledge,'DATABASE',Path(tmp)/'empty.db'):
            # Exercise fallback to the local PDFs without depending on an existing index.
            enriched=insights.enrich(r)
        self.assertEqual(before,json.dumps(r))
        a=enriched['analysis']
        evidence={}
        for i,(p,profile) in enumerate(zip(r['papers'],a['profiles']),1):
            self.assertIn('方法',profile)
            self.assertIn('指标',profile)
            with pymupdf.open(agent.CACHE/p['local']) as doc:
                for c in profile.values():
                    self.assert_evidence(p,doc,c)
                    self.assertEqual(i,c['paper'])
                    self.assertNotIn(c['id'],evidence)
                    evidence[c['id']]=c
        self.assertIn('联合训练',[g['title'] for g in a['gaps']])
        for g in a['gaps']:
            self.assertGreaterEqual(len({evidence[k]['paper'] for k in g['refs']}),2)
            self.assertTrue(g['design'])
        with zipfile.ZipFile(BytesIO(publishing.workbook(enriched))) as z:
            self.assertIsNone(z.testzip())
            for f in z.namelist():ET.fromstring(z.read(f))
            self.assertIn('精读与实验指标',z.read('xl/workbook.xml').decode())
            self.assertIn(a['gaps'][0]['question'],z.read('xl/worksheets/sheet4.xml').decode())
            self.assertIn('TriviaQA',z.read('xl/worksheets/sheet3.xml').decode())

    def test_detailed_reading(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(knowledge,'DATABASE',Path(tmp)/'sample.db'),patch('close_reading.DATA',Path(tmp)):
            r=insights.enrich(server.record('transformer'))
        self.assertEqual(len(r['readings']),len(r['papers']))
        for p,guide in zip(r['papers'],r['readings']):
            self.assertGreaterEqual(len(guide['sections']),5)
            self.assertTrue(guide.get('domain'))
            points=[x for sec in guide['sections'] for x in sec['items']]
            self.assertGreater(len(points),8)
            with pymupdf.open(agent.CACHE/p['local']) as doc:
                for item in points:
                    self.assertTrue(item['evidence'])
                    for ev in item['evidence']:
                        self.assert_evidence(p,doc,ev)
        self.assertEqual(len(r['analysis']['profiles']),3)

    def test_reading_boundaries(self):
        p=dict(key='a',level='摘要',abstract='传统方案难以跨场景泛化。我们提出一种新方法，提高模型在多个任务上的泛化能力。',claims=[])
        missing=dict(key='b',level='题录',claims=[])
        report=insights.enrich(dict(papers=[p,missing]))
        guide,empty=report['readings']
        self.assertIsNone(empty)
        self.assertFalse(guide['sections'][4]['items'])
        for s in guide['sections']:
            for item in s['items']:
                for ev in item['evidence']:
                    self.assertIsNone(ev['page'])
                    self.assertIn(ev['quote'],p['abstract'])

    def test_model_reading_reuses_cache(self):
        import close_reading, models
        paper=dict(title='Example',sha256='a'*64,level='摘要',abstract='Traditional methods face a significant challenge when observations are incomplete.')
        payload={'sections':[dict(title='研究背景',items=[
            dict(label='问题',text='有出处的解释',refs=['E1']),
            dict(label='错误编号',text='无出处的解释',refs=['E9'])])]}
        with tempfile.TemporaryDirectory() as tmp,patch.object(close_reading,'DATA',Path(tmp)), \
             patch.object(models,'structured',side_effect=[payload,{'checks':[{'index':0,'pass':True}]}]) as llm:
            guide,cached=close_reading.model_reading(paper,models.current())
            self.assertFalse(cached)
            self.assertEqual(guide['sections'][0]['items'][0]['evidence'][0]['quote'],paper['abstract'])
            self.assertEqual(len(guide['sections'][0]['items']),1)
            again,cached=close_reading.model_reading(paper,models.current())
            self.assertTrue(cached)
            self.assertEqual(guide,again)
            self.assertEqual(llm.call_count,2)
