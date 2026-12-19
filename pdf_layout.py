"""Page-local layout recovery and visual evidence. Coordinates are PDF points."""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

CAPTION = re.compile(
    r'^(?P<label>(?:fig(?:ure)?\.?|table|algorithm|图|表|算法)\s*(?:[A-Z]?\d+(?:[.\-]\d+)*|[IVXLCDM]+))(?=\s|[.:：]|$)',
    re.I)
STRUCTURED = re.compile(r'^(?:表格原文|图注原文|算法原文|公式原文) · ')
NUMERIC = re.compile(r'(?<!\w)[+-]?\d+(?:\.\d+)?%?(?!\w)')
MATH = re.compile(r'[=≈≠≤≥∑∏∫√∞∂∇∈⊂⊆→±×÷]|[α-ωΑ-Ω]')
TIMEOUT = 900

def numeric_value(text):
    text=text.strip()
    if text.startswith('(') and text.endswith(')'):text=text[1:-1]
    return bool(re.fullmatch(r'[+-]?\d+(?:[.,]\d+)?%?(?:\s*(?:±|[·×])\s*\d+(?:\.\d+)?(?:\^\(\d+\))?%?)?',
                             text))


def ocr_helper():
    bundled = Path(sys.executable).parent / 'PaperOCR'
    source = Path(__file__).parent / '.pack' / 'PaperOCR'
    return next((path for path in (bundled, source) if path.is_file()), None)


def page_blocks(page):
    """Preserve line geometry; OCR sparse raster pages using macOS Vision."""
    blocks = [b for b in page.get_text('dict', flags=0)['blocks'] if b.get('lines')]
    text = ''.join(s['text'] for b in blocks for line in b['lines'] for s in line['spans'])
    characters=sum(c.isalnum() for c in text)
    if characters>=180:
        return blocks, False, False
    images=page.get_image_info()
    image_coverage=max((_area(page.rect & type(page.rect)(image['bbox'])) for image in images),default=0)
    if characters>=24 and image_coverage<page.rect.width*page.rect.height*.65:
        return blocks,False,False
    helper = ocr_helper()
    if not helper or not images:
        return blocks, False, bool(images and characters<24)
    try:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'page.png'
            page.get_pixmap(dpi=180, alpha=False).save(path)
            process = subprocess.run([str(helper), str(path)], check=True,
                                     capture_output=True, timeout=90)
            lines = json.loads(process.stdout)
        recovered = []
        for line in lines:
            x, y, w, h = line['bbox']
            # Vision's origin is bottom-left, PDF's is top-left.
            bbox = (x*page.rect.width, (1-y-h)*page.rect.height,
                    (x+w)*page.rect.width, (1-y)*page.rect.height)
            recovered.append(dict(bbox=bbox, lines=[dict(bbox=bbox, spans=[
                dict(text=line['text'], flags=0, bbox=bbox)])]))
        recovered_length=sum(c.isalnum() for line in lines for c in line['text'])
        if recovered_length<=characters and characters>=24:
            return blocks,False,False
        return (recovered or blocks), bool(recovered), not bool(recovered)
    except (OSError, ValueError, subprocess.SubprocessError):
        return blocks, False, True


def block_text(block):
    return '\n'.join(''.join(s['text'] for s in line['spans']).strip()
                     for line in block['lines']).strip()

def equation_text(block):
    lines=[]
    for line in block['lines']:
        spans=line['spans']
        if not spans:continue
        base=max(spans,key=lambda span:span.get('size',0))
        baseline=base.get('origin',(0,0))[1]
        size=base.get('size',0)
        pieces=[]
        for span in spans:
            text=span['text']
            shift=span.get('origin',(0,baseline))[1]-baseline
            if span['flags']&1:
                text='^('+text+')'
            elif size and span.get('size',size)<size*.85 and shift>size*.12:
                text='_('+text+')'
            pieces.append(text)
        lines.append(''.join(pieces))
    return '\n'.join(lines)


