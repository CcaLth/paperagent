"""On-demand, local report downloads. No notes, credentials or source PDFs are embedded."""
import io, re, unicodedata, zipfile
from html import escape
from collections import OrderedDict
from reader import KINDS

OFFICE={'review.docx':'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'comparison.xlsx':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        'briefing.pptx':'application/vnd.openxmlformats-officedocument.presentationml.presentation',
        'review.pdf':'application/pdf','office.zip':'application/zip'}

def safe(text):
    return re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]','',str(text or ''))

def width(t):
    return sum(2 if unicodedata.east_asian_width(c) in 'FW' else 1 for c in t)

def place(c):
    return c['id']+'，'+('第 %d 页'%c['page'] if c.get('page') else '摘要')

def finding(x):
    return x['text']+'  ['+', '.join(x['refs'])+']'

def sections(r):
    yield 'title',r['query']
    yield 'meta',f"{r['created'][:10]}，{r['mode']}，共 {len(r['papers'])} 篇文献"
    yield 'heading','主要发现'
    for x in r['review']:yield 'body',finding(x)
    if not r['review']:yield 'body','未提取到可引用的研究结论。'
    yield 'heading','文献与原文证据'
    for i,p in enumerate(r['papers'],1):
        yield 'sub',f"P{i}   {p['title']}"
        names=p.get('authors') or []
        yield 'meta','，'.join(filter(None,[str(p.get('year') or ''),', '.join(names[:4])+(' 等' if len(names)>4 else ''),p['level'],p.get('doi') or p.get('url')]))
        if not p['claims']:yield 'body','未找到可引用片段。'
        for c in p['claims']:
            yield 'body',f"{c['kind']}  [{place(c)}]  {c['quote']}"

def word(r):
    from docx import Document
    from docx.shared import Pt, Inches, RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    d=Document()
    section=d.sections[0]
    section.page_width=Inches(8.5)
    section.page_height=Inches(11)
    section.left_margin=section.right_margin=section.top_margin=section.bottom_margin=Inches(1)
    styles={'title':('Title',18),'heading':('Heading 1',15),'sub':('Heading 2',13),'body':('Normal',12),'meta':('Caption',10)}
    for kind,(name,size) in styles.items():
        style=d.styles[name]
        style.font.name='Times New Roman'
        style.font.size=Pt(size)
        style.font.bold=kind in ['heading','title','sub']
        style.font.italic=False
        style.font.color.rgb=RGBColor.from_string('405758' if kind=='meta' else '111111')
        fonts=style.element.get_or_add_rPr().rFonts
        for a in list(fonts.attrib):
            if 'theme' in a.lower():del fonts.attrib[a]
        fonts.set(qn('w:eastAsia'),'宋体')
        for border in style.element.xpath('./w:pPr/w:pBdr/w:bottom'):border.set(qn('w:val'),'nil')
        pf=style.paragraph_format
        pf.line_spacing=1.1
        pf.space_before=Pt(12 if kind in ['heading','sub'] else 0)
        pf.space_after=Pt(6)
        pf.widow_control=True
        pf.keep_with_next=kind in ['heading','title','sub','meta']
    for kind,text in sections(r):d.add_paragraph(safe(text),style=styles[kind][0])
    footer=section.footer.paragraphs[0]
    footer.alignment=1
    field=OxmlElement('w:fldSimple')
    field.set(qn('w:instr'),'PAGE')
    footer._p.append(field)
    out=io.BytesIO()
    d.save(out)
    return out.getvalue()

