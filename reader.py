"""Run the PDF parser in an isolated process (PyMuPDF is not thread safe)."""
import json, re, sys, unicodedata
from pathlib import Path
import pdf_layout

KINDS=['贡献','方法','实验','局限']
HINTS=[
 r'\b(?:we (?:apply our approach|also present|introduce|present|propose|explore|develop|show|demonstrate|release)|our (?:work|contributions?|paper)|this (?:paper|study) (?:proposes|introduces|presents))\b|本文|首次提出|本研究',
 r'\b(?:we (?:use|design|train|construct|adopt|combine|employ|apply|implement|build|utilize|introduce)|our (?:framework|method|approach|system|model)|consists? of|is designed to|is trained|architecture|is based on|we pre-train)\b|采用|方法|设计|构建|引入|通过',
 r'\b(?:achieves?|outperforms?|improves? (?:over|on|by)|experiments? (?:on|show|demonstrate)|results (?:show|demonstrate|indicate)|we (?:evaluate|test|compare)|evaluated on|accuracy of|evaluations? on|state-of-the-art results|we show that|empirical studies|bleu|f1 score)\b|准确率|实验|数据集|结果表明|评估',
 r'\b(?:our (?:approach|system|model|method|work|framework|study) (?:is (?:limited|unable)|does not|cannot|fails|still|suffers)|a limitation of|limitations? (?:of|is|are)|we (?:leave|were unable)|future work|remains? (?:a challenge|unexplored|unclear))\b|局限|未来工作|有待|不足之处'
]
GUIDE={
'2005.11401':('dense vector index of wikipedia','RAG 将预训练的序列到序列模型与维基百科稠密向量索引结合，用神经检索器访问外部知识。'),
'2310.11511':('reflection tokens','Self-RAG 让模型按需检索，并用反思标记评估检索到的段落和自身的生成内容。'),
'2401.15884':('lightweight retrieval evaluator','CRAG 用轻量评估器判断检索质量，根据置信度触发不同的知识检索操作。'),
'1706.03762':('based solely on attention','Transformer 以注意力机制为核心，去掉了循环和卷积结构。'),
'1810.04805':('left and right context','BERT 在每一层同时利用左右文，从无标注文本中预训练双向表示。'),
'2005.14165':('without any gradient updates','GPT-3 在少样本评估中通过文本接收任务和示例，无需更新梯度或微调。'),
'2210.03629':('interleaved manner','ReAct 将推理过程与面向任务的动作交替组织，让模型能在行动中获取新信息。'),
'2303.17580':('task planning when','HuggingGPT 用 ChatGPT 分解任务，按功能选择外部模型执行子任务，再汇总结果。'),
'2308.08155':('can converse with each other','AutoGen 将协作组织成多个智能体之间的对话，共同完成任务。')
}
def normalize(s):
    s=unicodedata.normalize('NFKC',s).replace('\xad','')
    s=re.sub(r'(?<=[a-z])-\s*\n(?=[a-z])','',s)
    s=re.sub(r'(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])','',s)
    return ' '.join(s.split())

ABBREVIATION = re.compile(
    r'(?<!\w)(?:e\.g|i\.e|et\s+al|viz|cf|figs?|eqs?|secs?|refs?|vol|pp|no|dr|prof|vs|approx|resp)\.$'
    r'|(?<!\w)[A-Z]\.$', re.I)
BOUNDARY = re.compile(r'[。！？]|[.!?](?=["”’)\]]*(?:\s|$))')
TRANSITION = re.compile(
    r'\b(?:in (?:this|the (?:next|following|previous)) (?:section|chapter|subsection|appendix)|'
    r'we (?:then |next |now )?(?:introduce|describe|present|discuss) each\b|'
    r'(?:this|the) (?:paper|article|survey) is (?:organized|structured)|'
    r'the remainder of (?:the|this) (?:paper|article)|as follows in section|'
    r'to conclude (?:this|the) (?:paper|article|survey)|'
    r'we (?:underscore|highlight|discuss) the current research gaps.{0,90}research directions)\b|'
    r'本文(?:结构|组织)如下|本节(?:将|依次)|(?:下一节|下文)将', re.I)