def reading_order(blocks, width):
    """Reorder confident two-column bands; full-width blocks divide those bands."""
    if len(blocks) < 3:
        return blocks
    center = width/2
    left, right, wide = [], [], []
    for block in blocks:
        x0, _, x1, _ = block['bbox']
        if x1 <= center+width*.025 and x0 < center-width*.10:
            left.append(block)
        elif x0 >= center-width*.025 and x1 > center+width*.10:
            right.append(block)
        else:
            wide.append(block)
    if not left or not right:
        return blocks
    # Require vertical overlap between both columns, avoiding title/footnote layouts.
    if max(min(b['bbox'][1] for b in left), min(b['bbox'][1] for b in right)) >= min(
            max(b['bbox'][3] for b in left), max(b['bbox'][3] for b in right)):
        return blocks
    key = lambda b: (b['bbox'][1], b['bbox'][0])
    result = []
    for divider in sorted(wide, key=key):
        cutoff = divider['bbox'][1]
        for lane in (left, right):
            before = [b for b in lane if b['bbox'][1] < cutoff]
            result.extend(sorted(before, key=key))
            lane[:] = [b for b in lane if b['bbox'][1] >= cutoff]
        result.append(divider)
    return result + sorted(left, key=key) + sorted(right, key=key)


def clean_cell(value):
    return ' '.join((value or '').split())


def is_structure(section):
    return bool(STRUCTURED.match(section))

def table_label(caption):
    match=CAPTION.match(caption)
    return match.group('label') if match else '表格'

def visual_heading(item):
    labels={'table':'表格原文','figure':'图注原文','algorithm':'算法原文','equation':'公式原文'}
    return labels[item['kind']]+' · '+item['caption'][:160]


def table_passages(item):
    rows = item.get('rows', [])
    if not rows:
        return []
    label = table_label(item['caption'])
    headers = rows[0]
    has_header=not any(numeric_value(cell) for cell in headers[1:] if cell)
    result = []
    for row in rows[1:] if has_header else rows:
        if '跨列 / 未对齐' in headers and row[headers.index('跨列 / 未对齐')]:
            continue
        # Repeat actual column headers so independent retrieval keeps the metric and dataset.
        cells = [f'{header}: {cell}' if header and has_header and sum(bool(c) for c in row)>1 else cell
                 for header, cell in zip(headers, row) if cell]
        if cells:
            result.append(f'{label} | ' + ' | '.join(cells))
    return result


def _caption_kind(label):
    lower = label.lower()
    return ('table' if lower.startswith(('table', '表')) else
            'algorithm' if lower.startswith(('algorithm', '算法')) else 'figure')


def _distance(a, b):
    return max(0, a.y0-b.y1, b.y0-a.y1)+abs((a.x0+a.x1)-(b.x0+b.x1))*.1

def _area(rect):
    return max(0,rect.width)*max(0,rect.height)

def _table_candidates(page, **options):
    import pymupdf as fitz
    return [(fitz.Rect(table.bbox),[[clean_cell(c) for c in row] for row in table.extract()])
            for table in page.find_tables(**options).tables]

def _row_quality(rows):
    return sum(sum(bool(cell) for cell in row)>=2 and any(numeric_value(cell) for cell in row[1:])
               for row in rows)

def _normalize_rows(rows):
    rows=[row for row in rows if any(row)]
    if not rows:return []
    # Two-line column names such as HotpotQA / (EM) belong to the same header.
    if len(rows)>2 and any(rows[0]) and not rows[1][0] and any(rows[1][1:]) and all(
            not cell or cell.startswith('(') for cell in rows[1][1:]):
        rows[0]=[' '.join(filter(None,(a,b))) for a,b in zip(rows[0],rows[1])]
        del rows[1]
    return rows

def _merge_continuations(rows):
    """Combine multiline categorical records with an explicit model/key column."""
    merged=[list(rows[0])]
    for row in rows[1:]:
        if (len(merged)>1 and merged[-1][0] and not row[0] and
                not any(numeric_value(cell) for cell in row[1:] if cell)):
            for i,cell in enumerate(row):
                if cell:merged[-1][i]=' / '.join(filter(None,(merged[-1][i],cell)))
        else:
            merged.append(list(row))
    return merged

