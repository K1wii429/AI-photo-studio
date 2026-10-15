// Browser plugin not available; validate the actual Vue app with local Playwright.
import { chromium } from 'playwright';
import { mkdir, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const base = 'http://127.0.0.1:5173';
const output = fileURLToPath(new URL('../../docs/verification/studentC/catalog-20261015/', import.meta.url));
await mkdir(output, {recursive:true});
const report = {browser:'Chrome / Playwright', browserPlugin:'not available', base, checks:[], errors:[]};
const browser = await chromium.launch({channel:'chrome', headless:true});
try {
 const api = await browser.newContext();
 const response = await api.request.get(base + '/api/templates');
 assert.equal(response.status(), 200);
 const templates = await response.json();
 const counts = Object.fromEntries(['idphoto','professional','portrait','avatar','graduation','children'].map(category => [category,templates.filter(t => t.category === category).length]));
 assert.equal(templates.length,30);
 assert.ok(Object.values(counts).every(count => count === 5));
 assert.equal(new Set(templates.map(t => t.image_path)).size,30);
 for (const template of templates) {
  const image = await api.request.get(base + template.image_path);
  assert.equal(image.status(),200,template.image_path);
  assert.match(image.headers()['content-type'],/^image\//);
 }
 report.counts = counts;
 report.checks.push('30 public references returned, with unique paths and valid image responses');
 await api.close();
 for (const [label,width,height] of [['desktop',1440,1000],['tablet',943,900],['mobile',390,844]]) {
  const page = await browser.newPage({viewport:{width,height},deviceScaleFactor:1});
  page.on('pageerror',error => report.errors.push(`${label}: ${error.message}`));
  page.on('console',message => {if(message.type()==='error')report.errors.push(`${label}: ${message.text()}`);});
  page.on('response',response => {
   if(response.status()>=400 && /\/(images|files\/templates)\//.test(response.url()))report.errors.push(`${label}: missing asset ${response.status()} ${response.url()}`);
  });
  await page.goto(base+'/',{waitUntil:'networkidle'});
  await page.locator('h1').first().waitFor();
  await page.locator('img').evaluateAll(async images => {
   await Promise.all(images.map(image => {image.loading='eager';return image.decode();}));
  });
  report.checks.push(`${label}: homepage loads with all image resources after unused-copy cleanup`);
  await page.goto(base + '/styles',{waitUntil:'networkidle'});
  assert.ok(await page.title());
  await page.getByRole('heading',{name:'找到你的另一面。',exact:true}).waitFor();
  assert.equal(await page.locator('vite-error-overlay').count(),0);
  for (const category of ['证件照','职业照','艺术写真','头像','毕业纪念','儿童照']) {
   await page.getByRole('button',{name:category,exact:true}).click();
   assert.equal(await page.locator('.style-gallery article').count(),5,`${label}: ${category}`);
   await page.locator('.style-gallery img').evaluateAll(async images => {
    await Promise.all(images.map(image => {image.loading='eager';return image.decode();}));
   });
   const geometry = await page.evaluate(() => ({width:innerWidth,document:document.documentElement.scrollWidth,
    cards:[...document.querySelectorAll('.style-gallery article')].map(card => {
     const image=card.querySelector('.user-image').getBoundingClientRect();
     const footer=card.querySelector('.user-card-bottom').getBoundingClientRect();
     return {top:image.top,width:image.width,height:image.height,gap:footer.top-image.bottom};
    })}));
   assert.ok(geometry.document<=geometry.width+1,`${label}: ${category} horizontal overflow`);
   assert.ok(geometry.cards.every(card => Math.abs(card.gap)<2),`${label}: ${category} blank area after image`);
   for(const card of geometry.cards) {
    assert.ok(Math.abs(card.width/card.height-0.75)<0.01,`${label}: ${category} portrait ratio`);
    const sameRow=geometry.cards.filter(other => Math.abs(other.top-card.top)<2);
    assert.ok(sameRow.every(other => Math.abs(other.height-card.height)<2),`${label}: ${category} uneven row`);
   }
   if(category==='儿童照'||(category==='证件照'&&label==='desktop')) {
    await page.screenshot({path:output+`styles-${category==='儿童照'?'children':'idphoto'}-${label}.png`,fullPage:true});
   }
  }
  // Gallery -> ID workflow, with a matching outfit selection and all five references.
  await page.getByRole('button',{name:'证件照',exact:true}).click();
  const suit=page.locator('.style-gallery article').filter({has:page.getByRole('heading',{name:'白底深色正装 · 男士证件照',exact:true})});
  await suit.getByRole('button',{name:'制作证件照 ↗',exact:true}).click();
  await page.waitForURL(/\/id-photo\?reference=/);
  await page.locator('.id-reference-grid button').first().waitFor();
  assert.equal(await page.locator('.id-reference-grid button').count(),5);
  assert.equal(await page.locator('.id-outfit-grid button.active').innerText().then(t=>t.includes('深色正装')),true);
  assert.equal(await page.locator('.id-reference-grid button.active').count(),1);
  assert.ok(await page.locator('.id-outfit-visual>img').evaluateAll(images => images.every(image => getComputedStyle(image).objectFit==='contain')),'outfit references should show the entire garment');
  if(label==='desktop')await page.screenshot({path:output+'idphoto-reference-desktop.png',fullPage:true});
  // Gallery -> child category in real studio, with guardian confirmation control.
  await page.goto(base+'/styles',{waitUntil:'networkidle'});
  await page.getByRole('button',{name:'儿童照',exact:true}).click();
  await page.locator('.style-gallery article').first().getByRole('button',{name:'使用风格 ↗',exact:true}).click();
  await page.waitForURL(/\/studio\?template=/);
  await page.getByText('我是照片中儿童的监护人，或已获得其监护人授权。',{exact:true}).waitFor();
  assert.equal(await page.locator('.template-options .template-option').count(),5);
  assert.equal(await page.locator('.segmented button.active').innerText(),'儿童照');
  const studioWidth=await page.evaluate(()=>({viewport:innerWidth,document:document.documentElement.scrollWidth}));
  assert.ok(studioWidth.document<=studioWidth.viewport+1,`${label}: studio horizontal overflow`);
  if(label==='mobile')await page.screenshot({path:output+'studio-children-mobile.png',fullPage:true});
  report.checks.push(`${label} ${width}x${height}: six filters, five photos each, decoded images, consistent rows, no overflow, ID and children destinations`);
  await page.close();
 }
 assert.deepEqual(report.errors,[]);
 report.passed=true;
} catch(error) {
 report.passed=false;
 report.failure=String(error.stack||error);
 throw error;
} finally {
 await browser.close();
 await writeFile(output+'report.json',JSON.stringify(report,null,2)+'\n');
 console.log(JSON.stringify(report,null,2));
}
