const {chromium}=require('playwright')
const assert=require('node:assert/strict')
;(async()=>{
 const b=await chromium.launch({channel:'chrome'})
 try{
  const p=await b.newPage({viewport:{width:1280,height:910}})
  const errors=[]
  p.on('pageerror',err=>errors.push(err.message))
  const home='http://127.0.0.1:18767/'
  await p.goto(home)
  await p.waitForSelector('#deep')
  await p.locator('#deep').check()
  await p.locator('#source').selectOption('本地文献')
  await p.locator('#topic').fill('Self-RAG')
  await p.locator('[data-act=start]').click()
  await p.getByRole('heading',{name:'确认选文'}).waitFor({timeout:60000})
  await p.locator('[data-act=confirm-papers]').click()
  await p.waitForSelector('.reporthead',{timeout:90000})
  assert((await p.locator('.reporthead').innerText()).includes('Agent 工作流'))
  await p.locator('[data-act=export]').click()
  for(const name of ['office.zip','review.docx','review.pdf','comparison.xlsx','briefing.pptx']){
   const wait=p.waitForEvent('download')
   await p.locator('dialog a[href$="'+name+'"]').click()
   const d=await wait
   assert.equal(d.suggestedFilename(),name)
   assert.equal(await d.failure(),null)
  }
  await p.keyboard.press('Escape')
  await p.goto(home+'#library')
  await p.locator('[data-act=zotero]').click()
  await p.waitForSelector('#zList .sourceRow')
  await p.locator('#zList input').first().check()
  assert.equal(await p.locator('#zCount').innerText(),'已选 1 / 10')
  await p.keyboard.press('Escape')
  await p.setViewportSize({width:390,height:844})
  assert(await p.evaluate(()=>document.body.scrollWidth<=innerWidth))
  assert.deepEqual(errors,[])
  console.log('Task, export, Zotero and mobile checks passed')
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