def _ruled_caption_zone(page,caption):
    """Locate a booktabs-style table using nearby parallel horizontal rules."""
    import pymupdf as fitz
    rect=caption['rect']
    rules=[]
    for path in page.get_drawings():
        for part in path['items']:
            if part[0]!='l':continue
            _,a,b=part
            x0,x1=sorted((a.x,b.x))
            if abs(a.y-b.y)<1 and x1-x0>=page.rect.width*.25 and x0<rect.x1 and x1>rect.x0:
                rules.append((x0,x1,(a.y+b.y)/2))
    zones=[]
    for x0,x1,y in rules:
        if min(abs(y-rect.y0),abs(y-rect.y1))>55:continue
        peers=[yy for xx0,xx1,yy in rules if abs(xx0-x0)<9 and abs(xx1-x1)<9 and
               (yy<rect.y0 if y<rect.y0 else yy>rect.y1)]
        if len(peers)<3 or max(peers)-min(peers)<24:continue
        zone=fitz.Rect(x0-2,min(peers)-2,x1+2,max(peers)+2)&page.rect
        zones.append((abs(y-rect.y0 if y<rect.y0 else y-rect.y1),zone))
    return min(zones,key=lambda item:item[0])[1] if zones else None

def _categorical_rows(rows):
    rows=_normalize_rows(rows)
    if len(rows)<3 or len(rows[0])<3:return []
    header=rows[0]
    populated=[cell for cell in header if cell]
    # Reject fragmented headers and poorly populated columns.
    if (not header[0] or len(populated)<len(header)*.8 or
            len(set(populated))!=len(populated) or
            sum(len(cell.strip())<=1 for cell in populated)>1 or
            sum(numeric_value(cell) for cell in populated)>1):
        return []
    if sum(bool(row[0]) and sum(bool(c) for c in row)>=3 for row in rows[1:])<2:
        return []
    return _merge_continuations(rows)

def _numeric_zone(page, caption):
    """Locate a contiguous band of short, aligned numeric rows near a caption."""
    import pymupdf as fitz
    rect=caption['rect']
    width=page.rect.width
    center=width/2
    if rect.width<width*.53 and rect.x1<center+width*.07:
        x0,x1=0,center
    elif rect.width<width*.53 and rect.x0>center-width*.07:
        x0,x1=center,width
    else:
        x0,x1=0,width
    words=page.get_text('words',clip=fitz.Rect(x0,max(0,rect.y0-280),x1,min(page.rect.height,rect.y1+280)))
    lines=[]
    for word in sorted(words,key=lambda w:((w[1]+w[3])/2,w[0])):
        middle=(word[1]+word[3])/2
        if not lines or abs(middle-lines[-1][0])>3:
            lines.append((middle,[]))
        lines[-1][1].append(word)
    groups=[]
    for _,line in lines:
        line.sort(key=lambda w:w[0])
        top=min(w[1] for w in line)
        bottom=max(w[3] for w in line)
        if top<rect.y1 and bottom>rect.y0:continue
        numbers=[w for w in line if NUMERIC.fullmatch(w[4].strip('()±'))]
        gaps=sum(b[0]-a[2]>11 for a,b in zip(line,line[1:]))
        if len(line)>18 or not numbers or gaps<1 or (len(numbers)<2 and gaps<2):
            continue
        box=fitz.Rect(min(w[0] for w in line),top,max(w[2] for w in line),bottom)
        if groups and box.y0-groups[-1][-1].y1<27 and not (groups[-1][-1].y1<rect.y0<box.y0):
            groups[-1].append(box)
        else:groups.append([box])
    candidates=[]
    for group in groups:
        if len(group)<2:continue
        box=fitz.Rect(group[0])
        for row in group[1:]:box |= row
        distance=max(0,rect.y0-box.y1,box.y0-rect.y1)
        if distance>80:continue
        # Extend just enough for multi-line headers without crossing the caption.
        gap=box.y0-rect.y1 if box.y0>=rect.y1 else 35
        box.y0-=min(35,max(0,gap))
        box.x0=max(x0,box.x0-4);box.x1=min(x1,box.x1+4)
        box.y1+=3
        if box.y0<rect.y0<box.y1:box.y1=rect.y0
        candidates.append((len(group)-distance/40,box&page.rect))
    return max(candidates,key=lambda pair:pair[0])[1] if candidates else None

