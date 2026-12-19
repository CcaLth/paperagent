// The API key stays only in the password field until it is submitted to localhost.
function settings(){
 const configured=db.deepseek, external=db.model&&!configured
 modal('研读设置',`<div class="config">
 <div class="provider"><div class="fileicon">${icon('Sparkles',21)}</div><div class="flex"><h3>DeepSeek</h3><small>${configured?'密钥已配置 · '+(db.session?'本次运行':'环境变量'):'用于中文综述和论文问答'}</small></div>
 <a class="textLink" href="https://platform.deepseek.com/api_keys" target="_blank" rel="noreferrer">获取密钥 ${icon('ArrowUpRight',14)}</a></div>
 <label class="field">模型<select id="modelName">${db.choices.map(x=>`<option ${db.model===x?'selected':''}>${x}</option>`).join('')}</select></label>
 <label class="field">API Key<input id="secret" autocomplete="off" type="password" spellcheck="false" maxlength="512" placeholder="${configured?'已配置，留空沿用当前密钥':'填入 DeepSeek API Key'}"></label>
 <p>默认仅本次运行有效。测试连接只查询模型列表。</p>
 <div class="row">${btn('test-key','测试连接','Zap','secondary')}${db.session?btn('clear-key','移除本次密钥','','textLink'):''}</div>
 ${db.tasks?`<details class="keyOptions"><summary>macOS 钥匙串</summary><label class="row"><input type="checkbox" id="remember">保存设置时将密钥存入本机钥匙串</label><p>重启后可点击「读取密钥」，无需重新输入。仅管理 Paper Agent 自己的凭据。</p><div class="row">${btn('load-key','读取密钥','','secondary')}${btn('forget-key','删除已存密钥','','textLink')}</div></details>`:''}
 <div id="configStatus"  role="status"></div>
 <div class="permission"><label class="row"><input type="checkbox" id="enable" ${model()?'checked':''}><b>启用模型详读、综述与问答</b></label>
 <p>${external?'当前使用环境配置 '+esc(db.model)+'（'+esc(db.host)+'）。填入新密钥后将切换至 DeepSeek。':''}启用后会向模型发送问题、相关原文或综述证据${db.qaVersion?'，追问还会带上同一组文献最近两轮问答的节选':'和最近两次提问'}，可能产生费用。关闭后只在本机检索。</p>
 ${db.qaVersion?`<div class="qaPrefs">
 <label><input type="checkbox" id="supplement" ${localStorage.paperSupplement!=='off'?'checked':''}>允许模型补充背景知识，单独标明来源</label>
 <label><input type="checkbox" id="retry" ${localStorage.paperRetry!=='off'?'checked':''}>证据不足或引用无效时补查一次</label>
 <small>重试可能额外计费。每次提问最多 8 次模型调用，包括证据核查和补查。本机二次检索免费。</small></div>`:''}</div>
 ${btn('save-settings','保存设置','Check','primary wide')}
 ${db.visualEvidence?`<details class="keyOptions"><summary>多模态视觉模型（图表解读）</summary>
 <p>连接支持 OpenAI 图片输入格式的模型。配置仅本次运行有效，选中图表并确认后才发送截图。</p>
 <label class="field">API Base URL<input id="visionBase" type="url" placeholder="https://…/v1" value="${esc(db.visionBase)}"></label>
 <label class="field">视觉模型名称<input id="visionName" value="${esc(db.visionModel)}" placeholder="输入支持图片的模型 ID"></label>
 <label class="field">视觉 API Key<input id="visionKey" type="password" autocomplete="off" maxlength="512" placeholder="${db.visionModel?'已配置，留空沿用':'输入视觉服务的 API Key'}"></label>
 <div class="row wraprow">${btn('vision-save','保存视觉模型','Check','secondary')}${db.visionModel?btn('vision-clear','移除视觉配置','','textLink'):''}</div>
 <p id="visionStatus" role="status"></p></details>`:''}</div>`)
 $('#secret').oninput=()=>{$('#configStatus').textContent=''}
}
async function configure(act,button){
 const status=$('#configStatus')
 const key=$('#secret').value.trim(),name=$('#modelName').value
 const enable=$('#enable').checked
 const message=(text,ok=false)=>{status.textContent=text;status.className=ok?'success':'warn'}
 button.disabled=true
 try{
  if(act==='load-key'||act==='forget-key'){
   if(act==='forget-key'&&!button.dataset.confirm){
    button.dataset.confirm='1';button.textContent='确认删除并停用';return
   }
   const load=act==='load-key'
   Object.assign(db,await api('settings',{action:load?'load':'forget',name}))
   localStorage.paperModel='off';updateMode();settings()
   $('#configStatus').textContent=load?'已读取，勾选启用并保存即可使用。':'已删除已存密钥并停用。'
   return
  }
  if(act==='test-key'){
   message('正在验证密钥…',true)
   const result=await api('settings',{action:'test',name,key})
   message(result.listed?'连接成功，已找到所选模型。':'密钥验证成功，列表中未找到这个模型。',result.listed)
   return
  }
  if(act==='clear-key'){
   Object.assign(db,await api('settings',{action:'clear'}))
   localStorage.paperModel='off';dialog.close();updateMode();notice('本次输入的密钥已移除');return
  }
  if(enable&&!key&&!db.model)return message('请填写 API Key，或关闭模型功能后保存。')
  const remember=Boolean($('#remember')?.checked)
  if(key||remember||(db.deepseek&&name!==db.model))Object.assign(db,await api('settings',{action:'save',key,name,remember}))
 if(db.qaVersion){
  localStorage.paperSupplement=$('#supplement').checked?'on':'off'
  localStorage.paperRetry=$('#retry').checked?'on':'off'
 }
  localStorage.paperModel=enable?'on':'off'
  updateMode();dialog.close();notice(enable?'模型已启用':'已保存 · 当前为本地模式')
 }catch(e){message(e.message)}finally{button.disabled=false}
}
function updateMode(){
 $('#mode').textContent=model()?'模型模式':'本地模式'
 if($('#chatMode'))$('#chatMode').textContent=model()?db.model:'本地检索'
 if($('#askHint'))$('#askHint').textContent=model()?(db.qaVersion&&localStorage.paperRetry==='on'?'回答无效时自动重试一次，可能额外计费。':'点击引用核实回答。'):'当前仅检索原文。在设置中启用模型可生成中文回答。'
}
let qa
const starters=['Self-RAG 如何决定是否检索？','BERT 的预训练任务有哪些？','ReAct 如何结合推理和行动？']
function qaLink(keys){return '#chat/'+keys.join(',')}
async function chatPage(scope,serial){
 const state=await api('index')
 if(serial!==token)return
 const all=db.papers.filter(p=>p.level!=='题录')
 const selected=scope?scope.split(','):all.map(p=>p.key)
 const ctx=qa={all,state,selected:new Set(all.filter(p=>selected.includes(p.key)).map(p=>p.key)),serial,version:0,messages:[],busy:false}
 app.innerHTML=`<section class="qaHead"><h1>论文问答</h1><span id="qaStat"></span><div class="spacer"></div>
 ${btn('reindex','重建索引','RefreshCw','secondary')}</section>
 <div id="qaError" role="status" class="warn"></div>
 ${!db.qaVersion&&location.port==='8767'?`<div class="upgrade">旧版会话仍可使用。<a class="textLink" target="_blank" rel="noopener" href="http://127.0.0.1:8768/${qaLink([...ctx.selected])}">打开新版问答 ↗</a> · 新版需独立配置模型</div>`:''}
 <div class="qaLayout"><aside class="qaSources list"><div class="sourceHead"><b>检索范围</b><span id="chosenCount"></span><div class="spacer"></div>${btn('select-all','全选','','textLink')}</div>
 <label class="sourceFilter">${icon('Search',16)}<input id="filterPaper" aria-label="查找文献" placeholder="查找标题或作者"></label>
 <div id="sourceList"></div><a class="sourceFoot" href="#home">${icon('Plus',16)} 添加论文</a></aside>
 <section class="conversation list"><div class="chatBar"><span class="light"></span><b id="chatMode"></b><div class="spacer"></div>
 ${btn('erase','清空对话','Trash2','clearChat')}</div>
 <div id="thread" aria-live="polite"></div>
 <div class="promptBox"><div class="prompt"><textarea id="ask" aria-label="向论文提问" maxlength="1000" rows="2" placeholder="向选中的论文提问…"></textarea>
 ${btn('ask','','ArrowUp','primary send','aria-label="发送问题"')}</div>
 <div class="promptFoot"><span id="askHint"></span>${btn('settings','设置','Settings','textLink')}</div></div></section></div>`
 updateMode()
 $('#filterPaper').oninput=drawPapers
 $('#sourceList').onchange=e=>{
  if(ctx.busy)return
  if(e.target.checked)ctx.selected.add(e.target.value);else ctx.selected.delete(e.target.value)
  changedScope()
 }
 $('#ask').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();ask()}}
 drawPapers();await getMessages(ctx)
 if(state.running||state.documents<all.length)pollIndex(ctx)
}
function drawPapers(){
 const {all,state,selected,busy}=qa
 const filter=$('#filterPaper').value.toLowerCase().trim()
 $('#qaStat').textContent=`${state.documents} 篇已索引 · ${state.chunks.toLocaleString('zh-CN')} 个片段`
 $('#qaError').textContent=state.running?'正在建立索引 · '+(state.current||'请稍候'):state.error
 $('#chosenCount').textContent=selected.size
 $('[data-act="reindex"]').disabled=state.running||busy
 $('[data-act="select-all"]').textContent=selected.size===all.length?'清空':'全选'
 $('[data-act="select-all"]').disabled=busy
 $('#sourceList').innerHTML=all.filter(p=>(p.title+' '+p.authors.join(' ')).toLowerCase().includes(filter)).map(p=>`<label class="sourceRow ${selected.has(p.key)?'chosen':''}"><input type="checkbox" value="${p.key}" ${selected.has(p.key)?'checked':''} ${busy?'disabled':''}><span class="flex"><strong title="${esc(p.title)}">${esc(p.title)}</strong><small>${esc([p.year,p.source,state.keys.includes(p.key)?p.level:'待索引'].filter(Boolean).join(' · '))}</small></span></label>`).join('')||empty('无匹配论文')
 $('[data-act="ask"]').disabled=busy||!selected.size||[...selected].some(k=>!state.keys.includes(k))
 $('#ask').placeholder=!selected.size?'请先选择论文':(!busy&&$('[data-act="ask"]').disabled?'正在等待所选论文完成索引…':'向选中的论文提问…')
}
async function pollIndex(ctx){
 for(let i=0;i<360&&ctx.serial===token;i++){
  await new Promise(done=>setTimeout(done,1600))
  if(ctx.serial!==token)return
  try{
   const state=await api('index')
   if(ctx.serial!==token)return
   ctx.state=state;drawPapers()
   if(!state.running&&i>0&&(state.error||ctx.all.every(p=>state.keys.includes(p.key))))return
  }catch(e){if(ctx.serial===token)$('#qaError').textContent=e.message;return}
 }
}
function changedScope(){
 const hash=qa.selected.size===qa.all.length?'#chat':qaLink([...qa.selected])+(qa.selected.size?'':'none')
 history.replaceState(null,'',hash)
 if($('.upgrade a'))$('.upgrade a').hash=hash
 drawPapers();getMessages(qa).catch(e=>notice(e.message))
}
async function getMessages(ctx){
 const version=++ctx.version
 const data=ctx.selected.size?await api('chat',{action:'history',keys:[...ctx.selected]}):{messages:[]}
 if(ctx.serial!==token||version!==ctx.version)return
 ctx.messages=data.messages
 drawThread(ctx)
}
function chatCitation(r,i){
 return btn('chat-ref',esc(r.id)+' · '+(r.page?'第 '+r.page+' 页':'摘要'),'','ref',`data-i="${i}" data-id="${r.id}"`)
}
// Existing servers keep the model key in memory. They can load the new web UI
// without a restart, but still use the question itself as the search query.
const baselineTerm=/^(?:(?:本文|论文)(?:中|的)?\s*)?(?:baselines?|(?:实验|对比)?基线(?:模型|方法)?|对比方法)\s*(?:是什么|有哪些|是哪几种|是哪些)?[？?。]?$/i
const legacyExpansion='\nWhat are the baseline approaches for comparison in this paper? List the baselines, explaining each approach.'
function legacyQuestion(q){
 if(baselineTerm.test(q))return q+legacyExpansion
 const hint=new Map([
  ['创新点','What are the main contributions and novel ideas proposed in this paper?'],
  ['基础原理','How does the proposed framework work? Overview of the architecture, core modules and components.'],
  ['怎么实现','How is the proposed framework implemented step by step? Describe the modules and their implementation details.'],
  ['实验结果','What are the main results in the performance comparison table?'],
  ['局限性','What limitations and failure cases do the authors report?']
 ]).get(q.replace(/[？?。]$/,''))
 return hint?q+'\n'+hint:q
}
function originalQuestion(q){
 const short=q.split('\n',1)[0]
 return short!==q&&legacyQuestion(short)===q?short:q
}
// Show literal list headings only for an explicit, complete, numbered list.
// Never combine names from different papers, sections or non-adjacent pages.
function baselineExcerpts(refs,i){
 if(!refs.length||refs.some(r=>r.key!==refs[0].key))return ''
 const counts=['zero','one','two','three','four','five','six','seven','eight','nine']
 const pages=[...refs].sort((a,b)=>a.page-b.page)
 for(const start of pages){
  const lead=/\b(?:following\s+)?(two|three|four|five|six|seven|eight|nine|[2-9])\s+baselines?(?:\s+(?:methods|approaches))?(?:\s+for comparison)?\s*:\s*(?=\(1\))/i.exec(start.content)
  if(!lead)continue
  const count=Number(lead[1])||counts.indexOf(lead[1].toLowerCase())
  const items=[]
  let last=start.page
  for(const r of pages.slice(pages.indexOf(start))){
   if(r.section!==start.section||r.page-last>1)break
   const part=r===start?r.content.slice(lead.index+lead[0].length):r.content
   const matches=Array.from(part.matchAll(/\((\d+)\)\s*([^:;.()]{1,60}):/g))
   if(!matches.length||matches[0].index>100)break
   for(const [,n,name] of matches){
    if(Number(n)!==items.length+1||!name.trim())return ''
    items.push('<li>'+esc(name.trim())+' '+chatCitation(r,i)+'</li>')
    if(items.length===count)return '<p>原文列出的实验基线</p><ol class="baselineList">'+items.join('')+'</ol>'
   }
   last=r.page
  }
 }
 return ''
}
function chatMessage(m,i){
 const question=originalQuestion(m.question)
 const baseline=baselineTerm.test(question)
 const list=baseline&&!m.answer.length?baselineExcerpts(m.refs,i):''
 const retry=baseline&&m.warning&&!m.answer.length&&!list?btn('local-baseline','在本机重新检索实验基线','RefreshCw','textLink',`data-i="${i}"`):''
 const map=Object.fromEntries(m.refs.map(x=>[x.id,x]))
 const answers=m.answer.map((x,j)=>`<div class="answerText">${m.answer.length>1?`<span class="answerIndex">${j+1}.</span> `:''}${esc(x.text)} ${x.refs.filter(id=>map[id]).map(id=>chatCitation(map[id],i)).join(' ')}</div>`).join('')
 const supplement=m.supplement?`<aside class="knowledgeNote"><b>模型知识补充</b><small>背景解释，未经所选论文核实</small><div>${esc(m.supplement)}</div></aside>`:''
 const trace=[m.reflection?'补查 · '+m.reflection.replace(/[<>]/g,''):'',m.rounds>1?'检索 '+m.rounds+' 轮':'',m.audited?'模型证据核查通过':'',m.calls?'模型调用 '+m.calls+' 次':'',m.repaired?'已修复引用格式':'',m.omitted?'已隐藏引用无效的内容':''].filter(Boolean).join(' · ')
 const again=!retry&&m.warning&&!answers&&db.qaVersion?btn('edit-question','重新编辑问题','SquarePen','textLink',`data-i="${i}"`):''
 const hits=m.refs.map((x,j)=>`<div class="passage"><div class="row">${chatCitation(x,i)}<strong>${esc(x.title)}</strong></div><p>${esc(x.content)}</p></div>`)
 return `<div class="bubble">${esc(question)}</div>
 <div class="response"><div class="responseLabel">${icon(answers||supplement?'Sparkles':'FileSearch',17)} ${esc(m.mode)}${trace?`<small>${esc(trace)}</small>`:''}</div>
 ${m.focus?`<div class="qaFocus">${esc(m.focus)}</div>`:''}
 ${m.warning?`<p class="warn">${esc(m.warning)}</p>`:''}
 ${retry||again}${answers}${supplement}
 ${answers?'':(list||(supplement?'<p>以下为检索到的原文，未能据此生成带引用的回答。</p>':'<p>以下是匹配度较高的原文。点击页码查看完整片段和出处。</p>'))+hits.slice(0,2).join('')}
 ${hits.length>(answers?0:2)?`<details><summary>${answers?'查看检索证据':'更多匹配片段'}（${answers?hits.length:hits.length-2}）</summary>${hits.slice(answers?0:2).join('')}</details>`:''}</div>`
}
function drawThread(ctx,pending='',useModel=model()){
 const thread=$('#thread')
 const count=ctx.selected.size
 const prompts=count===ctx.all.length?starters:['主要贡献和研究方法是什么？','实验使用了哪些数据集和指标？','研究有哪些局限？']
 thread.innerHTML=ctx.messages.map(chatMessage).join('')+(pending?`<div class="bubble">${esc(pending)}</div><div class="responseLabel">${icon('LoaderCircle')} ${useModel?'正在检索原文并生成回答…':'正在检索原文…'}</div>`:'')
 if(!thread.innerHTML)thread.innerHTML=`<div class="welcome"><div class="qaSymbol">${icon('MessagesSquare',32)}</div><h2>${count?'想从论文中了解什么？':'选择论文开始提问'}</h2><p>${count?'在选中的 '+count+' 篇论文中查找证据，点击引用可查看原文。':'在文献列表勾选一篇或多篇论文。'}</p>
 ${count?prompts.map(t=>btn('prompt',esc(t)+icon('ArrowUpRight',16),'','sampleQ')).join(''):''}</div>`
 $('[data-act="erase"]').disabled=ctx.busy||!ctx.messages.length
 const target=Array.from(thread.querySelectorAll('.bubble')).pop()
 thread.scrollTop=target?target.offsetTop-14:0
}
async function ask(localQuestion=''){
 const ctx=qa,box=$('#ask'),question=localQuestion||box.value.trim()
 if(ctx.busy)return
 if($('[data-act="ask"]').disabled)return notice(ctx.selected.size?'所选论文尚未完成索引，请稍后再试':'请先勾选需要检索的论文')
 if(!question){box.focus();return}
 const useModel=!localQuestion&&model()
 const search=!db.baselineQuery?legacyQuestion(question):question
 ctx.busy=true;ctx.version++
 if(!localQuestion)box.value=''
 drawPapers();drawThread(ctx,question,useModel)
 try{
  const answer=await api('chat',{action:'ask',keys:[...ctx.selected],question:search,model:useModel,
   supplement:Boolean(db.qaVersion&&useModel&&localStorage.paperSupplement==='on'),
   retry:Boolean(db.qaVersion&&useModel&&localStorage.paperRetry==='on')})
  ctx.messages.push(answer)
  ctx.messages=ctx.messages.slice(-20)
 }catch(e){if(!localQuestion&&!box.value)box.value=question;notice(e.message)}
 finally{
  ctx.busy=false
  if(ctx.serial===token){drawPapers();drawThread(ctx);box.focus()}
 }
}
async function qaAction(act,b){
 if(['vision-save','vision-clear'].includes(act)){
  b.disabled=true
  const status=$('#visionStatus')
  try{
   Object.assign(db,await api('settings',{action:act,base:$('#visionBase').value,
       name:$('#visionName').value,key:$('#visionKey').value}))
   $('#visionKey').value=''
   if(act==='vision-clear')$('#visionName').value=''
   status.textContent=act==='vision-save'?'视觉模型已保存，重新打开单篇精读后可使用。':'视觉模型配置已移除。'
   status.className='success'
  }catch(e){status.textContent=e.message;status.className='warn'}
  return
 }
 if(['test-key','save-settings','clear-key','load-key','forget-key'].includes(act))return configure(act,b)
 if(act==='ask-selected'){
  const ids=db.papers.filter(p=>chosen.has(p.key)&&p.level!=='题录').map(p=>p.key)
  if(!ids.length)return notice('请先勾选有全文或摘要的论文')
  location.hash=qaLink(ids);return
 }
 if(!qa||qa.serial!==token)return
 if(act==='select-all'){
  qa.selected=qa.selected.size===qa.all.length?new Set():new Set(qa.all.map(p=>p.key))
  changedScope()
 }
 if(act==='prompt'){$('#ask').value=b.textContent;$('#ask').focus()}
 if(act==='ask')await ask()
 if(act==='edit-question'){
  if($('#ask').value.trim())return notice('请先处理输入框中的草稿')
  $('#ask').value=originalQuestion(qa.messages[b.dataset.i].question);$('#ask').focus()
 }
 if(act==='local-baseline')await ask(originalQuestion(qa.messages[b.dataset.i].question))
 if(act==='chat-ref'){
  const x=qa.messages[b.dataset.i].refs.find(a=>a.id===b.dataset.id)
  modal('原文证据 · '+x.id,`<h3>${esc(x.title)}</h3><p>${esc(x.section)}${x.page?' · 第 '+x.page+' 页':''}</p><blockquote>${esc(x.content)}</blockquote>${(x.context||[]).map(c=>`<p>${c.side==='before'?'前文':'后文'}</p><blockquote>${esc(c.text)}</blockquote>`).join('')}
  <div class="row">${x.page?`<a target="_blank" class="secondary" href="/pdf/${x.origin}/${x.idx}#page=${x.page}">${icon('FileText',16)} 打开 PDF 第 ${x.page} 页</a>`:''}${original(x)}</div>`)
 }
 if(act==='reindex'){
  b.disabled=true;await api('index',{action:'rebuild'});notice('已开始重建索引');pollIndex(qa)
 }
 if(act==='erase')modal('清空当前对话？','<p>会删除当前文献组合的问答记录。论文和研读笔记将保留。</p>'+btn('erase-yes','确认清空','Trash2','primary wide'))
 if(act==='erase-yes'){
  b.disabled=true;await api('chat',{action:'clear',keys:[...qa.selected]});dialog.close()
  qa.messages=[];drawThread(qa)
 }
}
