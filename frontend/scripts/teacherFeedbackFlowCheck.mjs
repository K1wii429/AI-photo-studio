import { chromium } from 'playwright';
import { join } from 'node:path';
import { tmpdir } from 'node:os';

const backend = 'http://127.0.0.1:8001';
const frontend = 'http://127.0.0.1:5174';
const browser = await chromium.launch({ channel:'chrome', headless:true });
try {
  const page = await browser.newPage({ viewport:{width:1440,height:900} });
  const username = 'qa_feedback_' + Date.now();
  const password = 'QaOnly_5483!';
  const registered = await page.request.post(backend + '/api/auth/register', { data:{username,password} });
  if (!registered.ok()) throw new Error('registration failed: ' + registered.status() + ' ' + await registered.text());
  const login = await page.request.post(backend + '/api/auth/login', { form:{username,password} });
  if (!login.ok()) throw new Error('login failed: ' + login.status());
  const token = (await login.json()).access_token;
  await page.addInitScript(value => localStorage.setItem('token', value), token);
  const fixture = join(process.cwd(), '..', 'backend', 'tests', 'fixtures', 'astronaut.jpg');

  await page.goto(frontend + '/tools', { waitUntil:'networkidle' });
  await page.getByRole('button', {name:/清透日常/}).click();
  if (await page.getByRole('slider', {name:'阴影'}).inputValue() !== '20') throw new Error('preset did not apply');
  await page.getByRole('slider', {name:'高光'}).fill('-20');
  await page.locator('input[type=file]').setInputFiles(fixture);
  await page.getByRole('checkbox', {name:/同意上传/}).check();
  await page.getByRole('button', {name:/开始人像精修/}).click();
  await page.waitForFunction(() => document.querySelector('img[alt="人像精修处理结果"]') || document.querySelector('.live-error'), null, {timeout:90000});
  if (!await page.getByAltText('人像精修处理结果').count()) throw new Error('beauty failed: ' + await page.locator('main').innerText());
  await page.screenshot({ path:join(tmpdir(), 'aiCamera-authenticated-tools.png'), fullPage:true });
  console.log('beauty: preset, controls, real output visible');

  await page.goto(frontend + '/id-photo', { waitUntil:'networkidle' });
  await page.getByRole('button', {name:/二寸/}).first().click();
  await page.getByRole('button', {name:/标准蓝/}).click();
  await page.locator('input[type=file]').setInputFiles(fixture);
  await page.getByRole('checkbox', {name:/同意上传/}).check();
  await page.screenshot({ path:join(tmpdir(), 'aiCamera-authenticated-id-photo.png'), fullPage:true });
  await page.getByRole('button', {name:/生成证件照/}).click();
  await page.waitForFunction(() => document.querySelector('.id-result-image img') || document.querySelector('.live-error'), null, { timeout:150000 });
  const result = await page.locator('.id-result-image img').count();
  console.log(result ? 'idphoto: real result visible' : 'idphoto: processing failed with explicit error');
  await page.screenshot({ path:join(tmpdir(), 'aiCamera-id-photo-result.png'), fullPage:true });
  if (!result) throw new Error('idphoto did not generate a result: ' + await page.locator('main').innerText());
  await page.getByRole('button', {name:/保存到我的作品/}).click();
  await page.getByRole('button', {name:/电子照/}).waitFor();
  for (const name of [/电子照/, /六寸排版/]) {
    const [download] = await Promise.all([
      page.waitForEvent('download', {timeout:30000}),
      page.getByRole('button', {name}).click(),
    ]);
    console.log('download:', download.suggestedFilename());
  }
} finally { await browser.close(); }
