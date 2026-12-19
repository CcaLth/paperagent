const {chromium}=require('playwright')
const assert=require('node:assert/strict')

async function main(){
 const browser=await chromium.launch({channel:'chrome',headless:true})
 try{
  const page=await browser.newPage()
  const base='http://127.0.0.1:18767'
  const catalog=await (await page.request.get(base+'/api/catalog')).json()
  // Use the original fixture's cached PDF. Later tests may add reports for
  // the same paper with a different run identifier.
  const guide=await (await page.request.get(base+'/api/runs/rag')).json()
  const [fixture]=guide.papers
  const paper=catalog.papers.find(p=>p.key===fixture.key)
  assert(paper)
  const pdf=base+'/pdf/rag/0'
  assert.equal((await page.request.get(pdf)).status(),200)
  await page.goto(base+'/#library')
  await page.locator('[data-key="'+paper.key+'"]').check()
  await page.getByRole('button',{name:'删除所选'}).click()
  await page.getByRole('button',{name:'移入回收站'}).click()
  await page.getByRole('button',{name:'回收站（1）'}).click()
  await page.locator('[data-act=library-purge]').click()
  await page.getByRole('button',{name:'返回回收站'}).click()
  await page.locator('[data-act=library-purge]').click()
  assert.equal((await page.request.get(pdf)).status(),200)
  await page.getByRole('button',{name:'确认彻底删除'}).click()
  await page.getByText('回收站为空').waitFor()
  await page.reload()
  await page.locator('#collection .item').first().waitFor()
  assert.equal(await page.locator('[data-key="'+paper.key+'"]').count(),0)
  assert.equal((await page.request.get(pdf)).status(),404)
  const report=await (await page.request.get(base+'/api/runs/rag')).json()
  assert.equal(report.papers[0].purged,true)
  assert.equal(report.papers[0].local,undefined)
  console.log('永久删除确认、取消、刷新后状态和 PDF 访问检查通过')
 }finally{await browser.close()}
}
main().catch(error=>{console.error(error);process.exitCode=1})