def _aligned_rows(page, clip):
    """Recover borderless columns from repeated numeric cell positions."""
    import pymupdf as fitz
    superscripts=[s for b in page.get_text('dict',clip=clip,flags=0)['blocks'] for line in b.get('lines',[])
                  for s in line['spans'] if s['flags']&1 and s['text'].strip()]
    positioned=[]
    for word in page.get_text('words',clip=clip):
        text=word[4]
        for span in superscripts:
            suffix=span['text'].strip()
            rect=fitz.Rect(span['bbox'])
            if text.endswith(suffix) and _area(fitz.Rect(word[:4])&rect)>.5*_area(rect):
                text=text[:-len(suffix)]+'^('+suffix+')'
                break
        positioned.append((*word[:4],text,*word[5:]))
    words=sorted(positioned,key=lambda w:((w[1]+w[3])/2,w[0]))
    lines=[]
    for word in words:
        y=(word[1]+word[3])/2
        if not lines or abs(y-lines[-1][0])>3:lines.append((y,[]))
        lines[-1][1].append(word)
    groups=[]
    for _,line in lines:
        cells=[]
        for w in sorted(line,key=lambda w:w[0]):
            if cells and w[0]-cells[-1][1]<7:
                old=cells[-1]
                cells[-1]=(old[0],w[2],old[2]+' '+w[4])
            else:cells.append((w[0],w[2],w[4]))
        groups.append(cells)
    data_indices=[i for i,cells in enumerate(groups) if len(cells)>=2 and any(
        numeric_value(cell[2]) for cell in cells[1:])]
    if len(data_indices)<2:return []
    anchors=[]
    for i in data_indices:
        for x0,x1,text in groups[i][1:]:
            if not numeric_value(text):continue
            center=(x0+x1)/2
            cluster=next((c for c in anchors if abs(sum(c)/len(c)-center)<11),None)
            if cluster is None:anchors.append([center])
            else:cluster.append(center)
    centers=sorted(sum(c)/len(c) for c in anchors if len(c)>=2)
    if not centers:return []
    # Retain every known column's original header, including merged group headings.
    first=min(data_indices)
    titles=[[] for _ in range(len(centers)+1)]
    for line_index,cells in enumerate(groups[:first]):
        for x0,x1,label in cells:
            middle=(x0+x1)/2
            if middle<centers[0]-23:
                titles[0].append(label)
                continue
            inside=[j for j,c in enumerate(centers) if x0-3<=c<=x1+3]
            if not inside and len(centers)>1:
                inside=[j for j in range(len(centers)-1) if abs(middle-(centers[j]+centers[j+1])/2)<7]
                if inside:inside=[inside[0],inside[0]+1]
            if not inside:inside=[min(range(len(centers)),key=lambda j:abs(centers[j]-middle))]
            if len(inside)>1:
                components=[w for w in sorted(lines[line_index][1],key=lambda w:w[0])
                            if w[0]>=x0-.5 and w[2]<=x1+.5]
                if (len(components)==len(inside) and all(re.search(r'\d|[-()]',w[4]) or w[4].isupper()
                    for w in components) and all(abs((w[0]+w[2])/2-centers[j])<13
                    for w,j in zip(components,inside))):
                    for w,j in zip(components,inside):titles[j+1].append(w[4])
                    continue
            for j in inside:titles[j+1].append(label)
    headers=[' / '.join(dict.fromkeys(title)) or f'Column {i+1}' for i,title in enumerate(titles)]
    rows=[]
    ambiguous=False
    for i in data_indices:
        row=['']*len(headers)
        extra=[]
        for j,(x0,x1,label) in enumerate(groups[i]):
            if j==0 or (x1<centers[0]-8):
                row[0]=' '.join(filter(None,(row[0],label)))
                continue
            middle=(x0+x1)/2
            distances=sorted((abs(center-middle),k) for k,center in enumerate(centers))
            distance,k=distances[0]
            if distance>15 or (len(distances)>1 and distances[1][0]-distance<7):
                extra.append(label)
            else:
                row[k+1]=' '.join(filter(None,(row[k+1],label)))
        ambiguous|=bool(extra)
        rows.append([*row,' | '.join(extra)])
    if ambiguous:headers.append('跨列 / 未对齐')
    else:rows=[row[:-1] for row in rows]
    return [headers,*rows]