FIRST_PARTY = re.compile(
    r'\b(?:we (?:also |newly )?(?:propose|introduce|present|design|develop|construct|release|'
    r'evaluate|report|find|observe|prove|show|demonstrate|derive)|'
    r'our (?:method|model|algorithm|approach|framework|results?|experiments?|dataset|benchmark|analysis|proof)|'
    r'this (?:paper|work|study) (?:proposes|introduces|presents|develops|shows))\b|'
    r'(?:本文|本研究|我们)(?:首次|进一步)?(?:提出|设计|构建|证明|推导|报告|评估|发布|发现|验证)', re.I)
RELATED = re.compile(
    r'\b(?:et\s+al\.|prior work|previous (?:study|work)|previous studies|existing (?:study|work|methods)|'
    r'other (?:studies|works|methods))\b|已有研究|前人工作|其他研究', re.I)


def sentence_spans(text):
    """Return exact spans so punctuation fixes never change quoted text."""
    start = 0
    for boundary in BOUNDARY.finditer(text):
        end = boundary.end()
        if boundary.group() == '.':
            if ABBREVIATION.search(text[max(start, end-28):end]):
                continue
            if re.search(r'\d\.$', text[max(start, end-2):end]) and re.match(r'\s*\d', text[end:]):
                continue
        if boundary.group() in '.!?':
            while end < len(text) and text[end] in '"”’)]':
                end += 1
            if not re.match(r'\s*(?:[A-Z0-9(\[•]|[\u4e00-\u9fff]|$)', text[end:]):
                continue
        yield start, end
        start = end
    if start < len(text):
        yield start, len(text)


def usable_sentence(text):
    if not re.search(r'[.!?。！？]["”’)\]]*$', text):
        return False
    if any(text.count(a) != text.count(b) for a,b in [('(',')'),('（','）'),('[',']')]):
        return False
    if TRANSITION.search(text) or re.search(
        r'^\s*(?:fig(?:ure)?\.?|table|algorithm)\s+\d|^(?:index terms|keywords|arXiv:|'
        r'copyright|all rights reserved|published as a conference|IEEE TRANSACTIONS)|'
        r'\S+@\S+|�|(?:\d+(?:\.\d+)?\s+){5}',text,re.I):
        return False
    # Mid-clause fragments are common at page, column and table boundaries.
    if not re.search(r'[\u4e00-\u9fff]',text):
        if re.match(r'^[a-z]|\d+[A-Z]|^[)\],:;.]',text) or len(text.split())<6:
            return False
    return True


def sentences(text):
    for start,end in sentence_spans(text):
        s=text[start:end].strip(' •\n')
        if 12<=len(s)<=720 and usable_sentence(s):
            yield s
def extract(chunks,aid=None):
    ranked=[[] for _ in KINDS]
    hint,summary=GUIDE.get(aid,('',''))
    for page,sec,txt in chunks:
        if re.search(r'^([\d.]+ )?(references|bibliography|参考文献)',sec,re.I):continue
        for s in sentences(txt):
            for k,pattern in enumerate(HINTS):
                guided=bool(k==1 and hint and hint in s.lower())
                if not guided and not re.search(pattern,s,re.I):continue
                if k==0 and not FIRST_PARTY.search(s):continue
                if k in (0,1,2) and RELATED.search(s) and not FIRST_PARTY.search(s) and not guided:continue
                if re.search(r'(?:in |see |in the following )(?:section|appendix|chapter|paragraph|figure)\b|下文|后文|如下所示',s,re.I): continue
                if k==3 and not re.search('limitation|discussion|局限',sec,re.I) and re.search('limitation (?:is|of)',s,re.I):continue
                score=3*bool(re.match(pattern,s,re.I))+2*(sec.lower() in ['abstract','摘要'])-len(s)/400
                if k==2:score+=3*bool(re.search(r'\d+%|BLEU|F1|accuracy|benchmark|dataset|数据集',s,re.I))
                if k==3:score+=6*bool(re.search('limitation|discussion|局限',sec,re.I))
                if not re.search(r'[.。!?！]$',s):score-=5
                if re.search('https?://|\S+@|\d+\.\d+\s+\d+\.\d+',s):score-=6
                if sec.lower() in ('abstract','摘要') and k!=3:score+=4
                if re.search(r'appendix|figure|we introduce these|below we|more discussion|^\d+ |prompts used',s,re.I):score-=5
                if k==0 and re.search('propose|present|introduce|contribution',s,re.I):score+=2
                if k==1 and re.search(r'framework|method|model|approach|architecture|algorithm|module|方法|模型',s,re.I):score+=2
                if k==1 and re.search(r'splits?|training set|dataset',s,re.I):score-=2
                if page:score-=min(page/8,4)
                if k==3 and re.search('related work|background|相关工作',sec,re.I):continue
                if re.search(r'(?:[Ss]ection|[Ff]ig\.)\s*\d',s):score-=5
                if guided:score+=50
                ranked[k].append((score,dict(kind=KINDS[k],page=page,section=sec,quote=s,gloss=summary if guided else '')))
    used=set()
    output=[]
    for k in [1,0,2,3]:
        for _,item in sorted(ranked[k],key=lambda pair:-pair[0]):
            if item['quote'] not in used:
                output.append(item)
                used.add(item['quote'])
                break
    return sorted(output,key=lambda x:KINDS.index(x['kind']))
