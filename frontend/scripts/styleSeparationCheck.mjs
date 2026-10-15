import { chromium } from 'playwright';

const browser = await chromium.launch({ channel: 'chrome', headless: true });
try {
  for (const width of [1440, 390]) {
    const page = await browser.newPage({ viewport: { width, height: 900 } });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto('http://127.0.0.1:5173/styles', { waitUntil: 'networkidle' });
    await page.locator('.user-gallery .user-photo').first().waitFor();
    const categories = await page.locator('.toolbar .segmented button').allTextContents();
    if (categories.includes('证件照') || await page.locator('.user-gallery .user-image-tag').filter({ hasText: '证件照' }).count()) throw new Error(`证件照混入风格图库 (${width}px)`);
    if (await page.locator('.user-gallery .user-photo').filter({ hasText: '简洁头像 · 清透蓝底' }).count()) throw new Error('证件照外观的旧头像素材仍在图库');
    if (!await page.getByRole('link', { name: '制作证件照' }).count()) throw new Error('缺少独立证件照入口');
    await page.goto('http://127.0.0.1:5173/studio', { waitUntil: 'networkidle' });
    if (await page.locator('.configuration .segmented button').filter({ hasText: '证件照' }).count()) throw new Error(`证件照混入工作台 (${width}px)`);
    if (await page.locator('.template-options .template-option').filter({ hasText: '证件照' }).count()) throw new Error(`证件照模板混入工作台 (${width}px)`);
    await page.goto('http://127.0.0.1:5173/studio?category=idphoto', { waitUntil: 'networkidle' });
    if (!page.url().endsWith('/id-photo')) throw new Error('旧证件照链接未转到专用页面');
    const templates = await (await page.request.get('http://127.0.0.1:5173/api/templates')).json();
    const oldIdPhoto = templates.find(item => item.category === 'idphoto');
    if (oldIdPhoto) {
      await page.goto(`http://127.0.0.1:5173/studio?template=${oldIdPhoto.id}`, { waitUntil: 'networkidle' });
      if (!page.url().endsWith('/id-photo')) throw new Error('旧证件照模板链接未转到专用页面');
    }
    await page.goto('http://127.0.0.1:5173/', { waitUntil: 'networkidle' });
    if (!await page.locator('.hero-copy a[href="/id-photo"]').count()) throw new Error('首页缺少独立证件照入口');
    const avatar = page.locator('.reference-style-grid .style-avatar img');
    if (!await avatar.evaluate(image => image.complete && image.naturalWidth > 0)) throw new Error('首页头像素材未加载');
    if (errors.length) throw new Error(errors.join('\n'));
    console.log(`${width}px: 分类、独立入口、旧链接与头像素材正常`);
    await page.close();
  }
} finally {
  await browser.close();
}
