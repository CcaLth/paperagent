"""Refresh bibliographic metadata for the three guided examples."""
from html.parser import HTMLParser
import json, re, time, urllib.request
from pathlib import Path

EXAMPLES = [
    ("rag","检索增强生成的演进","RAG、Self-RAG 与 CRAG 如何改进知识检索？",["2005.11401","2310.11511","2401.15884"]),
    ("transformer","Transformer 与语言预训练","从自注意力到 BERT 和 GPT-3，预训练范式发生了哪些变化？",["1706.03762","1810.04805","2005.14165"]),
    ("agents","大模型智能体的协作机制","ReAct、HuggingGPT 与 AutoGen 如何组织推理、反馈和协作？",["2210.03629","2303.17580","2308.08155"])
]
class Meta(HTMLParser):
    def __init__(self):
        super().__init__()
        self.m={}
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='meta': self.m.setdefault(a.get('name'),[]).append(a.get('content',''))

if __name__=='__main__':
    for _,_,_,ids in EXAMPLES:
        for i in ids:
            f=Path(__file__).parent/'data/meta'/(i+'.json')
            if f.exists(): continue
            try:
                u='https://arxiv.org/abs/'+i
                h=Meta()
                h.feed(urllib.request.urlopen(u,timeout=20).read().decode())
                m=h.m
                item=dict(title=m['citation_title'][0],authors=m['citation_author'],year=2000+int(i[:2]),abstract=' '.join(m.get('citation_abstract',m.get('description',['']))[0].split()),url=u,arxiv=i,source='arXiv',pdf='https://arxiv.org/pdf/'+i)
                print(item['title'],len(item['authors']),item['abstract'][:60],flush=True)
                f.write_text(json.dumps(item,ensure_ascii=False,indent=2))
            except Exception as e: print(i,e,flush=True)
            time.sleep(3.2)