HEADING = re.compile(r'^(?:(?:\d+(?:\.\d+)*|[IVXLCDM]+|[A-Z])(?:[.)]|\s)+)',re.I)
STANDARD_HEADING = re.compile(
    r'abstract|introduction|background|related work|(?:materials and )?methods?|'
    r'architecture|experiments?|results|evaluation|discussion|conclusions?|'
    r'limitations?(?: and future (?:work|directions))?|challenges(?: and future directions)?|'
    r'future (?:work|directions)|appendix(?:\s+[A-Z0-9.]+)?|supplementary (?:material|results)|references|bibliography|acknowledg\w+|'
    r'摘要|引言|背景|相关工作|方法|实验|评测|结果|讨论|结论|局限|未来工作|参考文献', re.I)


def reading_blocks(document, layouts=None):
    """Track visible headings while retaining contiguous, page-bounded PDF text blocks."""
    from collections import Counter

    toc = {}
    for _, name, page in document.get_toc():
        toc.setdefault(page,set()).add(normalize(name).casefold())
    pages = []
    margins = Counter()
    for page in document:
        blocks = []
        page_layout=layouts[page.number] if layouts is not None else pdf_layout.reading_order(
            pdf_layout.page_blocks(page)[0],page.rect.width)
        for block in page_layout:
            if not block.get('lines'):
                continue
            top, bottom = block['bbox'][1], block['bbox'][3]
            edge = top < min(45,page.rect.height*.06) or bottom > page.rect.height*.95
            lines = [''.join(span['text'] for span in line['spans']).strip() for line in block['lines']]
            lines = [line for line in lines if line]
            if not lines:
                continue
            margin_key = re.sub(r'\d+', '#', normalize(' '.join(lines))).casefold() if edge else ''
            if margin_key:
                margins[margin_key] += 1
            bold = any(span['flags']&16 for span in block['lines'][0]['spans'])
            blocks.append((lines, margin_key, bold))
        pages.append(blocks)
    section = '正文'
    for number, blocks in enumerate(pages,1):
        known = toc.get(number,())
        for lines, margin_key, bold in blocks:
            if margin_key and (margins[margin_key]>=2 or margin_key=='#'):
                continue
            # Some publishers render the abstract heading and first sentence in one line.
            first = normalize(lines[0])
            inline = re.match(r'^(abstract|摘要)\s*[—–:：-]\s*(.*)',lines[0],re.I)
            title = HEADING.sub('',first).strip()
            taken = 1
            if bold and len(lines)>1 and re.fullmatch(r'\d+(?:\.\d+)*\.?|[IVXLCDM]+\.',first):
                following = normalize(lines[1])
                plausible = len(lines)==2 and len(following)<=75 and (
                    following.isupper() or (len(following.split())>=2 and not re.search('[.!?]$',following)))
                if plausible or STANDARD_HEADING.fullmatch(following) or following.casefold() in known:
                    title = following
                    taken = 2
            if inline:
                section='Abstract'
                lines=[inline[2],*lines[1:]]
            elif taken==2 or STANDARD_HEADING.fullmatch(title) or title.casefold() in known:
                section=title
                lines=lines[taken:]
            elif bold and title != first and 2<=len(title.split())<=10 and len(lines)==1 and not re.search(r'[.:!?]',title):
                section=title
                continue
            content=normalize('\n'.join(lines))
            if len(content)>=24 and not re.match(r'(?:index terms|keywords|arXiv:|©)',content,re.I) and not pdf_layout.CAPTION.match(content):
                yield number,section,content


