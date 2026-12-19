const visualKinds={table:'实验表格',figure:'图与曲线',algorithm:'算法伪代码',equation:'数学公式'}
let visualView
function visualPanel(index){
 return `<section class="visual-panel" data-paper="${index}"><div class="row wraprow"><h3>图表与公式</h3><div class="spacer"></div>
 ${btn('visual-load','查看图表原文','BookOpen','secondary')}</div>
 <p>查看结构化表格、图注、算法和公式截图，按 PDF 页码核对原文。</p><div class="visual-content"></div></section>`
}
function renderVisuals(view){
 const items=view.data.visuals.filter(item=>!view.kind||item.kind===view.kind)
 const count=items.length,last=Math.max(0,Math.ceil(count/6)-1)
 view.offset=Math.min(last,Math.max(0,view.offset))
 const cards=items.slice(view.offset*6,view.offset*6+6)
 const content=view.panel.querySelector('.visual-content')
 content.innerHTML=`<div class="visual-status">已扫描 ${view.data.pages} 页
 ${view.data.ocrPages.length?' · 本机 OCR '+view.data.ocrPages.length+' 页':''}
 ${view.data.unreadablePages.length?' · '+view.data.unreadablePages.length+' 页文字未识别':''}</div>
 <div class="row wraprow visual-filters">${Object.entries({'':'全部',...visualKinds}).map(([kind,label])=>
 btn('visual-filter',label,'','secondary',`data-kind="${kind}" aria-pressed="${view.kind===kind}"`)).join('')}</div>
 ${cards.map(item=>visualCard(view,item)).join('')||empty('本次未识别到对应区域')}
 ${last?`<div class="row visual-pagination">${btn('visual-page','上一页','','secondary',`data-step="-1" ${view.offset===0?'disabled':''}`)}
 <small>${view.offset+1} / ${last+1}</small>${btn('visual-page','下一页','','secondary',`data-step="1" ${view.offset===last?'disabled':''}`)}</div>`:''}`
}
function visualCard(view,item){
 const src='/visual/'+view.run+'/'+view.index+'/'+item.id+'.png'
 const answer=view.answers.get(item.id)
 return `<article class="visual-card"><div class="row wraprow"><span class="badge">${esc(visualKinds[item.kind])}</span>
 <a class="ref" href="/pdf/${view.run}/${view.index}#page=${item.page}" target="_blank">第 ${item.page} 页 ${icon('ArrowUpRight',14)}</a>
 <span class="spacer"></span>${item.crop==='page'?'<small>整页预览</small>':'<small>定位区域</small>'}</div>
 <h4>${esc(item.caption)}</h4>${item.rows?.length?detailTable(item.rows):''}
 ${item.text?`<pre class="visual-code">${esc(item.text)}</pre>`:''}
 <details><summary>查看 PDF 原图</summary><a href="${src}" target="_blank"><img loading="lazy" src="${src}" alt="${esc(item.caption)}"></a></details>
 ${db.visionModel?btn('visual-explain','视觉模型解读','Sparkles','secondary',`data-id="${item.id}"`):'<small>可在设置中配置视觉模型，按需解读当前截图。</small>'}
 <div class="visual-answer" aria-live="polite">${answer?`<b>${esc(answer.model)} · 第 ${answer.page} 页</b><p>${esc(answer.analysis)}</p>`:''}</div></article>`
}
async function visualAction(act,button){
 if(act==='visual-load'){
  const panel=button.closest('.visual-panel'),index=Number(panel.dataset.paper),run=r.id
  const body=panel.querySelector('.visual-content')
  button.disabled=true
  body.textContent='正在解析图表、公式与页码…'
  try{
   const data=await api('visuals/'+run+'/'+index)
   if(!panel.isConnected)return
   visualView={panel,index,run,data,kind:'',offset:0,answers:new Map()}
   renderVisuals(visualView)
   button.hidden=true
  }catch(e){body.textContent=e.message}
  return
 }
 const view=visualView
 if(!view?.panel.isConnected)return
 if(act==='visual-filter'){view.kind=button.dataset.kind;view.offset=0;renderVisuals(view)}
 if(act==='visual-page'){view.offset+=Number(button.dataset.step);renderVisuals(view)}
 if(act==='visual-explain'){
  const id=button.dataset.id,card=button.closest('.visual-card')
  modal('视觉模型解读',`<p>将当前 PDF 截图和图注发送到 ${esc(db.visionModel)}（${esc(db.visionBase)}），可能产生费用。</p>
  <div class="row wraprow">${btn('close','取消','','secondary')}${btn('visual-confirm','发送并解读','Sparkles','primary',`data-id="${id}"`)}</div>`)
  view.pending={id,card}
 }
 if(act==='visual-confirm'){
  const pending=view.pending
  if(!pending||pending.id!==button.dataset.id)return
  button.disabled=true
  dialog.close()
  const answer=pending.card.querySelector('.visual-answer')
  answer.textContent='正在解读图表…'
  try{
   const data=await api('visual-analysis',{id:view.run,index:view.index,visual:pending.id})
   if(!view.panel.isConnected)return
   view.answers.set(pending.id,data)
   renderVisuals(view)
  }catch(e){answer.textContent=e.message}
 }
}
