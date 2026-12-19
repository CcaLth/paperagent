// Evidence is resolved against the currently displayed report only.
const matrixSelections=new Map()
function insightField(c,compact=false){
 if(!c)return '<span class="missing">未提取到明确原文</span>'
 const labels=c.labels.map(x=>`<span class="measure">${esc(x)}</span>`).join('')
 if(compact&&labels)return `<div class="measures">${labels}</div>${ref(c)}`
 return `${labels?`<div class="measures">${labels}</div>`:''}<span>${esc(c.gloss||c.quote)}</span> ${ref(c)}`
}
function shortReading(i){
 const fields=r.analysis.profiles[i]
 const items=[['背景','研究背景'],['创新','创新点'],['方法','研究方法'],['实验','实验设计'],['不足','不足与展望']]
 if(!Object.keys(fields).length)return empty('没有可分析的原文。请补充摘要或上传可读取的 PDF。')
 return `<div class="profileIntro">本地提取 · 点击页码查看原文。未提取到的内容可能仍在论文中。</div>
 <div class="reading">${items.map(([key,label],n)=>`<section class="readRow">
 <h3><small>0${n+1}</small>${label}</h3>
 <div>${insightField(fields[key])}
 ${key==='实验'?`<dl class="experiment">${['数据集','指标','结果'].map(t=>`<dt>${t}</dt><dd>${insightField(fields[t],t!=='结果')}</dd>`).join('')}</dl>`:''}</div></section>`).join('')}</div>`
}
function detailTable(rows){
 if(!rows?.length)return ''
 return `<div class="detailTable" tabindex="0"><table><thead><tr>${rows[0].map(v=>'<th>'+esc(v)+'</th>').join('')}</tr></thead><tbody>${rows.slice(1).map(line=>'<tr>'+line.map(v=>'<td>'+esc(v)+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`
}
// Reports made by a still-running 3.3 service may have profiles but no detailed cache.
function legacyReading(i){
 const fields=r.analysis.profiles[i],p=r.papers[i]
 const sections=['研究背景','核心创新','方法拆解','实验与结果','局限与展望'].map(title=>({title,items:[]}))
 const lanes={背景:0,创新:1,贡献:1,方法:2,实验:3,数据集:3,指标:3,结果:3,不足:4,局限:4}
 const seen=new Set()
 for(const c of [...Object.values(fields),...p.claims]){
  if(seen.has(c.quote)||lanes[c.kind]===undefined)continue
  seen.add(c.quote)
  sections[lanes[c.kind]].items.push({label:c.kind,text:c.gloss||c.quote,evidence:[c]})
 }
 for(const x of r.review){
  const ev=p.claims.filter(c=>x.refs.includes(c.id))
  if(!ev.length||ev.length!==x.refs.length||seen.has(x.text)||ev.some(c=>c.gloss===x.text))continue
  sections[lanes[ev[0].kind]??1].items.push({label:'报告解读',text:x.text,evidence:ev})
 }
 return {sections,kind:'报告与原文'}
}
function reading(i){
 if(!r.readings)r.readings=r.papers.map((_,n)=>legacyReading(n))
 const stored=r.readings[i]
 const rich=stored?.view==='local'?stored.localGuide:stored?.view==='curated'?stored.curatedGuide:stored
 const modelBtn=db.researchFlow&&model()&&!r.papers[i].purged&&r.papers[i].level!=='题录'?
    btn('detail-generate',stored?.kind==='AI 深度精读'?'重新生成 AI 深度精读':'生成 AI 深度精读','Sparkles','secondary',
        'title="生成与复核通常使用两次模型调用，修订时最多四次" data-paper="'+i+'"'):''
 if(!rich?.sections?.length)return modelBtn+shortReading(i)
 const views=stored.localGuide?[
   [stored.kind,'preferred'],...(stored.curatedGuide&&stored.kind==='AI 深度精读'?[['人工详读','curated']]:[]),['本地精读','local']
 ]:[]
 const count=rich.sections.reduce((n,s)=>n+s.items.length,0)
 const content=rich.sections.map((section,k)=>{
  const items=section.items.map((item,j)=>{
   const pages=[...new Set(item.evidence.map(e=>e.page))]
   const citations=pages.map(page=>btn('detail-ref',page?'第 '+page+' 页':'摘要','','ref',`data-paper="${i}" data-part="${k}" data-point="${j}" data-page="${page||0}"`)).join('')
   return `<article class="detailPoint"><h4>${esc(item.label)}</h4><div>${esc(item.text)} ${item.attribution?`<span class="detailSource">${esc(item.attribution)}</span>`:''} ${citations}</div>${detailTable(item.table)}</article>`
  }).join('')
  return `<section class="readRow" id="detail-${k}"><h3><small>0${k+1}</small>${esc(section.title)}</h3>
   <div>${items||'<span class="missing">当前原文中没有提取到这一部分的可靠证据。</span>'}</div></section>`
 }).join('')
 const quick=rich.paperType?rich.sections.map((part,k)=>`<section class="readRow"><h3>${esc(part.title)}</h3><div>${part.items.length?esc(part.items[0].text):'<span class="missing">未找到可靠依据</span>'}
  ${part.items.length?[...new Set(part.items[0].evidence.map(e=>e.page))].map(page=>btn('detail-ref',page?'第 '+page+' 页':'摘要','','ref','data-paper="'+i+'" data-part="'+k+'" data-point="0" data-page="'+(page||0)+'"')).join(''):''}</div></section>`).join(''):shortReading(i)
 return `<div class="detailControls"><div><b>${esc(rich.kind)}</b> ${rich.paperType?' · '+esc(rich.paperType):''}${rich.domain?' · '+esc(rich.domain):''} · ${count} 个要点 · 点击页码核对原文</div>
 ${modelBtn}<div class="detailSwitch">${btn('detail-mode','详细精读','','','aria-pressed="true" data-show="full"')}${btn('detail-mode','速览','','','aria-pressed="false" data-show="short"')}</div></div>
 ${views.length?`<div class="detailNav readingSources" aria-label="精读来源">${views.map(([label,view])=>btn('detail-view',esc(label),'','','data-paper="'+i+'" data-view="'+view+'" aria-pressed="'+((stored.view||'preferred')===view)+'"')).join('')}</div>`:''}
 <div id="fullReading"><div class="detailNav">${rich.sections.map((s,k)=>btn('detail-jump',esc(s.title),'','',`data-part="${k}"`)).join('')}</div>
 <div class="reading detailed">${content}</div></div>
 <div id="shortReading" hidden>${quick}</div>`
}
async function readingAction(act,b){
 const item=r, serial=token
 if(act==='detail-view'){
  const i=Number(b.dataset.paper)
  r.readings[i].view=b.dataset.view
  renderRun('paper',i)
 }
 if(act==='detail-generate'){
  const i=Number(b.dataset.paper)
  b.disabled=true
  const label=b.textContent
  b.textContent='正在生成并复核…'
  try{
   const previous=item.readings[i]
   const data=await api('reading',{id:item.id,index:i,model:model(),refresh:previous?.kind==='AI 深度精读'})
   if(serial!==token)return
   item.readings[i]={...data.guide,localGuide:previous?.localGuide||previous,
     curatedGuide:previous?.curatedGuide}
   renderRun('paper',i)
  }finally{b.textContent=label}
 }
 if(act==='model-gaps'){
  b.disabled=true
  const label=b.textContent
  b.textContent='正在分析…'
  try{
   const data=await api('research-gaps',{id:item.id,model:model()})
   if(serial!==token)return
   item.modelGaps=data
   renderRun('gaps')
  }finally{b.textContent=label}
 }
 if(act==='matrix-columns'){
  const active=item.matrixFields||matrixDefaults(Number(b.dataset.view))
  modal('设置对比列',`<div class="matrixOptions">${Object.entries(matrixHead).map(([k,t])=>`<label><input type="checkbox" value="${k}" ${active.includes(k)?'checked':''}>${t}</label>`).join('')}</div>
   <label class="field">自定义列名或检索问题，每行一项，最多五项<textarea id="matrixCustom" rows="5" aria-label="自定义对比列" placeholder="参数量&#10;训练成本">${esc(item.customMatrix?.columns.join('\n'))}</textarea></label>
   ${btn('matrix-apply','应用','','primary','data-view="'+b.dataset.view+'"')}`)
 }
 if(act==='matrix-apply'){
  const columns=$('#matrixCustom').value.split(/\n/).map(x=>x.trim()).filter(Boolean)
  const fields=$$('.matrixOptions input:checked').map(x=>x.value)
  if(!fields.length&&!columns.length)return notice('请至少保留一列')
  b.disabled=true
  const data=columns.length?await api('matrix',{id:item.id,columns}):null
  if(serial!==token||!dialog.open)return
  item.matrixFields=fields
  item.customMatrix=data
  matrixSelections.set(item.id,{matrixFields:fields,customMatrix:data})
  dialog.close()
  renderRun('matrix',Number(b.dataset.view))
 }

 if(act==='matrix-csv'){
  const encode=value=>'"'+(/^[=+@-]/.test(value.trim())?"'":'')+value.replaceAll('"','""')+'"'
  const table=$('.studyTable')
  const csv=[...table.rows].map(row=>[...row.cells].map(c=>encode(c.innerText.replace(/\s*\n\s*/g,' ').trim())).join(',')).join('\r\n')
  const url=URL.createObjectURL(new Blob(['\ufeff'+csv],{type:'text/csv;charset=utf-8'}))
  const a=document.createElement('a')
  a.href=url
  a.download='paper-comparison.csv'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(url),1000)
 }
 if(act==='detail-mode'){
  const full=b.dataset.show==='full'
  $('#fullReading').hidden=!full
  $('#shortReading').hidden=full
  $$('.detailSwitch button').forEach(x=>x.setAttribute('aria-pressed',String(x===b)))
 }
 if(act==='detail-jump')$('#detail-'+b.dataset.part)?.scrollIntoView({block:'start'})
 if(act==='detail-ref'){
  const {paper,part,point,page}=b.dataset
  const stored=r.readings[paper]
  const active=stored.view==='local'?stored.localGuide:stored.view==='curated'?stored.curatedGuide:stored
  const entry=active.sections[part].items[point]
  const matches=entry.evidence.filter(e=>Number(e.page)===Number(page))
  const p=r.papers[paper]
  modal(entry.label,`<h3>${esc(p.title)}</h3>
  ${matches.map(c=>`<p>${esc(c.section)} · ${c.page?'第 '+c.page+' 页':'摘要'}</p><blockquote>${esc(c.quote)}</blockquote>`).join('')}
  <div class="row wraprow">${Number(page)?pdfLink(p,Number(paper),Number(page)):''}${original(p)}</div>`)
 }
}

