import { chromium } from 'playwright';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const fixture = readFileSync(resolve('../backend/tests/fixtures/astronaut.jpg')).toString('base64');
const browser = await chromium.launch({ channel:'chrome', headless:true });
const routes = [
  ['/studio', '上传照片预览'],
  ['/tools', '原始照片'],
  ['/id-photo', '证件照原始照片预览'],
];

try {
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.addInitScript(() => localStorage.setItem('token', 'clipboard-ui-test'));
  await page.route('**/api/users/me', route => route.fulfill({json:{id:1,username:'clipboard-ui-test',role:'user'}}));
  await page.route('**/api/tasks/routes', route => route.fulfill({json:{default:'local',routes:[{value:'local',mock:false},{value:'cloud',mock:true}]}}));

  async function paste(target) {
    return page.evaluate(({selector,base64}) => {
      const bytes = Uint8Array.from(atob(base64), char => char.charCodeAt(0));
      const transfer = new DataTransfer();
      transfer.items.add(new File([bytes], 'clipboard-photo.jpg', {type:'image/jpeg'}));
      const event = new ClipboardEvent('paste', {clipboardData:transfer,bubbles:true,cancelable:true});
      document.querySelector(selector).dispatchEvent(event);
      return event.defaultPrevented;
    }, {selector:target,base64:fixture});
  }

  for (const [route, alt] of routes) {
    await page.goto('http://127.0.0.1:5173' + route, {waitUntil:'networkidle'});
    await page.locator('.upload-zone').waitFor();
    if (!await paste('.upload-zone')) throw new Error(`${route}: image paste was not handled`);
    await page.getByAltText(alt).waitFor();
    console.log(`${route}: clipboard image preview visible`);
  }

  await page.goto('http://127.0.0.1:5173/studio', {waitUntil:'networkidle'});
  await page.locator('.upload-zone').waitFor();
  await paste('.upload-zone');
  const before = await page.getByAltText('上传照片预览').getAttribute('src');
  if (await paste('textarea')) throw new Error('paste inside description was hijacked');
  const after = await page.getByAltText('上传照片预览').getAttribute('src');
  if (before !== after) throw new Error('paste inside description replaced the photo');
  if (errors.length) throw new Error(errors.join('\n'));
  console.log('text input: image paste did not replace the selected photo');
} finally {
  await browser.close();
}
