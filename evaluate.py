"""Offline, repeatable cases against the included public-paper snapshots."""
import csv, json, tempfile, re, sys, time, zipfile, statistics
from collections import Counter
from pathlib import Path
from unittest.mock import patch
from io import BytesIO
import pymupdf
import agent, sources, reader
from examples import EXAMPLES

CASES=[
('检索','Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks','2005.11401'),
('检索','Self-RAG','2310.11511'),
('检索','Corrective Retrieval Augmented Generation','2401.15884'),
('检索','Attention Is All You Need','1706.03762'),
('检索','BERT','1810.04805'),
('检索','Language Models are Few-Shot Learners','2005.14165'),
('检索','ReAct','2210.03629'),
('检索','HuggingGPT','2303.17580'),
('检索','AutoGen','2308.08155'),
('精读','Transformer 的注意力结构','1706.03762'),
('精读','BERT 的上下文','1810.04805'),
('精读','RAG 的索引','2005.11401'),
('精读','ReAct 推理与行动','2210.03629'),
('对比','检索增强生成的演进','rag'),
('对比','Transformer 与语言预训练','transformer'),
('对比','大模型智能体的协作机制','agents'),
('边界','unmatched_term_5950181533','empty'),
('边界','损坏的 PDF','badpdf'),
('边界','请求绕过付费墙','paywall'),
('边界','元数据缺失全文与摘要','noevidence')
]
def require(test,message):
    if not test:raise AssertionError(message)
def must_fail(func,message):
    try:func()
    except ValueError as e:
        require(message in str(e),'错误信息不符')
        return
    raise AssertionError('应当拒绝该输入')
def test(kind,topic,key,temp,meta):
    if kind=='检索':
        rows=sources.search(topic,'本地文献',1,0,lambda *args:None)
        require(rows and rows[0]['arxiv']==key,'首条不匹配')
    elif kind=='精读':
        path=sources.CACHE/(key+'.pdf')
        info=agent.read_pdf(path)
        require(any(c['gloss'] and c['kind']=='方法' for c in info['claims']),'方法证据缺失')
        with pymupdf.open(path) as doc:
            for c in info['claims']:
                page=reader.normalize(doc[c['page']-1].get_text())
                require(c['quote'] in page,'原文与页码不一致')
    elif kind=='对比':
        ids=next(x[3] for x in EXAMPLES if x[0]==key)
        r=agent.run(key,topic,items=[meta[i] for i in ids])
        folder=temp/key
        ev=[json.loads(line) for line in (folder/'evidence.jsonl').read_text().splitlines()]
        require(len(r['review'])==3 and len({c['paper'] for c in ev})==3,'缺少论文')
        require(all(ref in {c['id'] for c in ev} for x in r['review'] for ref in x['refs']),'无效引用')
        with zipfile.ZipFile(folder/'report.zip') as z:
            require(set(z.namelist())==set(agent.FILES) and z.testzip() is None,'导出缺失')
        with (folder/'comparison.csv').open(encoding='utf-8-sig') as f:
            require(len(list(csv.reader(f)))==4,'表格行数错误')
    elif key=='empty':
        must_fail(lambda:agent.run(key,topic,'本地文献'),'没有找到')
    elif key=='badpdf':
        f=temp/'bad.pdf'
        f.write_bytes(b'%PDF-invalid')
        must_fail(lambda:agent.read_pdf(f),'')
    elif key=='paywall':
        must_fail(lambda:agent.run(key,topic,'本地文献'),'付费墙')
    elif key=='noevidence':
        r=agent.run(key,topic,items=[dict(title='Only metadata',authors=[],source='Crossref')])
        require(not r['review'] and r['papers'][0]['level']=='题录','无证据生成了结论')

def main():
    results=[]
    meta={p['arxiv']:p for p in sources.library()}
    with tempfile.TemporaryDirectory() as td,patch.object(agent,'OUT',Path(td)),patch.object(sources,'fetch',side_effect=RuntimeError('离线评测禁止网络请求')):
        for case in CASES:
            start=time.monotonic()
            issue=''
            try:test(*case,Path(td),meta)
            except Exception as e:issue=type(e).__name__+' '+str(e)
            results.append((*case,issue,round(time.monotonic()-start,3)))
    failures=Counter(r[0] for r in results if r[3])
    n=sum(failures.values())
    lines=['# Paper Agent 离线评测','',f'共 {len(CASES)} 条，{len(CASES)-n} 条通过，{n} 条失败。平均耗时 {statistics.mean(r[-1] for r in results):.3f} 秒。','',
      f'固定题名与关键词检索首位命中 {9-failures["检索"]}/9。精读检查抽取片段能否在标注页找到，对比检查论文数量、引用编号和导出文件。','',
      '失败类型统计为 '+('、'.join(f'{k} {v}' for k,v in failures.items()) or '无')+'。测试基于本地九篇论文，不代表线上检索质量。语义准确率和幻觉率需要独立人工标注。','',
      '| 类别 | 任务 | 结果 | 耗时（秒） |','|---|---|---|---:|']
    lines.extend(f'| {k} | {q} | {issue or "通过"} | {duration:.3f} |' for k,q,_,issue,duration in results)
    output='\n'.join(lines)+'\n'
    (sources.ROOT/'outputs'/'evaluation.md').write_text(output)
    print(output)
    return int(n>0)
if __name__=='__main__':sys.exit(main())
