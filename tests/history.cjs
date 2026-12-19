const {chromium}=require('playwright')
const assert=require('node:assert/strict')

async function main(){
 const browser=await chromium.launch({channel:'chrome',headless:true})
 try{
  const page=await browser.newPage()
  const base='http://127.0.0.1:18767'
  const topic='研读历史永久删除测试'
  const pdf=await page.request.get(base+'/pdf/rag/0')
  assert.equal(pdf.status(),200)
  const start=await page.request.post(base+'/api/jobs',{data:{
   topic,files:[{name:'History fixture.pdf',data:(await pdf.body()).toString('base64')}]
  }})
  assert.equal(start.status(),200)
  const {id}=await start.json()
  await page.goto(base+'/#job/'+id)
  await page.waitForURL('**/#run/'+id)
  await page.getByRole('link',{name:'我的笔记'}).click()
  await page.locator('#notes').fill('删除记录时要清除的测试笔记')
  await page.getByRole('button',{name:'保存笔记'}).click()
  await page.getByText('笔记已保存到本机').waitFor()
  const run=await (await page.request.get(base+'/api/runs/'+id)).json()
  assert.equal(run.notes,'删除记录时要清除的测试笔记')
  const [paper]=run.papers
  assert.equal((await page.request.get(base+'/download/'+id+'/report.zip')).status(),200)
  await page.getByRole('link',{name:'研读历史',exact:true}).click()
  const button=page.getByRole('button',{name:'彻底删除 '+topic})
  await button.click()
  await page.getByRole('button',{name:'取消',exact:true}).click()
  await button.waitFor()
  assert.equal((await page.request.get(base+'/api/runs/'+id)).status(),200)
  await button.click()
  await page.getByRole('button',{name:'确认彻底删除'}).click()
  await page.getByText('已彻底删除研读记录').waitFor()
  await page.reload()
  await page.getByRole('heading',{name:'研读历史'}).waitFor()
  assert.equal(await button.count(),0)
  for(const path of ['/api/runs/'+id,'/api/jobs/'+id,'/download/'+id+'/report.zip','/pdf/'+id+'/0']){
   assert.equal((await page.request.get(base+path)).status(),404,path)
  }
  const state=await (await page.request.get(base+'/api/catalog')).json()
  const retained=state.papers.find(p=>p.key===paper.key)
  assert(retained)
  assert.equal((await page.request.get(base+'/pdf/'+retained.run+'/'+retained.index)).status(),200)
  await page.getByRole('link',{name:'文献库',exact:true}).click()
  const row=page.locator('#collection .item').filter({has:page.locator('[data-key="'+paper.key+'"]')})
  await row.getByRole('link',{name:'一键精读'}).click()
  await page.getByRole('link',{name:'返回文献库'}).waitFor()
  await page.getByRole('link',{name:'PDF',exact:true}).waitFor()
  console.log('研读历史取消、确认、刷新、报告链接失效和文献保留检查通过')
 }finally{await browser.close()}
}
main().catch(error=>{console.error(error);process.exitCode=1})
