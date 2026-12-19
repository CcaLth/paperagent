"""Research-domain routing independent of paper genre."""
import re

GENERAL='general'
RULES={
    'embedded':r'\b(?:stm32\w*|esp32\w*|microcontrollers?|embedded systems?|firmware|rtos|cortex[- ]m\w*|i2c|spi|uart)\b|嵌入式|单片机|微控制器|固件|外设',
    'control':r'\b(?:automatic control|control systems?|model predictive control|pid controller|lyapunov|state[- ]space|feedback control|robust control|sliding mode)\b|自动控制|控制系统|模型预测控制|李雅普诺夫|滑模控制|反馈控制|控制律',
    'electronics':r'\b(?:power electronics|switching converters?|inverters?|buck converters?|circuit design|electronic engineering|amplifiers?|analog circuits?|semiconductors?)\b|电子工程|电力电子|电路|逆变器|转换器|放大器',
    'rag':r'\b(?:retrieval[- ]augmented generation|agentic rag|self[- ]rag|rag|retrieval augmented)\b|检索增强生成|检索增强',
    'vision':r'\b(?:computer vision|object detection|image segmentation|visual perception|vision transformer|image generation|multimodal|video diffusion)\b|计算机视觉|目标检测|图像分割|视觉感知|多模态|图像生成|扩散模型',
    'llm':r'\b(?:large language models?|llms?|ai agents?|agentic|multi[- ]agent|language models?|transformer|prompt engineering)\b|大语言模型|大模型|智能体|语言模型',
}
LABELS={'embedded':'嵌入式与 STM32','control':'自动控制','electronics':'电子工程','rag':'RAG 与信息检索','vision':'计算机视觉','llm':'LLM 与 AI Agent',GENERAL:'综合研究'}
TERMS={
    'embedded':('embedded system microcontroller','firmware hardware implementation','real-time performance evaluation'),
    'control':('control system controller','stability analysis','experimental validation'),
    'electronics':('electronic circuit','hardware topology','measurement efficiency'),
    'rag':('retrieval augmentation','retrieval evaluation','grounded generation'),
    'vision':('visual recognition architecture','benchmark evaluation','ablation study'),
    'llm':('language model agent','methods architecture','benchmark evaluation'),
    GENERAL:('methods','evaluation','survey'),
}
PREFERRED={
    'embedded':['OpenAlex','Semantic Scholar','Crossref','arXiv'],
    'control':['OpenAlex','Crossref','Semantic Scholar','arXiv'],
    'electronics':['OpenAlex','Crossref','Semantic Scholar','arXiv'],
    'rag':['arXiv','OpenAlex','Semantic Scholar','Crossref'],
    'vision':['arXiv','OpenAlex','Semantic Scholar','Crossref'],
    'llm':['arXiv','OpenAlex','Semantic Scholar','Crossref'],
    GENERAL:['OpenAlex','arXiv','Semantic Scholar','Crossref'],
}
CONFLICTS={
    'embedded':r'scanning tunneling microscopy|scanning probe microscop|\bSTM tip\b|spatiotemporal and motion encoding|原子力显微镜|扫描隧道显微',
}
def identify(text):
    return next((key for key,pattern in RULES.items() if re.search(pattern,text,re.I)),GENERAL)

def paper_domain(paper):
    # Title evidence leads; abstract disambiguates general titles.
    title=paper.get('title') or ''
    identified=identify(title)
    return identified if identified!=GENERAL else identify((paper.get('abstract') or '')[:4000])

def unrelated(domain,paper):
    text=(paper.get('title') or '')+' '+(paper.get('abstract') or '')[:3000]
    return bool(domain in CONFLICTS and re.search(CONFLICTS[domain],text,re.I) and
                not re.search(RULES[domain],text,re.I))