const matrixHead={背景:'研究背景',创新:'创新点',方法:'研究方法',实验:'实验设置',不足:'不足与展望',数据集:'数据集',指标:'评价指标',结果:'实验结果摘录'}
const matrixDefaults=variant=>variant===1?['背景','创新','方法','不足']:['方法','数据集','指标','结果']
function insightMatrix(variant=0){
 const compare=variant===1
 const columns=r.matrixFields||matrixDefaults(variant)
 const custom=r.customMatrix
 const head=matrixHead
 return `<section class="panel study"><div class="studyTitle"><h2>论文横向对比</h2>
 <div class="matrixSwitch">${['方法与实验','创新与不足'].map((t,i)=>`<a href="#run/${r.id}/matrix/${i}" ${i===Number(compare)?'aria-current="page"':''}>${t}</a>`).join('')}</div></div>
 <p>每列独立摘录，指标和结果可能来自不同实验。请先核实任务、数据集和评测口径。</p>
 <div class="tablewrap"><table class="studyTable ${compare?'themes':'experiments'}"><thead><tr><th>论文</th>${columns.map(k=>'<th>'+head[k]+'</th>').join('')}${custom?.columns.map(k=>'<th>'+esc(k)+'</th>').join('')||''}</tr></thead><tbody>
 ${r.papers.map((p,i)=>`<tr><th scope="row"><a class="paperTitle" href="#run/${r.id}/paper/${i}"><small>P${i+1} · ${esc(p.year||p.level)}</small>${esc(p.title)}</a></th>${columns.map(k=>`<td data-label="${head[k]}"><div>${insightField(r.analysis.profiles[i][k],['数据集','指标'].includes(k))}</div></td>`).join('')}${custom?.cells[i].map((c,j)=>`<td data-label="${esc(custom.columns[j])}"><div>${insightField(c)}</div></td>`).join('')||''}</tr>`).join('')}
 </tbody></table></div>
 <div class="studyFoot">${db.researchFlow?btn('matrix-columns','设置对比列','SlidersHorizontal','secondary','data-view="'+variant+'"'):''}${r.matrixFields?btn('matrix-csv','导出当前列 CSV','Download','textLink'):`<a class="textLink" href="/download/${r.id}/comparison.xlsx" download>${icon('Download',16)} 导出 Excel</a>`}
 ${r.papers.length>1?`<a class="textLink" href="#run/${r.id}/gaps">查看研究空白 ${icon('ArrowRight',16)}</a>`:''}</div></section>`
}
function gapAnalysis(){
 const a=r.analysis
 const byId=Object.fromEntries([...a.profiles.flatMap(p=>Object.values(p)),...(r.modelGaps?.evidence||[])].map(c=>[c.id,c]))
 const limits=a.profiles.map((p,i)=>p['不足']?`<div class="finding"><b><a href="#run/${r.id}/paper/${i}">P${i+1} · ${esc(r.papers[i].title)}</a></b>${insightField(p['不足'])}</div>`:'').join('')
 return `<section class="panel study"><div class="studyTitle"><h2>研究空白分析</h2><a class="textLink" href="#run/${r.id}/matrix">核对实验数据 ${icon('ArrowRight',16)}</a></div>
 <p>根据所选论文的原文线索生成待验证的问题。引用用于核对线索，不能证明整个领域尚未研究。</p>
 ${db.researchFlow&&model()&&r.papers.length>1?btn('model-gaps',r.modelGaps?'重新分析研究空白':'用模型分析研究空白','Sparkles','secondary'):''}
 ${(r.modelGaps?.items||a.gaps).map((g,i)=>`<article class="gap"><div class="gapMeta">方向 0${i+1} <span>·</span> ${esc(g.title)}</div><h3>${esc(g.question)}</h3>
 <div class="gapBasis">${esc(g.reason)} ${g.refs.map(id=>ref(byId[id])).join(' ')}</div>
 <div class="proposal"><b>${icon('FlaskConical',16)} 验证方案</b>${esc(g.design)}</div></article>`).join('')||empty('需要至少两篇有可用证据的不同论文。请在文献库中重新选择。')}
 <div class="studyFoot"><a class="textLink" href="#library">${icon('LibraryBig',16)} 重新选文献</a><a class="textLink" href="/download/${r.id}/comparison.xlsx" download>${icon('Download',16)} 导出 Excel</a></div></section>
 <section class="panel limits"><h2>原文中的不足与展望</h2><p>以下摘录独立于上面的研究建议。请结合章节核实作者讨论的是自身方法还是已有工作。</p>${limits||empty('未找到明确的局限或后续方向。')}</section>`
}
