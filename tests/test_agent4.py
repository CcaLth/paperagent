import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import agent, agent_flow, agent_model, domains, knowledge, models, sources

class Agent4Tests(unittest.TestCase):
    def test_native_tool_schema_and_budget(self):
        config=models.Config('test','https://example.org','test-secret')
        meter=models.start_meter()
        def mocked(c,path,body):
            meter['calls']+=1
            schema=body['tools'][0]['function']['name']
            return {'choices':[{'message':{'content':'','tool_calls':[{'id':'1','type':'function',
                'function':{'name':schema,'arguments':json.dumps({'domain':'embedded','queries':[
                    {'query':'STM32 microcontroller','provider':'arXiv'}]})}}]}}]}
        with patch.object(models,'request',side_effect=mocked):
            llm=agent_model.client(config,meter,max_calls=1)
            result=llm.typed(agent_flow.SearchPlan,'plan',{'topic':'STM32'})
            self.assertEqual(result.queries[0].provider,'arXiv')
            with self.assertRaises(agent_model.BudgetExceeded):llm.typed(agent_flow.SearchPlan,'again',{})
    def test_domains_filter_stm_microscopy(self):
        self.assertEqual(domains.identify('STM32 嵌入式'), 'embedded')
        self.assertTrue(domains.unrelated('embedded',{'title':'Scanning tunneling microscopy STM'}))
        self.assertEqual(domains.identify('model predictive control quadrotor'),'control')
    def test_graph_persistent_interrupt_and_resume(self):
        good=dict(title='STM32 embedded microcontroller firmware',authors=[],source='arXiv',year=2024,
                  abstract='We propose a new framework for STM32 firmware and evaluate it in an experiment.')
        unrelated=dict(title='Scanning tunneling microscopy STM',authors=[],source='arXiv',year=2024,
                       abstract='Microscopy image research')
        body=dict(topic='STM32 microcontroller',source='arXiv',n=1,confirm=True,model=False)
        with tempfile.TemporaryDirectory() as d,patch.object(sources,'search',return_value=[good,unrelated]), \
             patch.object(agent,'OUT',Path(d)/'reports'):
            agent.OUT.mkdir()
            db=Path(d)/'agent.sqlite'
            first=agent_flow.run_research('fixture',body,agent_flow.Context(models.Config('','','')),db)
            self.assertTrue(first['__interrupt__'])
            self.assertEqual(len(first['candidates']),1)
            resumed=agent_flow.run_research('fixture',body,agent_flow.Context(models.Config('','',''),trace=first['trace']),db,[0])
            self.assertEqual(resumed['report']['papers'][0]['title'],good['title'])
            self.assertTrue((agent.OUT/'fixture'/'run.json').exists())
            self.assertEqual(resumed['report']['agentGraph']['workflow'],'LangGraph')
    def test_bounded_irrelevant_search(self):
        body=dict(topic='STM32 firmware',source='arXiv',n=1,confirm=True,model=False)
        bad=dict(title='Scanning tunneling microscopy STM',authors=[],source='arXiv',year=2024,abstract='Scanning tunneling microscopy')
        with tempfile.TemporaryDirectory() as d,patch.object(sources,'search',return_value=[bad]) as search:
            with self.assertRaisesRegex(ValueError,'未找到'):
                agent_flow.run_research('empty',body,agent_flow.Context(models.Config('','','')),Path(d)/'ck.sqlite')
            self.assertLessEqual(search.call_count,agent_flow.MAX_SEARCH_CALLS)
    def test_qa_reflection_and_audit_removes_unfounded_claims(self):
        hit=dict(id='E1',key='p',page=2,section='Experiments',content='We measure 85% accuracy.',title='Paper')
        hit2=dict(hit,id='E2',page=3,content='We used a published benchmark.')
        def expand(hits,plan,keys,**kwargs):
            if len(hits)==1:hits.append(hit2)
        def typed(ctx,schema,prompt,payload,max_tokens):
            if schema is agent_flow.Answer:
                if payload.get('feedback'):
                    return agent_flow.Answer(answers=[agent_flow.Claim(text='准确率为 85%',refs=['E1'])])
                return agent_flow.Answer(answers=[agent_flow.Claim(text='准确率为 99%',refs=['E1'])],searchQuery='accuracy')
            if schema is agent_flow.Audit:
                if payload[0]['text'].endswith('99%'):
                    return agent_flow.Audit(issues=[agent_flow.AuditIssue(index=0,query='accuracy')])
                return agent_flow.Audit(passed=[0])
        config=models.Config('test','https://example.org','secret')
        with patch.object(knowledge,'retrieve',return_value=[hit]),patch.object(knowledge,'expand_hits',side_effect=expand), \
             patch.object(agent_flow.Context,'typed',typed):
            result=agent_flow.run_qa('accuracy',['p'],[],dict(model=True,retry=True),config)
        self.assertEqual(result['answer'],[{'text':'准确率为 85%','refs':['E1']}])
        self.assertTrue(result['audited'])
        self.assertTrue(any(t['step']=='反思补查' for t in result['agentTrace']))
