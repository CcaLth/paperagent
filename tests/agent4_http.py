"""Exercise durable research selection through two real HTTP service processes."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.request import Request, urlopen

ROOT=Path(__file__).resolve().parents[1]
PORT=18768
BASE=f'http://127.0.0.1:{PORT}/api/'

FIXTURE=r'''
import server, sources
from unittest.mock import patch
fixture=dict(title="STM32 microcontroller telemetry",authors=[],source="arXiv",year=2024,
    abstract="We propose a new method for STM32 embedded firmware and evaluate the method experimentally.")
with patch.object(sources,"search",return_value=[fixture]),patch.object(sources,"pdf_for",return_value=None),patch.object(server.INDEX,"submit"):
    server.restore_agent_tasks()
    server.LocalServer(("127.0.0.1",server.PORT),server.Handler).serve_forever()
'''
def request(route,body=None):
    req=Request(BASE+route,data=json.dumps(body).encode() if body is not None else None,
                headers={'Content-Type':'application/json'})
    with urlopen(req,timeout=3) as response:return json.load(response)
def wait_for(route,predicate,limit=20):
    for _ in range(limit*10):
        try:
            value=request(route)
            if predicate(value):return value
        except OSError:pass
        time.sleep(.1)
    raise RuntimeError('waiting for '+route)
def start(root):
    env=dict(os.environ,PAPER_PORT=str(PORT),PAPER_DATA_ROOT=str(root))
    proc=subprocess.Popen([sys.executable,'-B','-c',FIXTURE],cwd=ROOT,env=env,
                          stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:wait_for('version',lambda r:r['release']=='4.0.0')
    except Exception:proc.terminate();proc.wait();raise
    return proc
def stop(proc):
    proc.terminate();proc.wait(timeout=15)
def main():
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        proc=start(root)
        try:
            job=request('jobs',dict(topic='STM32 telemetry',source='arXiv',n=1,deep=True,confirm=True,model=False))
            ident=job['id']
            selected=wait_for('jobs/'+ident,lambda r:r['status']=='selecting')
            assert len(selected['candidates'])==1
        finally:stop(proc)
        proc=start(root)
        try:
            recovered=request('jobs/'+ident)
            assert recovered['status']=='selecting'
            assert recovered['candidates']==selected['candidates']
            request('selection',dict(id=ident,selected=[0]))
            wait_for('jobs/'+ident,lambda r:r['status']=='done')
            report=request('runs/'+ident)
            assert report['agentGraph']['domain']=='embedded'
            assert report['papers'][0]['title']=='STM32 microcontroller telemetry'
            print('HTTP 跨进程恢复、选文、报告和学科识别通过')
        finally:stop(proc)
if __name__=='__main__':main()
