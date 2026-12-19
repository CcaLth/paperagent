"""Repeatable 3.7 lexical vs 4.0 graph evaluation on a public-paper fixture."""
import argparse
import json
import statistics
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
import pymupdf
import agent, agent_flow, close_reading, domains, knowledge, models, reader, sources

ROOT=Path(__file__).resolve().parent
FIXTURE=ROOT/'evaluation'
def corpus():
    raw=json.loads((FIXTURE/'cases.json').read_text())
    papers=[dict(p,arxiv=p['id'],source='arXiv',authors=[]) for p in raw['papers']]
    return raw,papers

def metric(ids,relevant,k):
    top=ids[:k]
    count=len(set(top)&set(relevant))
    return dict(precision=count/k,recall=count/len(relevant),hit=bool(count))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--metadata-only',action='store_true',help='skip PDF reading')
    args=parser.parse_args()
    raw,papers=corpus()
    results=[]
    with tempfile.TemporaryDirectory() as tmp:
        ck=Path(tmp)/'checkpoint.sqlite'
        for i,case in enumerate(raw['cases']):
            q=case['query'];k=len(case['relevant'])
            start=time.monotonic()
            baseline=sources.merge(papers,sources.translate(q),k)
            t_old=time.monotonic()-start
            start=time.monotonic()
            def offline_search(query,source,n,year,log):
                return sources.merge([p for p in papers if sources.score(query,p)>0],query,n,year)
            ctx=agent_flow.Context(models.Config('','',''))
            body=dict(topic=q,source='arXiv',n=k,confirm=True,model=False)
            with patch.object(sources,'search',side_effect=offline_search):
                graph=agent_flow.run_research('case-'+str(i),body,ctx,ck)
            t_new=time.monotonic()-start
            old_ids=[p['arxiv'] for p in baseline]
            new_ids=[p['arxiv'] for p in graph.get('candidates',[])]
            results.append(dict(query=q,expectedDomain=case['domain'],actualDomain=graph.get('domain'),
                baseline=metric(old_ids,case['relevant'],k),agent=metric(new_ids,case['relevant'],k),
                forbiddenFound=any(v in new_ids for v in case.get('forbidden',[])),
                baselineSeconds=round(t_old,4),agentSeconds=round(t_new,4),
                searchRounds=graph.get('searchRound'),calls=ctx.meter['calls'],topIds=new_ids[:k]))
    extraction=[]
    if not args.metadata_only:
        with patch.object(knowledge,'CACHE',FIXTURE/'pdfs'):
            for p in papers:
                file=FIXTURE/'pdfs'/(p['id']+'.pdf')
                if not file.is_file():continue
                started=time.monotonic()
                try:
                    parsed=agent.read_pdf(file)
                    pp=dict(p,local=file.name,key=p['id'],level='全文',claims=parsed['claims'])
                    quotes=parsed['claims']
                    with pymupdf.open(file) as doc:
                        verified=sum(c['quote'] in reader.normalize(doc[c['page']-1].get_text()) for c in quotes)
                    guide=close_reading.detail(pp,knowledge.paper_layout(pp)['reading'])
                    local=guide.get('localGuide',guide)
                    sections=local['sections']
                    extraction.append(dict(id=p['id'],title=p['title'],pages=parsed['pages'],claims=len(quotes),
                       exactPageClaims=verified,sections=len(sections),coveredSections=sum(bool(s['items']) for s in sections),
                       seconds=round(time.monotonic()-started,3)))
                except Exception as exc:extraction.append(dict(id=p['id'],error=str(exc)[:200]))
    def mean(key,field):return round(statistics.mean(r[key][field] for r in results),4)
    summary=dict(scope='固定公开论文语料上的离线相关性测试，P@R 使用每题已知相关论文数量作为 k',
                 cases=len(results),domainAccuracy=sum(r['expectedDomain']==r['actualDomain'] for r in results)/len(results),
                 baselinePrecision=mean('baseline','precision'),agentPrecision=mean('agent','precision'),
                 baselineRecall=mean('baseline','recall'),agentRecall=mean('agent','recall'),
                 negativeErrors=sum(r['forbiddenFound'] for r in results),
                 baselineMeanSeconds=round(statistics.mean(r['baselineSeconds'] for r in results),4),
                 agentMeanSeconds=round(statistics.mean(r['agentSeconds'] for r in results),4),
                 modelCalls=sum(r['calls'] for r in results),pdfs=len(extraction))
    report=dict(summary=summary,cases=results,extraction=extraction,
       limitations=['固定语料仅验证路由与相关性回归，不代表线上搜索质量。',
                    '本次未调用外部付费模型，语义引用准确率、实际 Token 成本需用独立标注集进行模型模式评测。'])
    (FIXTURE/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
