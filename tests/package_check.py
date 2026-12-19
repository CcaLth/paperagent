"""Exercise the bundled binary in a clean, disposable workspace."""
import os,sys,tempfile,subprocess,shutil,time,json,io,zipfile,urllib.request as web
from pathlib import Path
app=Path('../Paper Agent.app/Contents/Resources').resolve()
home='http://127.0.0.1:19768/'
def api(endpoint,body=None):
    req=web.Request(home+endpoint,headers={'Content-Type':'application/json'},data=json.dumps(body).encode() if body is not None else None)
    with web.urlopen(req,timeout=50) as r:data=r.read()
    return json.loads(data) if endpoint.startswith('api/') else data
def start(payload):
    return api('api/jobs',payload)['id']
def wait(i):
    for _ in range(190):
        task=api('api/jobs/'+i)
        if task['status']=='done':return api('api/runs/'+i)
        if task['status'] in ('cancelled','error'):raise RuntimeError(task.get('error',task['status']))
        time.sleep(.7)
    raise TimeoutError()
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    shutil.copytree(app/'seed',root/'data')
    server=subprocess.Popen([str(app/'PaperService/PaperService')],stdout=subprocess.DEVNULL,stderr=open('/private/tmp/pa-package.log','w'),
          env={**os.environ,'PAPER_DATA_ROOT':tmp,'PAPER_PORT':'19768','PAPER_OPEN':'0'})
    try:
        for attempt in range(50):
            if server.poll() is not None:raise RuntimeError('Failed to launch packaged server')
            try:print(api('api/version'),flush=True);break
            except OSError:time.sleep(.5)
        print('Papers',len(api('api/catalog')['papers']),flush=True)
        assert b'workflow.js' in api('')
        for name in ['report.zip','office.zip']:
            with zipfile.ZipFile(io.BytesIO(api('download/rag/'+name))) as z:
                print(z.namelist(),flush=True);assert z.testzip() is None
        items=api('api/zotero')['items']
        print('Zotero records',len(items),flush=True)
        task=start(dict(source='本地文献',topic='RAG',n=3))
        assert api('api/control',dict(id=task,action='pause'))['status']=='paused'
        time.sleep(.5)
        assert api('api/control',dict(id=task,action='cancel'))['status']=='cancelled'
        task=start(dict(source='综合检索',topic='retrieval augmented generation',deep=True,n=3))
        api('api/control',dict(id=task,action='pause'))
        time.sleep(.3)
        api('api/control',dict(id=task,action='resume'))
        result=wait(task)
        print('Research',result['verified'],'verified, rounds:',sum('轮检索' in t['detail'] for t in result['trace']),flush=True)
        for t in result['trace']:
            if t['step'] in ['规划','检索','复盘']:print(t['step'],t['detail'],flush=True)
        for _ in range(200):
            index=api('api/index')
            if index['error']:raise Exception(index['error'])
            if index['documents']>=9:break
            time.sleep(.6)
        print(index['documents'],index['chunks'],flush=True)
        p=api('api/runs/rag')['papers'][1]
        ans=api('api/chat',dict(keys=[p['key']],question='Self-RAG 如何决定是否检索？',model=False))
        print('Refs',len(ans['refs']),flush=True)
        assert len(ans['refs'])>0
    finally:
        server.terminate()
        server.wait(timeout=8)
