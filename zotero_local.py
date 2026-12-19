"""Read-only Zotero integration. Only selected stored PDFs are copied into the cache."""
from pathlib import Path
from contextlib import closing
import sqlite3, re
from sources import digest, CACHE, MAX_SIZE, clean

HOME=Path.home()/'Zotero'
def snapshot():
    db=HOME/'zotero.sqlite'
    if not db.is_file():raise ValueError('未找到 ~/Zotero/zotero.sqlite，请检查数据目录。')
    wal=HOME/'zotero.sqlite-wal'
    uri=db.as_uri()+'?mode=ro'+('' if wal.exists() and wal.stat().st_size else '&immutable=1')
    with closing(sqlite3.connect(uri,uri=True,timeout=2)) as conn:
        conn.execute('PRAGMA query_only=ON')
        conn.execute('BEGIN')
        papers={}
        for ident,kind,key,lib in conn.execute("""SELECT i.itemID,t.typeName,i.key,i.libraryID FROM items i
              JOIN itemTypes t USING(itemTypeID) LEFT JOIN deletedItems d USING(itemID)
              WHERE d.itemID IS NULL AND t.typeName NOT IN ('annotation','attachment','note')
              ORDER BY i.dateModified DESC"""):
            papers[ident]=dict(id=f'{lib}-{key}',authors=[],collections=[],kind=kind,source='Zotero',files=[])
        for ident,field,value in conn.execute("""SELECT itemID,fieldName,value FROM itemData
               JOIN fields USING(fieldID) JOIN itemDataValues USING(valueID)
               WHERE fieldName IN ('title','abstractNote','DOI','date','url')"""):
            if ident not in papers:continue
            p=papers[ident]
            if field=='date':
                m=re.search(r'\b(?:1[5-9]|20)\d{2}\b',str(value))
                if m:p['year']=int(m[0])
            elif field=='url':
                if re.fullmatch(r'https?://[^\s<>]+',value):p['url']=value
            else:p[{'title':'title','abstractNote':'abstract','DOI':'doi'}[field]]=clean(value)
        for i,first,last in conn.execute("""SELECT itemID,firstName,lastName FROM itemCreators JOIN creators USING(creatorID)
              JOIN creatorTypes USING(creatorTypeID) WHERE creatorType='author' ORDER BY itemID,orderIndex"""):
            if i in papers:papers[i]['authors'].append(' '.join(filter(None,[first,last])))
        for i,name in conn.execute('SELECT itemID,collectionName FROM collectionItems JOIN collections USING(collectionID)'):
            if i in papers:papers[i]['collections'].append(name)
        for parent,ident,key,lib,path in conn.execute("""SELECT parentItemID,a.itemID,i.key,i.libraryID,a.path
               FROM itemAttachments a JOIN items i ON a.itemID=i.itemID LEFT JOIN deletedItems d ON d.itemID=i.itemID
               WHERE d.itemID IS NULL AND a.contentType='application/pdf' AND a.linkMode=0 ORDER BY i.dateModified DESC"""):
            if not path or not path.startswith('storage:') or not re.fullmatch('[A-Z0-9]{8}',key):continue
            filename=path[8:]
            if not filename.lower().endswith('.pdf') or Path(filename).name!=filename:continue
            file=HOME/'storage'/key/filename
            if not file.is_file() or file.is_symlink() or file.resolve().parent!=(HOME.resolve()/'storage'/key):continue
            if not parent:
                papers[ident]=dict(id=f'{lib}-{key}',title=Path(filename).stem,authors=[],collections=[],kind='pdf',source='Zotero',files=[])
            if (parent or ident) in papers:papers[parent or ident]['files'].append(file)
        return [p for p in papers.values() if p.get('title')]

def listing():
    try:
        return [dict(id=p['id'],title=p['title'],year=p.get('year'),authors=p['authors'][:4],collections=p['collections'],
                     attachments=len(p['files']),abstract=bool(p.get('abstract'))) for p in snapshot()]
    except (OSError,sqlite3.Error):raise ValueError('无法只读打开 Zotero 数据库，请关闭 Zotero 后重试。') from None

def selected(ids):
    if not isinstance(ids,list) or not 1<=len(ids)<=10:raise ValueError('请选择 1 至 10 条 Zotero 文献。')
    papers={x['id']:x for x in snapshot()}
    result=[]
    for ident in dict.fromkeys(ids):
        if ident not in papers:raise ValueError('文献已变更，请刷新列表。')
        p=papers[ident]
        files=p.pop('files')
        if files:
            f=files[0]
            if f.stat().st_size>MAX_SIZE:raise ValueError('Zotero 附件超过 32 MB，请改选其他论文。')
            raw=f.read_bytes()
            if not raw.startswith(b'%PDF'):raise ValueError('附件不是有效的 PDF。')
            name=digest(raw)+'.pdf'
            if not (CACHE/name).is_file():(CACHE/name).write_bytes(raw)
            p['local']=name
        if not p.get('url') and p.get('doi'):p['url']='https://doi.org/'+p['doi']
        result.append(p)
    return result