def parse(path,segments=False,reading=False,layout=False):
    import pymupdf
    with pymupdf.open(path) as d:
        if d.needs_pass: raise ValueError('PDF 受密码保护')
        if not d.is_pdf or not len(d): raise ValueError('无效 PDF')
        layouts=[]
        visuals=[]
        ocr_pages=[]
        unreadable=[]
        for page in d:
            blocks, ocr, failed = pdf_layout.page_blocks(page)
            if ocr:ocr_pages.append(page.number+1)
            if failed:unreadable.append(page.number+1)
            blocks=pdf_layout.reading_order(blocks,page.rect.width)
            layouts.append(blocks)
            if segments or reading or layout:
                # PyMuPDF may emit table-detector diagnostics; keep worker stdout JSON-only.
                from contextlib import redirect_stdout
                with redirect_stdout(sys.stderr):
                    visuals.extend(pdf_layout.visual_regions(page,blocks))
        sec='正文'
        chunks=[]
        # Match section titles in reading order. A page can contain multiple TOC entries.
        toc={}
        for level,name,number in d.get_toc():
            if level<=2 and number>0:
                toc.setdefault(number,set()).add(normalize(name).casefold())
        for n,blocks in enumerate(layouts):
            lines=[]
            heads=set()
            for block in blocks:
                for line in block.get('lines',[]):
                    t=''.join(span['text'] for span in line['spans']).strip()
                    if t:lines.append(t)
                    if any(span['flags'] & 16 for span in line['spans']):heads.add(len(lines)-1)
            buf=[]
            for ix,line in enumerate(lines):
                if normalize(line).casefold() in toc.get(n+1,()) or STANDARD_HEADING.fullmatch(line) or (ix in heads and re.fullmatch(r'[1-9]\d?(?:\.\d+)*\.?\s+[A-Z][^.!?]{2,54}',line)) or (ix+1 in heads and re.fullmatch(r'[1-9]\d?(?:\.\d+)*',line) and ix+1<len(lines) and re.fullmatch(r'[A-Z][^.!?]{2,48}',lines[ix+1])):
                    if buf:chunks.append((n+1,sec,normalize('\n'.join(buf))))
                    buf=[]
                    sec=line if re.search('[A-Za-z\u4e00-\u9fff]',line) else line+' '+lines[ix+1]
                elif not (ix and sec==lines[ix-1]+' '+line):buf.append(line)
            if buf:chunks.append((n+1,sec,normalize('\n'.join(buf))))
        if layout or segments or reading:
            structured=list(pdf_layout.visual_passages(visuals))
            paragraphs=list(reading_blocks(d,layouts))
            result=dict(segments=sorted([*chunks,*structured],key=lambda row:row[0]),
                        reading=sorted([*paragraphs,*structured],key=lambda row:row[0]),
                        visuals=visuals,ocrPages=ocr_pages,unreadablePages=unreadable,pages=len(d))
            if layout:return result
            return result['reading' if reading else 'segments']
        if sum(len(c[2]) for c in chunks)<30:raise ValueError('未发现可读文字，本地 OCR 未能识别该扫描件')
        claims=extract(chunks,Path(path).stem)
        pages={c['page']:normalize(d[c['page']-1].get_text()) for c in claims}
        for c in claims:
            page=c['page']
            c['verified']=c['quote'] in pages[page] or (page in ocr_pages and
                c['quote'] in normalize('\n'.join(pdf_layout.block_text(b) for b in layouts[page-1])))
            if page in ocr_pages:c['ocr']=True
        return dict(pages=len(d),ocrPages=ocr_pages,unreadablePages=unreadable,
                    title=normalize(d.metadata.get('title') or ''),claims=claims,preview=next((t[:480] for _,s,t in chunks if s.lower() in ('摘要','abstract')),chunks[0][2][:380]))

def cli(args):
    if '--crop' in args:
        index=args.index('--crop')
        return pdf_layout.render_region(args[0],int(args[index+1]),json.loads(args[index+2]))
    return parse(args[0],segments='--segments' in args,reading='--reading' in args,layout='--layout' in args)

if __name__=='__main__':
    try:print(json.dumps(cli(sys.argv[1:])))
    except Exception as e:print(json.dumps(dict(error=str(e)[:100])))
