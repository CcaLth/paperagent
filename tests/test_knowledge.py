import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import pymupdf
import knowledge, models, reader, server, pdf_layout, agent_flow

class KnowledgeChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.old=knowledge.DATABASE
        knowledge.DATABASE=Path(cls.tmp.name)/'test.sqlite3'
        cls.entries=[x for x in server.entries() if x[0] in server.GUIDES]
        cls.keys={p['arxiv']:p['key'] for _,_,p in cls.entries}
        # Copy only the published examples and their vectors, without user messages.
        with knowledge.connect() as c:
            c.execute('ATTACH DATABASE ? AS existing',(str(cls.old),))
            for key in cls.keys.values():
                for table in ['docs','segments']:
                    c.execute(f'INSERT INTO {table} SELECT * FROM existing.{table} WHERE key=?',(key,))
        knowledge.build(cls.entries)
    @classmethod
    def tearDownClass(cls):
        knowledge.DATABASE=cls.old
        cls.tmp.cleanup()
    def test_matching(self):
        for q,aid in [('Self-RAG 如何决定是否检索？','2310.11511'),('BERT 的预训练任务有哪些？','1810.04805'),
                      ('ReAct 如何结合推理和行动？','2210.03629'),('Transformer 的注意力机制是如何计算的？','1706.03762'),
                      ('RAG 的非参数记忆使用了什么？','2005.11401')]:
            with self.subTest(question=q):
                first=knowledge.retrieve(q,list(self.keys.values()))[0]
                self.assertEqual(first['key'],self.keys[aid])
                with pymupdf.open(knowledge.CACHE/(aid+'.pdf')) as doc:
                    if pdf_layout.is_structure(first['section']):
                        self.assertIn((first['page'],first['section'],first['content']),
                                      knowledge.chunks({'local':aid+'.pdf'}))
                    else:
                        self.assertIn(first['content'],reader.normalize(doc[first['page']-1].get_text()))
    def test_scope(self):
        scope=[self.keys['2005.11401'],self.keys['2401.15884']]
        hits=knowledge.retrieve('比较检索方法',scope)
        self.assertEqual({x['key'] for x in hits},set(scope))
        with self.assertRaises(ValueError):knowledge.chat(dict(keys=['invalid']),set(scope))
    def test_incremental(self):
        before=knowledge.status()['chunks']
        with patch.object(knowledge,'chunks',side_effect=AssertionError('unexpected rebuild')):
            knowledge.build(self.entries)
        self.assertGreater(before,100)
        self.assertEqual(before,knowledge.status()['chunks'])
    def test_chat_and_fallback(self):
        key=self.keys['2005.11401']
        request=dict(keys=[key],question='RAG 检索了什么？',model=True)
        response={'choices':[{'message':{'content':json.dumps([dict(text='示例回答',refs=['E1']),dict(text='无效',refs=['Z'])])}}]}
        with patch.object(models,'current',return_value=models.Config('deepseek-flash',models.DEEPSEEK,'fake-test')),patch.object(models,'request',side_effect=[response,{'choices':[{'message':{'content':json.dumps({'passed':[0]})}}]}]) as send:
            first=knowledge.chat(request,{key})
            self.assertEqual(first['answer'],[dict(text='示例回答',refs=['E1'])])
            self.assertTrue(first['audited'])
            self.assertEqual(send.call_args.args[1],'/chat/completions')
            with patch.object(models,'request',side_effect=ValueError('模拟限流')):
                fallback=knowledge.chat(request,{key})
                self.assertTrue(fallback['refs'])
                self.assertIn('模拟限流',fallback['warning'])
            self.assertEqual(len(knowledge.history(key)),2)
            knowledge.chat(dict(keys=[key],action='clear'),{key})
            self.assertEqual(knowledge.history(key),[])
    def test_baseline_context(self):
        key=self.keys['2005.11401']
        request=dict(keys=[key],question='baseline',model=True)
        with patch.object(models,'current',return_value=models.Config('test',models.DEEPSEEK,'test')),patch.object(agent_flow.Context,'typed',return_value=agent_flow.Answer()) as send:
            knowledge.chat(dict(keys=[key],question='主要贡献和研究方法是什么？'),{key})
            answer=knowledge.chat(request,{key})
            payload=send.call_args.args[2]
            self.assertEqual(payload['question'],'baseline')
            self.assertEqual(payload['previous_questions'],[])
            self.assertIn('基线方法',send.call_args.args[1])
            for q in ['基线','baseline是什么','Baselines?','本文的对比方法有哪些？']:
                self.assertEqual(knowledge.retrieve(q,[key],previous='主要贡献和研究方法是什么？',neighbors=True),answer['refs'])
            self.assertFalse(knowledge.BASELINE_TERM.fullmatch('哪个 baseline 的准确率最高？'))
            knowledge.chat(dict(keys=[key],action='clear'),{key})

    def test_citation_formats(self):
        def generate(raw):
            response={'choices':[{'message':{'content':raw}}]}
            with patch.object(models,'request',return_value=response) as send:
                try:return models.synthesize(models.Config('test',models.DEEPSEEK,'test'),'system',{}, {'E1','E2'})
                finally:send.assert_called_once()
        ok=[dict(text='方法',refs=['E1','E2'])]
        for refs in ['[E1], E2',[' E1 ','[E2]','E1']]:
            item=dict(text='方法',refs=refs)
            for value in [item,[item],dict(answers=[item])]:
                self.assertEqual(generate('```JSON\n'+json.dumps(value)+'\n```'),ok)
        for raw,msg in [('[]','空答案'),('not JSON','结构化'),('{}','结构化')]:
            with self.assertRaisesRegex(ValueError,msg):generate(raw)
        for bad in [[],['E1','E3'],'E1, E99','p. 1',1,['E1',None]]:
            with self.assertRaisesRegex(ValueError,'引用'):
                generate(json.dumps([dict(text='无效',refs=bad)]))

    def test_secret(self):
        with patch.object(models,'_session',None):
            secret='unit-test-placeholder'
            settings=dict(key=secret,name='deepseek-flash',action='save')
            self.assertNotIn(secret,json.dumps(models.settings(settings)))
            self.assertNotIn(secret,json.dumps(server.catalog()))
            with patch.object(models,'request',return_value={'data':[{'id':'deepseek-flash'}]}) as send:
                self.assertTrue(models.settings({**settings,'action':'test'})['listed'])
                self.assertEqual(send.call_args.args[1],'/models')
            models.settings(dict(action='clear'))
            self.assertNotEqual(models.current().key,secret)

    def test_two_stage_retrieval(self):
        key=self.keys['2310.11511']
        self.addCleanup(knowledge.chat,dict(keys=[key],action='clear'),{key})
        with patch.object(models,'request',side_effect=AssertionError('offline')) as send:
            for q,focus in [('创新点','创新'),('基础原理','基本原理'),('怎么实现','执行顺序'),('实验结果','实验结果')]:
                r=knowledge.chat(dict(keys=[key],question=q),{key})
                self.assertIn(focus,r['focus'])
                self.assertFalse(r['followup'])
                self.assertEqual(r['rounds'],2)
                self.assertTrue(6<len(r['refs'])<=10)
                self.assertEqual(len(set(h['content'] for h in r['refs'])),len(r['refs']))
                self.assertEqual([h['id'] for h in r['refs']],['E'+str(i+1) for i in range(len(r['refs']))])
                self.assertTrue(all(h['key']==key for h in r['refs']))
            send.assert_not_called()

    def test_repair_and_separation(self):
        for refs in ['[e1, E2]','【E1】 [E2]','［e1］、E2']:
            self.assertEqual(models.checked_refs(refs,{'E1','E2'}),['E1','E2'])
        rows=[{'text':'解释【e1】。'},{'text':'方法','citations':'[E2]'},
              {'text':'冲突 [E2]','refs':['E1']},{'text':'未知 [E99]','refs':['E1']}]
        raw=json.dumps(dict(answers=rows,supplement='通用背景'))
        meta={'allowSupplement':True}
        parsed=models.parse_answer(raw,{'E1','E2'},meta)
        self.assertEqual(parsed,[dict(text='解释。',refs=['E1']),dict(text='方法',refs=['E2'])])
        self.assertEqual((meta['repaired'],meta['omitted'],meta['supplement']),(2,2,'通用背景'))
        disabled={'allowSupplement':False}
        models.parse_answer(raw,{'E1','E2'},disabled)
        self.assertEqual(disabled['supplement'],'')
        for bad in ['论文观点 [E1]','本文提出三个方法']:
            with self.assertRaises(models.AnswerError):
                models.parse_answer(json.dumps(dict(answers=[],supplement=bad)),{'E1'},meta)

    def test_retry_limits(self):
        key=self.keys['1810.04805']
        self.addCleanup(knowledge.chat,dict(keys=[key],action='clear'),{key})
        def response(obj):
            return {'choices':[{'message':{'content':json.dumps(obj)}}]}
        body=dict(keys=[key],question='BERT pretraining tasks',model=True,retry=True,supplement=True)
        fake=models.Config('test',models.DEEPSEEK,'fake')
        good=response(dict(answers=[dict(text='测试',refs='【e1】')],supplement='背景知识'))
        with patch.object(models,'current',return_value=fake):
            with patch.object(models,'request',side_effect=[response([]),good,response(dict(passed=[0]))]) as send:
                r=knowledge.chat(body,{key})
                self.assertEqual(send.call_count,3)
                self.assertGreaterEqual(r['rounds'],2)
                self.assertEqual(r['calls'],3)
                self.assertTrue(r['audited'])
                self.assertEqual(r['supplement'],'背景知识')
                first,second=[json.loads(c.args[2]['messages'][1]['content'])['evidence'] for c in send.call_args_list[:2]]
                self.assertEqual(first,second[:len(first)])
                self.assertGreater(len(second),len(first))
            for failure,limit in [(response([dict(text='无效',refs=['E99'])]),3),(ValueError('限流'),1)]:
                with patch.object(models,'request',side_effect=[failure]*limit) as send:
                    r=knowledge.chat(body,{key})
                    self.assertEqual(send.call_count,limit)
                    self.assertTrue(r['warning'])
                    self.assertFalse(r['answer'])
            with patch.object(models,'request',return_value=response([])) as send:
                r=knowledge.chat(dict(body,retry=False),{key})
                send.assert_called_once()
            with patch.object(models,'request',return_value=response(dict(answers=[],supplement='仅通用定义'))) as send:
                r=knowledge.chat(body,{key})
                self.assertEqual(r['supplement'],'仅通用定义')
                self.assertFalse(r['answer'])
                send.assert_called_once()

    def test_followup_scope_and_ordinal(self):
        key=self.keys['2310.11511']
        other=self.keys['1706.03762']
        for k in (key,other):self.addCleanup(knowledge.chat,dict(keys=[k],action='clear'),{k})
        def ask(q,k=key):
            return knowledge.chat(dict(question=q,keys=[k],model=True),{k})
        rows=[dict(text='第一条说明',refs=['E1']),dict(text='第二条说明',refs=['E3'])]
        def completion(c,path,body):
            value={'passed':[0,1]} if '检查证据' in body['messages'][0]['content'] else {'answers':rows}
            return {'choices':[{'message':{'content':json.dumps(value)}}]}
        with patch.object(models,'current',return_value=models.Config('test',models.DEEPSEEK,'fake')),patch.object(models,'request',side_effect=completion) as send:
            first=ask('创新点')
            second=ask('第二个创新点详细解释一下')
            self.assertTrue(second['followup'])
            self.assertIn('第二条说明',second['focus'])
            self.assertEqual(first['refs'][2]['content'],second['refs'][0]['content'])
            ask('它与传统方法有什么区别？')
            payload=json.loads(send.call_args_list[-2].args[2]['messages'][1]['content'])
            self.assertEqual(len(payload['dialogue']),2)
            self.assertIn('第二条说明',payload['dialogue'][0]['answers'])
            self.assertNotIn('refs',json.dumps(payload['dialogue']))
            self.assertFalse(ask('它与传统方法有什么区别？',other)['followup'])
            self.assertFalse(ask('基础原理')['followup'])

    def test_reflection_and_balanced_context(self):
        keys=list(self.keys.values())[:4]
        available=set(keys)
        def completion(value):
            return {'choices':[{'message':{'content':json.dumps(value)}}]}
        replies=[completion(dict(answers=[],insufficient=True,searchQuery='ablation step execution')),
                 completion(dict(answers=[dict(text='答案',refs=['E1'])])),completion(dict(passed=[0]))]
        with patch.object(models,'current',return_value=models.Config('test',models.DEEPSEEK,'mock')), \
             patch.object(models,'request',side_effect=replies) as send:
            result=knowledge.chat(dict(keys=keys,question='Compare the methods',model=True,retry=True),available)
        self.assertEqual(result['reflection'],'ablation step execution')
        first,second=[json.loads(call.args[2]['messages'][1]['content'])['evidence'] for call in send.call_args_list[:2]]
        self.assertEqual(first,second[:len(first)])
        self.assertEqual(len({r['title'] for r in first[:len(keys)]}),len(keys))
        self.assertTrue(any(r.get('context') for r in first))
        self.assertTrue(send.call_args.args[2].get('tools'))
        self.assertTrue(result['audited'])
        self.assertTrue(result['answer'])