def workbook(r):
    # Native inline strings keep formulas from running on untrusted titles and quotes.
    from xml.sax.saxutils import escape as xml
    sheets=OrderedDict()
    compare=[['编号','论文题名','年份','范围',*KINDS]]
    evidence=[['证据编号','文献','类别','页码','章节','原文','来源链接']]
    for i,p in enumerate(r['papers'],1):
        by={c['kind']:c for c in p['claims']}
        compare.append(['P'+str(i),p['title'],p.get('year'),p['level']]+[
            ((by[k].get('gloss') or by[k]['quote'])+' ['+by[k]['id']+']') if k in by else '未提取' for k in KINDS])
        for c in p['claims']:evidence.append([c['id'],p['title'],c['kind'],c['page'] or '摘要',c['section'],c['quote'],c.get('url')])
    for c in r.get('paragraphs',[]):
        evidence.append([c['id'],c['title'],c['kind'],c['page'] or '摘要',c['section'],c['quote'],c.get('url')])
    sheets['论文对比']=(compare,[10,38,10,12,48,48,48,46])
    sheets['原文证据']=(evidence,[15,34,10,10,24,85,42])
    if r.get('analysis'):
        fields=['背景','创新','方法','实验','不足','数据集','指标','结果']
        rows=[['编号','论文题名',*fields]]
        questions=[['方向','待验证问题','摘录线索','验证方案','论文依据']]
        for i,profile in enumerate(r['analysis']['profiles'],1):
            p=r['papers'][i-1]
            row=['P'+str(i),p['title']]
            for field in fields:
                c=profile.get(field)
                if not c:
                    row.append('未提取到相关证据')
                    continue
                labels='、'.join(c['labels'])
                row.append((labels+'  ' if labels else '')+(c['gloss'] or c['quote'])+'  ['+place(c)+']')
                evidence.append([c['id'],p['title'],field,c['page'] or '摘要',c['section'],c['quote'],p.get('url')])
            rows.append(row)
        for g in r['analysis']['gaps']:
            questions.append([g['title'],g['question'],g['reason'],g['design'],'、'.join(g['refs'])])
        sheets['精读与实验指标']=(rows,[10,35,40,40,48,44,48,42,42,46])
        if len(questions)>1:sheets['研究空白候选']=(questions,[20,42,56,58,30])
    ns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    rel='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    def rels(entries):
        return '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+''.join(f'<Relationship Id="rId{i}" Type="{rel}/{kind}" Target="{to}"/>' for i,(kind,to) in enumerate(entries,1))+'</Relationships>'
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('_rels/.rels',rels([('officeDocument','xl/workbook.xml')]))
        parts=[f'worksheets/sheet{j+1}.xml' for j in range(len(sheets))]
        z.writestr('xl/_rels/workbook.xml.rels',rels([('worksheet',part) for part in parts]+[('styles','styles.xml')]))
        z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'+''.join(f'<Override PartName="/xl/{file}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.{kind}+xml"/>' for file,kind in [('workbook','sheet.main'),('styles','styles')]+[(part[:-4],'worksheet') for part in parts])+'</Types>')
        z.writestr('xl/workbook.xml',f'<workbook xmlns="{ns}" xmlns:r="{rel}"><sheets>'+''.join(f'<sheet name="{s}" sheetId="{i}" r:id="rId{i}"/>' for i,s in enumerate(sheets,1))+'</sheets></workbook>')
        fonts=''.join(f'<font><sz val="{size}"/><color rgb="FF{color}"/><name val="Helvetica Neue"/>{bold}</font>' for size,color,bold in [(10,'203236',''),(14,'173A39','<b/>'),(10,'FFFFFF','<b/>')])
        fills='<fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'+''.join(f'<fill><patternFill patternType="solid"><fgColor rgb="FF{x}"/><bgColor indexed="64"/></patternFill></fill>' for x in ['32575B','EDF5F4'])
        styles=''.join(f'<xf numFmtId="0" fontId="{a}" fillId="{b}" borderId="0" xfId="0" applyAlignment="1" applyFont="1" applyFill="1"><alignment vertical="center" wrapText="1"/></xf>' for a,b in [(0,0),(1,0),(2,2),(0,3)])
        z.writestr('xl/styles.xml',f'<styleSheet xmlns="{ns}"><fonts count="3">{fonts}</fonts><fills count="4">{fills}</fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="4">{styles}</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')
        for num,(name,(rows,widths)) in enumerate(sheets.items(),1):
            end=chr(64+len(widths))
            body=[f'<worksheet xmlns="{ns}"><sheetPr><pageSetUpPr fitToPage="1"/></sheetPr><sheetViews><sheetView workbookViewId="0" showGridLines="0"><pane xSplit="2" ySplit="3" topLeftCell="C4" activePane="bottomRight" state="frozen"/></sheetView></sheetViews><cols>']
            for i,w in enumerate(widths,1):body.append(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>')
            body.append('</cols><sheetData>')
            for n,row in enumerate([[name+'    '+r['query']]]+rows,2):
                sty=1 if n==2 else 2 if n==3 else 3 if n%2==0 else 0
                ht=max(35,min(400,(width(str(row[0]))//110+1)*25)) if n==2 else 28 if n==3 else min(405,max(42,22+max(int(width(str(x))/(widths[j]*.8))*17 for j,x in enumerate(row))))
                body.append(f'<row r="{n}" ht="{ht}" customHeight="1">')
                for j,x in enumerate(row):
                    kind,data=('n',f'<v>{x}</v>') if type(x)==int else ('inlineStr','<is><t xml:space="preserve">'+xml(safe(x)[:32000])+'</t></is>')
                    body.append(f'<c r="{chr(65+j)}{n}" t="{kind}" s="{sty}">{data}</c>')
                body.append('</row>')
            body.append(f'</sheetData><autoFilter ref="A3:{end}{len(rows)+2}"/><mergeCells count="1"><mergeCell ref="A2:{end}2"/></mergeCells><pageMargins left="0.3" right="0.3" top="0.4" bottom="0.4" header="0.15" footer="0.15"/><pageSetup paperSize="8" orientation="landscape" fitToWidth="1" fitToHeight="0"/></worksheet>')
            z.writestr(f'xl/worksheets/sheet{num}.xml',''.join(body))
    return out.getvalue()

def lines(text,limit):
    result=[]
    buf=''
    for part in re.findall(r'[a-zA-Z0-9]+\s*|.',safe(text).replace('\n',' ')):
        if width(buf+part)>limit and buf:
            result.append(buf.strip())
            buf=''
        while width(part)>limit:
            result.append(part[:limit]);part=part[limit:]
        buf+=part
    if buf.strip():result.append(buf.strip())
    return result

def slides(r):
    from pptx import Presentation
    from pptx.util import Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import MSO_ANCHOR,MSO_AUTO_SIZE
    d=Presentation()
    d.slide_width,d.slide_height=Pt(960),Pt(540)
    def add(dark=False):
        slide=d.slides.add_slide(d.slide_layouts[6])
        fill=slide.background.fill
        fill.solid()
        fill.fore_color.rgb=RGBColor.from_string('103D3B' if dark else 'F8FAF9')
        return slide
    def text(slide,title,x,y,w,h,size,color='152F31',bold=False):
        frame=slide.shapes.add_textbox(Pt(x),Pt(y),Pt(w),Pt(h)).text_frame
        frame.auto_size=MSO_AUTO_SIZE.NONE
        frame.vertical_anchor=MSO_ANCHOR.TOP
        frame.margin_top=frame.margin_bottom=frame.margin_left=frame.margin_right=0
        frame.word_wrap=False
        frame.text=safe(title)
        for para in frame.paragraphs:
            para.line_spacing=Pt(size*1.35)
            para.space_after=Pt(0)
            para.font.name='Arial'
            from pptx.oxml.xmlchemy import OxmlElement
            east=OxmlElement('a:ea')
            east.set('typeface','PingFang SC')
            para.font._element.append(east)
            para.font.size=Pt(size)
            para.font.bold=bold
            para.font.color.rgb=RGBColor.from_string(color)
    def short(s,limit,rows):
        a=lines(s,limit)
        return '\n'.join(a[:rows])+('…' if len(a)>rows else '')
    slide=add(True)
    text(slide,'PAPER AGENT     /     文献研读',58,54,840,28,15,'94DFCB',True)
    text(slide,short(r['query'],33,4),56,130,850,249,41,'FFFFFF',True)
    text(slide,f"{r['created'][:10]}     {len(r['papers'])} 篇论文     {r['mode']}",58,445,830,40,17,'BBE8DE')
    def body(title,category,content,footer,source):
        pieces=lines(content,68) or ['暂无可引用内容']
        for pos in range(0,len(pieces),9):
            slide=add()
            text(slide,category+('（续）' if pos else ''),52,32,850,27,15,'08786B',True)
            text(slide,short(title,50,2),50,76,854,89,27,'143633',True)
            text(slide,'\n'.join(pieces[pos:pos+9]),52,178,854,263,20)
            text(slide,short(footer,101,2),52,466,805,54,13,'426461')
            text(slide,str(len(d.slides)),892,467,48,27,14,'08786B',True)
            slide.notes_slide.notes_text_frame.text=safe(source)
    ev={c['id']:c for c in [*(c for p in r['papers'] for c in p['claims']),*r.get('paragraphs',[])]}
    for x in r['review']:
        cited=[ev[k] for k in x['refs'] if k in ev]
        if not cited:continue
        body(cited[0]['title'] if len(set(c['paper'] for c in cited))==1 else r['query'],'主要发现',x['text'],
             '    '.join(place(c) for c in cited),'\n'.join(f"{place(c)}  {c['title']}\n{c['quote']}\n{c.get('url','')}" for c in cited))
    for i,p in enumerate(r['papers'],1):
        c=next((x for x in p['claims'] if x['kind']=='实验'),None)
        if c or not p['claims']:
            body(p['title'],f"P{i}    实验设置与结果" if c else f"P{i}    题录",c['quote'] if c else '未提取到可核对的原文证据。',
                place(c) if c else p['source'],(c or p).get('url',''))
    out=io.BytesIO()
    d.save(out)
    return out.getvalue()

def pdf(r):
    import pymupdf
    doc=pymupdf.open()
    page=None
    y=800
    for kind,title in sections(r):
        size={'title':20,'heading':16,'sub':13,'body':11,'meta':10}[kind]
        rows=lines(title,int(475/(size*.65)))
        if y+size*1.65*(min(3,len(rows))+(2 if kind in ['sub','heading','meta'] else 0))>775:y=800
        for row in rows:
            if y+size*1.65>775:
                page=doc.new_page(width=595,height=842)
                y=49
                page.insert_text((52,806),'Paper Agent     /     '+str(len(doc)),fontname='helv',fontsize=9,color=(.29,.42,.41))
            y+=size*1.55
            # Place Latin and CJK runs separately so PDF readers get searchable text.
            x=52
            for token in re.findall(r'[\x20-\x7e]+|[^\x20-\x7e]+',row):
                name='helv' if token.isascii() else 'china-s'
                page.insert_text((x,y),token,fontname=name,fontsize=size,color=(.03,.37,.34) if kind in ('heading','sub') else (.1,.16,.17))
                x+=pymupdf.get_text_length(token,fontname=name,fontsize=size)
        y+=8
    content=doc.tobytes(garbage=3,deflate=True)
    doc.close()
    return content

def export(r,name):
    builders={'review.docx':word,'comparison.xlsx':workbook,'briefing.pptx':slides,'review.pdf':pdf}
    if name in builders:return builders[name](r)
    if name!='office.zip':raise ValueError('无效的导出格式')
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for filename,builder in builders.items():z.writestr(filename,builder(r))
    return out.getvalue()