def visual_regions(page, blocks):
    """Find structured tables and bind visible graphics to nearby numbered captions."""
    import pymupdf as fitz
    captions = []
    for b in blocks:
        text = ' '.join(block_text(b).split())
        match = CAPTION.match(text)
        if match and len(text) > len(match.group('label')) and not re.match(
                r'\s+(?:shows?|presents?|lists?|illustrates?|provides?|reports?|summarizes?|compares?|is|was|and|of)\b',
                text[match.end():],re.I):
            captions.append(dict(kind=_caption_kind(match.group('label')), caption=text[:1200],
                                 rect=fitz.Rect(b['bbox'])))
    results = []
    table_caps = [c for c in captions if c['kind']=='table']
    # A caption or a page with many numeric rows justifies the more expensive table detector.
    numeric_rows = sum(len(NUMERIC.findall(block_text(b))) >= 3 for b in blocks)
    if table_caps or numeric_rows >= 4:
        try:
            found = _table_candidates(page)
            # Prefer the caption with strongest horizontal overlap, avoiding neighboring plots.
            for rect,rows in found:
                rows=_normalize_rows(rows)
                if len(rows)<2 or max(map(len,rows),default=0)<2:
                    continue
                if any(_area(rect & fitz.Rect(old['bbox'])) > _area(rect)*.8 for old in results):
                    continue
                candidate = min((c for c in table_caps if c['rect'].x0<rect.x1 and c['rect'].x1>rect.x0),
                                key=lambda c:_distance(rect,c['rect']), default=None)
                if candidate and _distance(rect,candidate['rect'])>90:
                    candidate=None
                if candidate and candidate.get('matched'):
                    continue
                if candidate and _row_quality(rows)<2:
                    caption_rect=candidate['rect']
                    clip=fitz.Rect(rect.x0-2,rect.y0-2,rect.x1+2,rect.y1+2)&page.rect
                    if caption_rect.y0>clip.y0 and caption_rect.y0<clip.y1:
                        clip.y1=caption_rect.y0
                    elif caption_rect.y1>clip.y0 and caption_rect.y1<clip.y1:
                        clip.y0=caption_rect.y1
                    for better_rect,better in _table_candidates(page,clip=clip,strategy='text',
                                                                  min_words_vertical=3):
                        better=_normalize_rows(better)
                        if _row_quality(better)>_row_quality(rows):
                            rect,rows=better_rect,better
                # Text-strategy guesses with no numbers and no caption are typically body columns.
                if not candidate and _row_quality(rows)<3:
                    continue
                box = rect | candidate['rect'] if candidate else rect
                if candidate:
                    candidate['matched']=True
                results.append(dict(kind='table', caption=candidate['caption'] if candidate else '检测到的表格',
                                    bbox=list(box & page.rect), rows=rows, crop='region',
                                    numericRows=_row_quality(rows)))
            # Borderless tables should only be extracted from a localized numeric band;
            # searching entire columns groups surrounding prose and plots into fake cells.
            for caption in table_caps:
                if caption.get('matched'):continue
                ruled=_ruled_caption_zone(page,caption)
                if ruled is not None:
                    candidates=[(rect,_categorical_rows(rows)) for rect,rows in
                                _table_candidates(page,clip=ruled,strategy='text',min_words_vertical=3)]
                    valid=[(rect,rows) for rect,rows in candidates if rows]
                    if valid:
                        rect,rows=max(valid,key=lambda pair:(len(pair[1]),len(pair[1][0])))
                        caption['matched']=True
                        results.append(dict(kind='table',caption=caption['caption'],
                                            bbox=list((rect|caption['rect'])&page.rect),
                                            rows=rows,crop='region',numericRows=_row_quality(rows)))
                        continue
                zone=_numeric_zone(page,caption)
                if zone is None:continue
                rows=_aligned_rows(page,zone)
                if _row_quality(rows)<2:continue
                rect=zone
                caption['matched']=True
                results.append(dict(kind='table',caption=caption['caption'],
                                    bbox=list((rect|caption['rect'])&page.rect),
                                    rows=rows,crop='region',numericRows=_row_quality(rows)))
        except (ValueError, RuntimeError, TypeError, AttributeError):
            pass

    graphics = []
    if any(c['kind']=='figure' for c in captions):
        graphics.extend(fitz.Rect(i['bbox']) for i in page.get_image_info())
        try:
            graphics.extend(fitz.Rect(r) for r in page.cluster_drawings())
        except (ValueError,RuntimeError,AttributeError):
            pass
    for caption in captions:
        if caption.get('matched'):
            continue
        rect = caption['rect']
        box = page.rect
        crop = 'page'
        if caption['kind']=='figure':
            near = [r for r in graphics if _area(r)>80 and r.width>12 and
                    r.x0<rect.x1+12 and r.x1>rect.x0-12 and
                    (0<=rect.y0-r.y1<=240 or 0<=r.y0-rect.y1<=130)]
            if near:
                # Avoid grouping distant diagrams when a nearer graphic is present.
                nearest=min(near,key=lambda r:_distance(r,rect))
                chosen=[r for r in near if _distance(r,nearest)<35]
                box=rect
                for r in chosen:
                    box |= r
                crop='region'
        item=dict(kind=caption['kind'],caption=caption['caption'],bbox=list(box & page.rect),crop=crop)
        if caption['kind']=='algorithm':
            following=sorted((b for b in blocks if 0<=b['bbox'][1]-rect.y1<=170 and
                               b['bbox'][0]<rect.x1+20 and b['bbox'][2]>rect.x0-20),
                             key=lambda b:b['bbox'][1])
            lines=[]
            algorithm_box=rect
            for block in following:
                raw=block_text(block)
                if CAPTION.match(raw) or not re.search(r'\b(?:input|output|return|while|for|if|end|require|ensure)\b|←|:=|^\s*\d+[:.]',raw,re.I):
                    break
                lines.append(raw)
                algorithm_box |= fitz.Rect(block['bbox'])
            if lines:
                item.update(text='\n'.join(lines),bbox=list(algorithm_box & page.rect),crop='region')
        results.append(item)
    for block in blocks:
        text = block_text(block)
        if not text or CAPTION.match(text):continue
        rect=fitz.Rect(block['bbox'])
        if any(item['kind']=='table' and item.get('rows') and _area(rect & fitz.Rect(item['bbox']))>
               _area(rect)*.65 for item in results):
            continue
        equation = len(text)<300 and bool(MATH.search(text)) and (
            len(re.findall(r'\b[A-Za-z]{4,}\b',text))<=4 or
            bool(re.search(r'\(\d+(?:\.\d+)?\)\s*$',text)))
        if equation and len(text.strip())>5 and len(text.splitlines())<=3:
            results.append(dict(kind='equation',caption=equation_text(block),bbox=list(block['bbox']),crop='region'))
    results.sort(key=lambda item:(item['bbox'][1],item['bbox'][0]))
    for i,item in enumerate(results):
        item['page']=page.number+1
        item['id']=f'{page.number+1}-{i}'
    return results


def visual_passages(items):
    for item in items:
        caption=item['caption']
        heading=visual_heading(item)
        if item['kind']=='table':
            for text in table_passages(item):
                yield item['page'],heading,text
        elif item.get('text'):
            yield item['page'],heading,caption+'\n'+item['text']
        if caption and caption!='检测到的表格':
            yield item['page'],heading,caption


def render_region(path, page_number, bbox):
    import pymupdf as fitz
    import base64
    with fitz.open(path) as document:
        page=document[page_number-1]
        clip=fitz.Rect(bbox)&page.rect
        if clip.is_empty:
            raise ValueError('无效图表范围')
        scale=min(2.0,1800/max(clip.width,clip.height))
        pix=page.get_pixmap(matrix=fitz.Matrix(scale,scale),clip=clip,alpha=False)
        return base64.b64encode(pix.tobytes('png')).decode('ascii')
