const {chromium}=require('playwright')
const assert=require('node:assert/strict')
async function main(){
 const browser=await chromium.launch({channel:'chrome',headless:true})
 try{
  const page=await browser.newPage()
  page.setDefaultTimeout(90000)
  const base='http://127.0.0.1:18767'
  const report=await (await page.request.get(base+'/api/runs/agents')).json()
  const index=report.papers.findIndex(p=>p.arxiv==='2210.03629')
  assert(index>=0)
  const settings=await page.request.post(base+'/api/settings',{data:{
   action:'vision-save',name:'vision-fixture',base:'https://example.org/v1',key:'demo-test-not-a-key'
  }})
  assert.equal(settings.status(),200)
  await page.goto(base+'/#run/agents/paper/'+index)
  await page.getByRole('button',{name:'查看图表原文'}).click()
  await page.getByRole('button',{name:'实验表格',exact:true}).click()
  const card=page.locator('.visual-card').filter({hasText:'Table 1: PaLM-540B prompting results'})
  await card.waitFor()
  await card.getByRole('cell',{name:'ReAct',exact:true}).waitFor()
  await card.getByRole('cell',{name:'27.4',exact:true}).waitFor()
  await card.getByText('查看 PDF 原图').click()
  await card.locator('img').waitFor({state:'visible'})
  await page.waitForFunction(()=>Array.from(document.querySelectorAll('.visual-card img')).some(i=>i.naturalWidth>0))
  await card.getByRole('button',{name:'视觉模型解读'}).click()
  await page.getByRole('button',{name:'取消',exact:true}).click()
  await card.getByRole('button',{name:'视觉模型解读'}).click()
  await page.getByRole('button',{name:'发送并解读'}).click()
  await page.getByText('图表的测试视觉解读').waitFor()
  console.log('结构化表格、原图区域、视觉模型确认与解读检查通过')
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
