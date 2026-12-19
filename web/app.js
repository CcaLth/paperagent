const $=s=>document.querySelector(s), $$=s=>Array.from(document.querySelectorAll(s))
const app=$('#app'), dialog=$('#dialog')
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const icon=(name,size=18)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name]||''}</svg>`
const btn=(action,text,ico='',cls='',attrs='')=>`<button class="${cls}" data-act="${action}" ${attrs}>${ico?icon(ico):''}${text}</button>`
const api=async(path,body)=>{
 const res=await fetch('/api/'+path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})
 const obj=await res.json()
 if(!res.ok)throw Error(obj.error||'请求失败')
 return obj
}
let db,r,tab='review',files=[],chosen=new Set(),timer,token=0
const historyRows=()=>db.runs.filter(x=>x.source!=='示例').sort((a,b)=>b.created.localeCompare(a.created))
const model=()=>Boolean(db.model&&localStorage.paperModel==='on')
function notice(message){
 $('#notice').textContent=message
 $('#notice').classList.add('active')
 clearTimeout(timer);timer=setTimeout(()=>$('#notice').classList.remove('active'),3200)
}
function modal(title,html){
 dialog.innerHTML=`<div class="row"><h2>${esc(title)}</h2><div class="spacer"></div>${btn('close','','X','icon','aria-label="关闭"')}</div>${html}`
 dialog.showModal()
}
function select(id,ic,values){
 return `<label class="select">${icon(ic,16)}<span>${values[0][1]}</span>${icon('ChevronDown',14)}<select aria-label="${id==='source'?'检索来源':id==='year'?'出版时间':'研读篇数'}" id="${id}">${values.map(([v,t])=>`<option value="${v}">${t}</option>`).join('')}</select></label>`
}
function home(){
 files=[]
 const y=new Date().getFullYear()
 const rows=historyRows().slice(0,4)
 app.innerHTML=`<section class="intro"><div><h1>今天想研究什么<span>？</span></h1><p>从论文检索到文献综述，每条结论都有原文可查。</p></div></section>
 <section class="composer">
 <div class="query">${icon('Search',23)}<textarea id="topic" maxlength="400" rows="2" aria-label="研究主题" placeholder="输入研究主题、论文标题或关键词…"></textarea></div>
 <div id="attachments"></div>
 <div class="tools"><div class="toolsleft">
 ${select('source','Database',['综合检索','arXiv','OpenAlex','Semantic Scholar','Crossref','本地文献'].map(x=>[x,x]))}
 ${select('n','Layers', [5,1,3,8,10].map(x=>[x,x+' 篇']))}
 ${select('year','CalendarDays',[[0,'不限年份'],[y,'今年'],[y-2,'近三年'],[y-4,'近五年'],[y-9,'近十年']])}
 </div><label class="deep" title="Agent 自主检索、评估相关性，选文后逐项核查证据"><input type="checkbox" id="deep" checked>深度研读</label><div class="spacer"></div>
 ${btn('upload','上传 PDF','Paperclip','upload')}
 ${btn('start','开始研读 '+icon('ArrowRight',18),'','primary start')}
 </div></section>
 <div class="suggest"><span>试试这些</span>${['Agentic RAG','多模态大模型','图神经网络','扩散模型'].map(t=>btn('suggest',t)).join('')}</div>
 ${tasks()}<div class="sectionhead"><h2>${icon('BookOpen',21)}研读示例</h2><span>点击查看完整报告</span></div>
 <section class="examples">${db.examples.map((x,i)=>{
 let info=db.runs.find(a=>a.id===x.id)
 return `<a class="card" href="#run/${x.id}"><div class="cover"><img src="/${x.id}.svg" alt=""><span class="chip">${['RAG','Transformer','AI Agent'][i]}</span></div>
 <div class="body"><h3>${esc(x.title)}${icon('ArrowUpRight',18)}</h3>
 <div class="meta">${icon('Files',15)} ${info.count} 篇论文 <em></em> ${icon('Quote',15)} ${info.evidence} 条证据</div></div></a>`
 }).join('')}</section>
 <div class="sectionhead"><h2>${icon('History',21)}最近研读</h2><a href="#history">全部记录 ${icon('ChevronRight',16)}</a></div>
 <section class="list">${rows.map(historyRow).join('')||empty('暂无研读记录，从上方输入研究主题开始')}</section>`
 $('#topic').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();start()}}
 $$('select').forEach(s=>s.onchange=()=>s.parentNode.querySelector('span').textContent=s.selectedOptions[0].text)
 const box=$('.composer')
 box.ondragover=e=>{e.preventDefault();box.classList.add('over')}
 box.ondragleave=()=>box.classList.remove('over')
 box.ondrop=e=>{e.preventDefault();box.classList.remove('over');attach(e.dataTransfer.files)}
}
const empty=t=>`<div class="empty">${icon('BookOpen',24)}${esc(t)}</div>`
function historyRow(x,canDelete=false){
 const content=`<span class="fileicon">${icon('FileText',19)}</span><div class="flex"><strong>${esc(x.query)}</strong><small>${esc(x.source)} · ${x.count} 篇论文 · ${x.evidence} 条证据</small></div><time>${esc(x.created.replace('T',' ').slice(0,16))}</time>${icon('ChevronRight',18)}`
 const link=`href="#run/${esc(x.id)}"`
 if(!canDelete)return `<a class="item" ${link}>${content}</a>`
 return `<div class="item history-row"><a class="row flex" ${link}>${content}</a>
 ${btn('history-purge','彻底删除','Trash2','secondary library-destructive',`data-id="${esc(x.id)}" aria-label="彻底删除 ${esc(x.query)}"`)}
 </div>`
}
function collection(lib,initialSearch=""){
 chosen.clear()
 const items=lib?db.papers:historyRows()
 app.innerHTML=`<section class="pagehead row"><h1>${lib?'文献库':'研读历史'}</h1><div class="spacer"></div>${lib?btn('zotero','导入 Zotero','BookMarked','secondary')+btn('ask-selected','提问','MessagesSquare','secondary')+(db.insights?btn('gap-selected','研究空白','FlaskConical','secondary','disabled'):'')+btn('compare','对比研读','GitCompareArrows','primary','id="compare"'):'<a class="primary" href="#home">新建研读</a>'}</section>
 ${lib&&!db.insights&&location.port==='8767'?'<div class="upgrade"><a class="textLink" href="http://127.0.0.1:8768/#library" target="_blank" rel="noopener">打开新版文献库，使用一键精读、对比和研究空白分析 ↗</a></div>':''}
 <div class="filters row ${lib?'library-filters':''}">${icon('Search')}<input aria-label="筛选" placeholder="${lib?'搜索论文标题或作者':'搜索研读记录'}"><small>共 ${items.length} ${lib?'篇':'条'}</small>
 ${lib&&db.libraryTrash?`<div class="library-actions">
 ${btn('library-remove','删除所选','Trash2','secondary','disabled')}
 ${btn('library-trash',db.libraryTrash.length?'回收站（'+db.libraryTrash.length+'）':'回收站','','secondary')}
 </div>`:''}</div>
 ${lib?'':tasks()}<section class="list" id="collection"></section>`
 const render=()=>{
 const filter=$('.filters input').value.trim().toLowerCase()
 $('#collection').innerHTML=items.filter(p=>[p.title,p.query,p.authors,p.year,p.source].join(' ').toLowerCase().includes(filter)).map(p=>lib?`<div class="item"><input type="checkbox" aria-label="选择 ${esc(p.title)}" data-key="${p.key}" ${chosen.has(p.key)?'checked':''}><a class="flex" href="#run/${p.run}/paper/${p.index}"><strong>${esc(p.title)}</strong><small>${esc([p.year,p.source,...p.authors].filter(Boolean).join(' · '))}</small></a>${db.insights&&p.level!=='题录'?`<a class="readLink" href="#run/${p.run}/paper/${p.index}">一键精读</a>`:''}<span class="badge">${p.level}</span>${p.local?`<a href="/pdf/${p.run}/${p.index}" target="_blank">PDF ${icon('ArrowUpRight',15)}</a>`:''}</div>`:historyRow(p,db.historyDeletion)).join('')||empty('暂无匹配内容')
 }
 $('.filters input').value=initialSearch
 $('.filters input').oninput=render;render()
 $('#collection').onchange=e=>{
  const el=e.target
  if(el.checked)chosen.add(el.dataset.key);else chosen.delete(el.dataset.key)
  if(db.insights)$('[data-act=gap-selected]').disabled=chosen.size<2
  const remove=$('[data-act=library-remove]')
  if(remove)remove.disabled=!chosen.size
  $('#compare').innerHTML=icon('GitCompareArrows')+(chosen.size===1?'单篇精读':'对比研读')+(chosen.size?' ('+chosen.size+')':'')
 }
}
async function historyAction(act,b){
 const id=b.dataset.id
 if(act==='history-purge'){
  const report=historyRows().find(x=>x.id===id)
  if(!report)return
  modal('彻底删除研读记录',`<strong>${esc(report.query)}</strong>
  <p>研读报告、笔记和执行记录将永久删除，无法恢复。文献库里的论文、PDF、单篇精读和已下载到本机的文件将保留。</p>
  <p data-history-error role="alert" hidden></p>
  <div class="row wraprow">${btn('close','取消','','secondary')}
  ${btn('history-purge-confirm','确认彻底删除','Trash2','secondary library-destructive',`data-id="${esc(id)}"`)}</div>`)
  dialog.querySelector('.wraprow [data-act=close]').focus()
  return
 }
 const serial=token
 const filter=$('.filters input').value
 const error=dialog.querySelector('[data-history-error]')
 b.disabled=true
 error.hidden=true
 let result
 try{result=await api('history',{action:'purge',id})}
 catch(err){error.textContent=err.message;error.hidden=false;return}
 matrixSelections.delete(id)
 if(serial!==token)return
 db.runs=db.runs.filter(x=>x.id!==id)
 if(r?.id===id)r=null
 dialog.close()
 collection(false,filter)
 $('.filters input').focus()
 notice(result.cleanupPending?'记录已移除，重新打开应用时会重试清理报告文件':'已彻底删除研读记录')
}
function libraryTrash(){
 const papers=db.libraryTrash
 const items=papers.map(p=>`<div class="item"><div class="flex">
 <strong>${esc(p.title)}</strong><small>${esc([p.year,p.source].filter(Boolean).join(' · '))}</small></div>
 <div class="trash-buttons">
 ${btn('library-restore','恢复','','secondary',`data-key="${esc(p.key)}" aria-label="恢复 ${esc(p.title)}"`)}
 ${btn('library-purge','彻底删除','','secondary library-destructive',`data-key="${esc(p.key)}" aria-label="彻底删除 ${esc(p.title)}"`)}
 </div></div>`).join('')
 modal('回收站',items||empty('回收站为空'))
}
async function libraryAction(act,b){
 if(act==='library-trash'){libraryTrash();return}
 if(act==='library-purge'){
  const paper=db.libraryTrash.find(p=>p.key===b.dataset.key)
  if(!paper)return
  modal('彻底删除文献',`<strong>${esc(paper.title)}</strong>
  <p>将永久移除这篇文献、问答索引及其Paper Agent 中专用的 PDF 副本和精读缓存，无法从回收站恢复。其他文献共用的文件、已有研读报告和已导出的文件将保留。</p>
  <div class="row wraprow">
  ${btn('library-trash','返回回收站','','secondary')}
  ${btn('library-purge-confirm','确认彻底删除','Trash2','secondary library-destructive',`data-key="${esc(paper.key)}"`)}
  </div>`)
  dialog.querySelector('.row.wraprow [data-act=library-trash]').focus()
  return
 }
 if(act==='library-remove'){
  const selected=db.papers.filter(p=>chosen.has(p.key))
  if(!selected.length)return
  const titles=selected.map(p=>'<li>'+esc(p.title)+'</li>').join('')
  modal('删除 '+selected.length+' 篇文献',`<p>所选文献将移入回收站，并从文献库和论文问答中移除。原 PDF 和已有研读报告仍可打开。</p>
  <ul class="library-remove-list">${titles}</ul><div class="row wraprow">
  ${btn('close','取消','','secondary')}
  ${btn('library-confirm','移入回收站','Trash2','secondary library-destructive',`data-keys="${esc(selected.map(p=>p.key).join(','))}"`)}
  </div>`)
  dialog.querySelector('.row.wraprow [data-act=close]').focus()
  return
 }
 const action=act==='library-confirm'?'remove':act==='library-purge-confirm'?'purge':'restore'
 const keys=action==='remove'?b.dataset.keys.split(','):[b.dataset.key]
 const serial=token
 const filter=$('.filters input').value
 b.disabled=true
 const state=await api('library',{action,keys})
 if(serial!==token)return
 db=state
 dialog.close()
 collection(true,filter)
 if(action!=='remove')libraryTrash()
 if(state.cleanupPending)notice('文献已移除，部分缓存文件仍待清理')
 else notice({remove:'已移入回收站',restore:'已恢复文献',purge:'已彻底删除'}[action])
}
function attach(list){
 let next=[...files,...list]
 if(next.length>10||next.some(f=>f.size>32*1024*1024||!f.name.toLowerCase().endsWith('.pdf'))||next.reduce((s,f)=>s+f.size,0)>64*1024*1024)return notice('限 10 份 PDF，每份 ≤32 MB，合计 ≤64 MB')
 files=next
 $('#attachments').innerHTML=files.map((f,i)=>btn('remove',esc(f.name)+icon('X',14),'FileText','tag',`data-i="${i}"`)).join('')
 $('.toolsleft').hidden=files.length>0
 $('#topic').placeholder=files.length?'为这次研读命名（可选）':'输入研究主题、论文标题或关键词…'
}
$('#upload').onchange=e=>{attach(e.target.files);e.target.value=''}
function toBase64(f){
 return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve({name:f.name,data:reader.result.split(',')[1]});reader.onerror=reject;reader.readAsDataURL(f)})
}
async function start(){
 let topic=$('#topic').value.trim()
 if(!topic&&!files.length){$('#topic').focus();return notice('请输入主题，或上传 PDF')}
 await submit({topic,deep:$('#deep').checked,source:$('#source').value,n:$('#n').value,year:$('#year').value,files:await Promise.all(files.map(toBase64))})
}
async function submit(body){
 const res=await api('jobs',{...body,model:model(),confirm:Boolean(db.researchFlow&&body.deep&&!body.files?.length&&!body.zotero&&!body.select&&!body.direction)})
 location.hash='job/'+res.id
}
const traceHTML=trace=>trace.map(t=>`<div class="step ${t.warning?'warn':''}">${icon(t.warning?'CircleAlert':'CircleCheck',17)}<b>${esc(t.step)}</b><span>${esc(t.detail)}</span><small>${t.seconds}s</small></div>`).join('')
const claims=()=>r.papers.flatMap(p=>p.claims)
const reportEvidence=()=>[...claims(),...(r.paragraphs||[])]
const ref=c=>btn('evidence',`P${c.paper} · ${c.page?'第 '+c.page+' 页':'摘要'}`,'','ref',`data-id="${c.id}"`)
const pdfLink=(p,i,page=1)=>p.local?`<a class="secondary" target="_blank" href="/pdf/${r.id}/${i}#page=${page}">${icon('FileText',16)} PDF${page>1?' · 第 '+page+' 页':''}${icon('ArrowUpRight',14)}</a>`:''
const original=p=>/^https?:\/\//.test(p.url||'')?`<a class="secondary" target="_blank" rel="noreferrer" href="${esc(p.url)}">论文来源 ${icon('ExternalLink',14)}</a>`:''
function evidence(id){
 const c=[...reportEvidence(),...(r.analysis?.profiles||[]).flatMap(x=>Object.values(x)),
          ...(r.modelGaps?.evidence||[]),...(r.customMatrix?.cells||[]).flat().filter(Boolean)].find(a=>a.id===id)
 const p=r.papers[c.paper-1]
 modal('原文证据 · '+c.id,`<h3>${esc(p.title)}</h3><p>${esc(c.kind)} · ${esc(c.section)} ${c.page?' · 第 '+c.page+' 页':''}</p><blockquote>${esc(c.quote)}</blockquote><div class="row">${pdfLink(p,c.paper-1,c.page)}${original(p)}</div>`)
}
function review(){
 const byId=Object.fromEntries(reportEvidence().map(x=>[x.id,x]))
 return `<div class="panel"><h2>核心发现</h2><p class="hint">${r.mode==='模型综述'?'模型生成的结论需结合引文核实。':'点击页码或摘要标签核对原文。示例论文附中文方法解读。'}</p>
 ${r.review.map(x=>`<div class="finding"><span>${esc(x.text)}</span> ${x.refs.map(id=>ref(byId[id])).join(' ')}</div>`).join('')||empty('没有提取到充分证据，请查阅原文。')}</div>
 <div class="sectionhead"><h2>入选论文</h2></div><div class="list">${r.papers.map((p,i)=>`<a class="item" href="#run/${r.id}/paper/${i}"><span class="fileicon">P${i+1}</span><div class="flex"><strong>${esc(p.title)}</strong><small>${esc([p.year,...p.authors.slice(0,3),p.source].filter(Boolean).join(' · '))}</small></div><span class="badge">${p.level}</span>${icon('ChevronRight')}</a>`).join('')}</div>`
}
function paper(i){
 const p=r.papers[i]
 const expand=!p.purged&&(p.oa||p.arxiv||p.doi)
 return `${r.libraryOnly?'':`<div class="paperNav">${r.papers.map((a,k)=>`<a class="${i===k?'active':''}" title="${esc(a.title)}" href="#run/${r.id}/paper/${k}">P${k+1}</a>`).join('')}</div>`}
 <div class="panel"><h2>${esc(p.title)}</h2><p>${esc([p.year,p.source,p.level,p.pages?p.pages+' 页':'',...p.authors].filter(Boolean).join(' · '))}</p><div class="row wraprow">${!p.purged&&p.level!=='题录'?`<a class="secondary" href="#chat/${p.key}">${icon('MessagesSquare',16)} 向本文提问</a>`:''}${pdfLink(p,i)}${original(p)}${expand?btn('citations','引用该文','Network','secondary',`data-i="${i}"`)+btn('references','参考文献','BookOpen','secondary',`data-i="${i}"`):''}</div>
 ${p.purged?'<p class="hint">该文献已从文献库彻底删除，以下内容来自历史报告。</p>':''}
 ${p.abstract?`<details><summary>${p.source==='本地 PDF'?'原文预览':'论文摘要'}</summary><p>${esc(p.abstract)}</p></details>`:''}
 ${db.visualEvidence&&p.local&&!p.purged?visualPanel(i):''}
 ${r.analysis?reading(i):['贡献','方法','实验','局限'].map(k=>{let c=p.claims.find(x=>x.kind===k);return `<div class="finding"><b>${k} ${c?ref(c):''}</b><div>${c?esc(c.quote):'未提取到相关证据'}</div></div>`}).join('')}</div>`
}
function matrix(){
 return `<div class="panel"><h2>方法与实验对比</h2><p>原文可能涉及其他研究，请结合上下文核实。不同任务与指标不可直接排名。</p><div class="tablewrap"><table><thead><tr><th>论文</th>${['贡献','方法','实验','局限'].map(t=>'<th>'+t+'</th>').join('')}</tr></thead><tbody>
 ${r.papers.map((p,i)=>`<tr><th><a href="#run/${r.id}/paper/${i}">P${i+1} · ${esc(p.title)}</a></th>${['贡献','方法','实验','局限'].map(k=>{let c=p.claims.find(x=>x.kind===k);return `<td>${c?esc(c.gloss||c.quote)+' '+ref(c):'未提取'}</td>`}).join('')}</tr>`).join('')}</tbody></table></div></div>`
}
function renderRun(part='review',i=0){
 if(r.libraryOnly){
  app.innerHTML=`<a class="back" href="#library">${icon('ArrowLeft',16)} 返回文献库</a>${paper(0)}`
  return
 }
 tab=part||'review'
 let warnings=r.trace.filter(t=>t.warning).length
 let info=r.papers.map(p=>p.level)
 let body=tab==='review'?review():tab==='paper'?paper(i):tab==='matrix'?(r.analysis?insightMatrix(i):matrix()):tab==='gaps'&&r.analysis?gapAnalysis():tab==='notes'?`<div class="panel"><h2>研读笔记</h2><textarea id="notes" maxlength="30000" placeholder="记录你的想法、待验证的结论或后续问题…">${esc(r.notes)}</textarea>${btn('save-notes','保存笔记','Check','primary')}</div>`:`<div class="panel"><h2>执行记录</h2><p>共 ${r.elapsed} 秒 · ${info.filter(x=>x==='全文').length} 篇全文 · ${info.filter(x=>x==='摘要').length} 篇摘要 · ${info.filter(x=>x==='题录').length} 篇题录 · 四类证据覆盖率 ${Math.round(claims().length/(4*info.length)*100)}%</p>${metrics(r)}${traceHTML(r.trace)}</div>`
 app.innerHTML=`<a class="back" href="#home">${icon('ArrowLeft',16)} 返回工作台</a><div class="row reporthead"><div class="flex"><h1>${esc(r.query)}</h1><p>${r.agentGraph?'Agent 工作流 · ':r.deep?'深度研读 · ':''}${esc(r.mode)} · ${info.length} 篇论文 · ${claims().length} 条证据 ${warnings?`· <a href="#run/${r.id}/trace">${warnings} 条提示</a>`:''}</p></div>${r.papers.some(p=>!p.purged&&p.level!=='题录')?`<a class="secondary" href="${qaLink(r.papers.filter(p=>!p.purged&&p.level!=='题录').map(p=>p.key))}">${icon('MessagesSquare',16)} 论文问答</a>`:''}${btn('export','导出报告','Download','primary')}</div>
 <div class="tabs">${[['review','研读综述'],['paper','单篇精读'],['matrix','论文对比'],...(db.insights&&r.papers.length>1?[['gaps','研究空白']]:[]),['notes','我的笔记'],['trace','执行记录']].map(([k,t])=>`<a href="#run/${r.id}/${k}" class="${tab===k?'active':''}">${t}</a>`).join('')}</div>${body}`
}
function exportsDialog(){
 modal('导出报告',Object.entries({'report.zip':'基础数据包（6 项）','office.zip':'办公文件包（4 项）','review.docx':'Word 研读报告','comparison.xlsx':'Excel 对比与证据','briefing.pptx':'PowerPoint 组会汇报','review.pdf':'PDF 研读报告','review.md':'文献综述','papers.bib':'BibTeX 引用','comparison.csv':'论文对比','evidence.jsonl':'原文证据','trace.jsonl':'执行记录','eval_summary.md':'评测摘要'}).filter(([f])=>db.tasks||!['office.zip','review.docx','comparison.xlsx','briefing.pptx','review.pdf'].includes(f)).map(([f,t])=>`<a class="item" href="/download/${r.id}/${f}" download>${icon('Download',16)}${t}<div class="spacer"></div><small>${f}</small></a>`).join(''))
}
async function route(){
 const serial=++token
 dialog.close()
 const [screen,id,part,num]=location.hash.slice(1).split('/')
 $$('nav a').forEach(a=>a.classList.toggle('active',a.hash==='#'+(['library','history','chat'].includes(screen)?screen:'home')))
 try{
 db=await api('catalog')
 if(serial!==token)return
 $('#mode').textContent=model()?'模型模式':'本地模式'
 document.body.classList.toggle('legacy',!db.tasks)
 if(screen==='job')return await working(id,serial)
 if(screen==='chat'){await chatPage(id,serial);window.scrollTo(0,0);return}
 if(screen==='run'){
  const analyze=db.insights&&['paper','matrix','gaps'].includes(part)
  if(analyze&&db.visualEvidence)app.innerHTML='<div class="panel" aria-busy="true"><h2>正在解析论文证据…</h2><p>长文档和表格首次分析需要一些时间。</p></div>'
  const params=analyze?'?analysis=1'+(part==='paper'&&db.visualEvidence?'&paper='+Number(num||0):''):''
  const report=await api('runs/'+id+params)
  if(serial!==token)return
  r=report
  if(part==='matrix')Object.assign(r,matrixSelections.get(r.id))
  renderRun(part,Number(num||0))
 }else if(['library','history','chat'].includes(screen))collection(screen==='library')
 else home()
 window.scrollTo(0,0)
 }catch(e){app.innerHTML='<div class="empty">'+esc(e.message)+'<a href="#home">返回工作台</a></div>'}
}
document.addEventListener('click',async e=>{
 let b=e.target.closest('[data-act]')
 if(!b)return
 const act=b.dataset.act
 try{
 if(act.startsWith('library-'))return await libraryAction(act,b)
 if(act.startsWith('history-'))return await historyAction(act,b)
 if(act.startsWith('visual-'))return await visualAction(act,b)
 if(act==='settings')settings()
 await workflowAction(act,b)
 await qaAction(act,b)
 if(act==='close')dialog.close()
 if(act==='upload')$('#upload').click()
 if(act==='remove'){files.splice(+b.dataset.i,1);attach([])}
 if(act==='suggest'){$('#topic').value=b.textContent;$('#topic').focus()}
 if(act==='start'){b.disabled=true;await start()}
 if(act==='evidence')evidence(b.dataset.id)
 if(act.startsWith('detail-')||['model-gaps','matrix-columns','matrix-apply','matrix-csv'].includes(act))await readingAction(act,b)
 if(act==='export')exportsDialog()
 if(act==='save-notes'){await api('notes',{id:r.id,notes:$('#notes').value});notice('笔记已保存到本机')}
 if(act==='compare'||act==='gap-selected'){
 if(!chosen.size)return notice('请先勾选文献')
 if(chosen.size>10)return notice('对比研读或研究空白分析最多选择 10 篇')
 const selected=db.papers.filter(x=>chosen.has(x.key))
 if(db.insights&&selected.length===1){
  const p=selected[0]
  if(p.level==='题录')return notice('该文献缺少全文或摘要')
  location.hash='run/'+p.run+'/paper/'+p.index;return
 }
 if(db.insights&&selected.filter(p=>p.level!=='题录').length<2)return notice('请至少选择两篇有全文或摘要的论文')
 b.disabled=true
 const view=act==='gap-selected'?'gaps':'matrix'
 await submit({select:selected.map(x=>({run:x.run,index:x.index})),...(db.insights?{view,topic:view==='gaps'?'多篇文献研究空白分析':'多篇文献对比'}:{})})
 }
 if(['citations','references'].includes(act)){
 b.disabled=true;await submit({run:r.id,index:b.dataset.i,direction:act})
 }
 }catch(err){notice(err.message)}finally{if(act!=='library-remove')b.disabled=false}
})
dialog.addEventListener('click',e=>{
 const rect=dialog.getBoundingClientRect()
 if(e.target===dialog&&(e.clientX<rect.left||e.clientX>rect.right||e.clientY<rect.top||e.clientY>rect.bottom))dialog.close()
})
dialog.addEventListener('close',()=>{if(!dialog.open)dialog.replaceChildren()})
$('#settings').innerHTML=icon('Settings',20)
window.addEventListener('hashchange',route)
route()
