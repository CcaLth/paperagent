"""Typed LangChain tools that reuse the existing parser and search/index adapters."""
from langchain_core.tools import tool
import sources,agent,knowledge

@tool
def search_papers(query:str,provider:str,count:int=10,minimum_year:int=0)->list[dict]:
    """Search one allowed scholarly provider (arXiv, OpenAlex, Semantic Scholar, Crossref, or 本地文献)."""
    if provider not in (*sources.SOURCES,'综合检索','本地文献'):raise ValueError('未知检索来源')
    return sources.search(query,provider,max(1,min(count,30)),minimum_year,lambda *args:None)

@tool
def citation_papers(paper:dict,direction:str)->list[dict]:
    """Expand a known paper through references or citations."""
    if direction not in ('references','citations'):raise ValueError('引文方向无效')
    return sources.expand(paper,direction)

@tool
def read_paper(paper:dict)->dict:
    """Parse an authorized local or publicly available scholarly PDF and extract original evidence."""
    return agent.study(paper,lambda *args:None)

@tool
def retrieve_evidence(query:str,keys:list[str],limit:int=12)->list[dict]:
    """Retrieve page-linked evidence only from the specified indexed papers."""
    return knowledge.retrieve(query,keys,limit=max(1,min(limit,30)),per_page=1,neighbors=True)
