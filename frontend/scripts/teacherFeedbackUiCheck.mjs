import { chromium } from 'playwright';
import { join } from 'node:path';
import { tmpdir } from 'node:os';

const browser = await chromium.launch({ channel:'chrome', headless:true });
const failures = [];
try {
  for (const [label, width, height] of [['desktop', 1440, 900], ['tablet', 900, 900], ['mobile', 390, 844]]) {
    const page = await browser.newPage({ viewport:{width,height}, deviceScaleFactor:1 });
    page.on('pageerror', error => failures.push(`${label}: ${error.message}`));
    for (const [route, heading] of [['/id-photo', '一张得体的证件照'], ['/tools', '精修，让真实更出彩']]) {
      await page.goto('http://127.0.0.1:5173' + route, { waitUntil:'networkidle' });
      await page.getByRole('heading', {name:new RegExp(heading)}).waitFor();
      const geometry = await page.evaluate(() => ({ viewport:innerWidth, document:document.documentElement.scrollWidth }));
      if (geometry.document > geometry.viewport + 1) failures.push(`${label} ${route}: horizontal overflow ${geometry.document}px`);
      await page.screenshot({ path:join(tmpdir(), `aiCamera-${label}-${route.slice(1)}.png`), fullPage:true });
      console.log(`${label} ${route}: heading visible; page width ${geometry.document}/${geometry.viewport}`);
    }
    await page.close();
  }
} finally { await browser.close(); }
if (failures.length) { console.error(failures.join('\n')); process.exitCode = 1; }
