"""Isolated service for end-to-end checks, without changing the user's library."""
import sys, os, tempfile, shutil, json, sqlite3
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['PAPER_PORT']='18767'
import agent,server,sources,knowledge,models,close_reading,agent_tasks

# Browser QA uses the real /api/chat handler but cannot contact an external model.
def fixture_model(config,path,body=None):
    assert config.key=='demo-test-not-a-key' and path=='/chat/completions'
    prompt=body['messages'][0]['content']
    if isinstance(body['messages'][1]['content'],list):
        assert body['messages'][1]['content'][1]['image_url']['url'].startswith('data:image/png;base64,')
        return dict(choices=[dict(message=dict(content='图表的测试视觉解读'))])
    request=json.loads(body['messages'][1]['content'])
    if body.get('tools'):
        schema=body['tools'][0]['function']['name']
        if schema=='SearchPlan':
            provider=request['allowed'][0]
            result={'domain':'rag','queries':[{'query':request['topic'],'provider':provider}]}
        elif schema=='Relevance':
            result={'items':[dict(index=i,relevance=3,reason='相关候选') for i in range(len(request['papers']))]}
        elif schema=='Audit':
            result={'passed':list(range(len(request))),'issues':[]}
        elif schema=='Answer':
            if 'topic' in request:
                evidence=next((e for e in request['evidence'] if e.get('kind')=='章节原文'),request['evidence'][0])
                result={'answers':[dict(text='测试章节综述',refs=[evidence['id']])]}
            elif request.get('question')=='创新点' and not request.get('reflectionRound'):
                result={'answers':[],'insufficient':True,'searchQuery':'main contributions'}
            else:
                result=dict(answers=[dict(text='第一项测试回答',refs=['E1']),dict(text='第二项测试回答',refs=['E2'])],
                            supplement='背景说明 <em>示例</em>')
        else:raise ValueError(schema)
        return dict(choices=[dict(message=dict(content='',tool_calls=[dict(id='fixture',type='function',
            function=dict(name=schema,arguments=json.dumps(result)))]))])
    if '为学术搜索' in prompt:
        result={'queries':['retrieval augmented generation','retrieval evaluation']}
    elif '基于论文证据写中文详读' in prompt:
        section,refs=next((k,v) for k,v in request['sectionRefs'].items() if v)
        result={'sections':[dict(title=section,items=[dict(label='测试详读',text='中文详读验证',refs=refs[:1])])]}
    elif '核查论文详读' in prompt:
        result={'checks':[dict(index=i,**{'pass':True}) for i in range(len(request['items']))]}
    elif '基于选定论文提出' in prompt:
        ids=list(request['evidence'])
        refs=[ids[0],next(k for k in ids if not k.startswith('P1-'))]
        result={'gaps':[dict(title='测试空白',question='跨论文验证',reason='两篇论文提供线索',design='同条件对照',refs=refs)]}
    elif '逐项核对' in prompt:
        result={'passed':list(range(len(request))),'issues':[]}
    elif '你是科研综述作者' in prompt:
        evidence=next(item for item in request['evidence'] if item['kind']=='章节原文')
        result={'answers':[dict(text='测试章节综述',refs=[evidence['id']])]}
    elif request['question']=='创新点' and '上次未获得' not in prompt:
        result=[]
    else:
        result=dict(answers=[dict(text='第一项测试回答',refs=['E1']),dict(text='第二项测试回答【E2】')],
                    supplement='背景说明 <em>示例</em>')
    return dict(choices=[dict(message=dict(content=json.dumps(result)))])
models.request=fixture_model
with tempfile.TemporaryDirectory() as td:
    root=Path(td)
    for i in server.GUIDES:shutil.copytree(agent.OUT/i,root/i)
    agent.OUT=server.OUT=root
    agent_tasks.REGISTRY=root/'agent_tasks.sqlite3'
    agent_tasks.CHECKPOINTS=root/'agent_checkpoints.sqlite3'
    close_reading.DATA=root
    academic_result=[dict(p) for p in sources.library() if p.get('arxiv') in ('2005.11401','2310.11511','2401.15884')]
    sources.search=lambda *a,**kw:academic_result
    sources.expand=lambda *a,**kw:academic_result
    pdf=root/'pdf'
    pdf.mkdir()
    workspace=Path(__file__).resolve().parents[2]
    bundled_pdfs=workspace.glob('Paper Agent*.app/Contents/Resources/seed/pdf/*.pdf')
    for f in bundled_pdfs:
        if not (pdf/f.name).exists():
            shutil.copyfile(f,pdf/f.name)
    for i in server.GUIDES:
        for paper in server.record(i)['papers']:
            name=paper.get('local')
            if name and not (pdf/name).is_file() and (agent.CACHE/name).is_file():
                shutil.copyfile(agent.CACHE/name,pdf/name)
    server.CACHE=sources.CACHE=agent.CACHE=knowledge.CACHE=pdf
    with sqlite3.connect(knowledge.DATABASE.resolve().as_uri()+'?mode=ro',uri=True) as source, \
         sqlite3.connect(root/'test.sqlite3') as target:
        source.backup(target)
    knowledge.DATABASE=root/'test.sqlite3'
    with knowledge.connect() as con:
        con.execute('DELETE FROM messages')
        con.execute('DELETE FROM removed_papers')
        con.execute('DELETE FROM purged_papers')
        con.execute('DELETE FROM deleted_runs')
        con.execute('DELETE FROM library_papers')
        con.execute("DELETE FROM docs WHERE origin NOT IN ('rag','transformer','agents')")
        con.execute('DELETE FROM segments WHERE key NOT IN (SELECT key FROM docs)')
    server.INDEX.submit(knowledge.build,server.entries())
    server.LocalServer(('127.0.0.1',server.PORT),server.Handler).serve_forever()
