import { test, expect } from '@playwright/test'

const base = process.env.MEMBER1_BASE_URL || 'http://127.0.0.1:5173'
test.use({
  launchOptions: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE
    ? { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE } : {}
})

test.beforeEach(async ({page}) => {
  await page.route('**/api/**', async route => {
    const path = new URL(route.request().url()).pathname
    if (path === '/api/templates') return route.fulfill({json:[]})
    throw new Error('Unexpected API call to ' + path)
  })
})

test('selecting a slide pauses, keyboard moves focus and the prompt reaches the studio', async ({page}) => {
  await page.goto(base+'/')
  await page.getByRole('button',{name:'切换样片：黑金肖像'}).focus()
  await page.keyboard.press('ArrowLeft')
  const target = page.getByRole('button',{name:'切换样片：毕业季'})
  await expect(target).toBeFocused()
  await expect(target).toHaveAttribute('aria-pressed','true')
  await expect(page.getByLabel('播放轮播')).toBeVisible()
  await page.getByRole('link',{name:'开始创作'}).click()
  await expect(page.getByLabel('风格描述')).toHaveValue(/学士服/)
  await expect(page.getByRole('button',{name:'毕业纪念'})).toHaveAttribute('aria-pressed','true')
  await page.getByRole('button',{name:'自然写真'}).click()
  await page.getByRole('button',{name:'晴日漫步'}).click()
  await page.getByLabel('风格描述').fill('不应写入浏览器地址')
  const login = page.getByRole('link',{name:'登录',exact:true})
  await expect(login).toHaveAttribute('href',/garden/)
  await expect(login).toHaveAttribute('href',await page.locator('.sign-in a').getAttribute('href'))
  await login.click()
  await expect(page.getByRole('heading',{name:'欢迎回来'})).toBeVisible()
  expect(decodeURIComponent(page.url())).not.toContain('不应写入')
})

test('lighting direction, temperature, strength and comparison work without a model call', async ({page}) => {
  await page.goto(base+'/')
  const lamp = page.getByRole('button',{name:/移动光源/})
  await lamp.scrollIntoViewIfNeeded()
  const area = await page.locator('.test-print').boundingBox()
  await lamp.hover()
  await page.mouse.down()
  await page.mouse.move(area.x + area.width*.8,area.y + area.height*.78,{steps:7})
  await page.mouse.up()
  await page.getByRole('button',{name:'月蓝'}).click()
  const power = page.getByRole('slider',{name:/补光强度/})
  await power.press('End')
  await page.getByRole('button',{name:'前后对比'}).click()
  const split = page.getByRole('slider',{name:'样片前后对比分界'})
  await split.press('ArrowRight')
  await expect(split).toHaveValue('43')
  await page.getByRole('link',{name:'用这束光创作'}).click()
  await expect(page.getByLabel('风格描述')).toHaveValue(/右下方.*明亮.*月蓝/)
  await page.getByRole('button',{name:'证件照',exact:true}).click()
  await expect(page.getByLabel('风格描述')).toHaveCount(0)
  await expect(page.getByRole('combobox',{name:'处理引擎'})).toBeDisabled()
})

test('pair across filters, close with Escape, use a real template instead of a preset',async({page})=>{
  await page.route('**/api/templates',route=>route.fulfill({json:[
    {id:95,category:'professional',image_path:'/images/business.webp',name:'城市职场'}
  ]}))
  await page.goto(base+'/styles')
  await page.getByRole('button',{name:'对比蓝调时刻'}).click()
  await page.getByRole('searchbox').fill('城市职场')
  const second=page.getByRole('button',{name:'对比城市职场'})
  await second.click()
  await expect(page.getByRole('dialog').getByRole('link')).toHaveCount(2)
  await page.keyboard.press('Escape')
  await expect(second).toBeFocused()
  await second.click()
  await page.getByRole('dialog').getByRole('link').last().click()
  await expect(page.getByRole('button',{name:'选择模板 城市职场'})).toHaveAttribute('aria-pressed','true')
  await page.getByRole('button',{name:'黑金肖像'}).click()
  await expect(page.getByRole('button',{name:'选择模板 城市职场'})).toHaveAttribute('aria-pressed','false')
  await expect(page.getByLabel('风格描述')).toHaveValue(/西装/)
})

test('narrow and landscape navigation stays reachable with reduced motion',async({page})=>{
  await page.emulateMedia({reducedMotion:'reduce'})
  await page.setViewportSize({width:320,height:640})
  await page.goto(base+'/')
  await expect(page.getByLabel('播放轮播')).toBeInViewport({ratio:1})
  await page.setViewportSize({width:768,height:390})
  const trigger = page.getByLabel('展开导航')
  await trigger.click()
  await expect(page.locator('#compact-nav').getByText('帮助与隐私')).toBeInViewport({ratio:1})
  await page.keyboard.press('Escape')
  await expect(trigger).toBeFocused()
  for(const path of ['/','/studio','/styles','/login','/works','/help','/orders','/tools','/tasks']){
    await page.setViewportSize({width:320,height:640})
    await page.goto(base+path)
    await expect(page.locator('main')).toBeVisible()
    await expect(page.locator('vite-error-overlay')).toHaveCount(0)
    expect(await page.evaluate(()=>document.documentElement.scrollWidth),path).toBeLessThanOrEqual(320)
  }
})

test('Qwen sample compares local images and transfers only a preset to login', async ({page}) => {
  await page.setViewportSize({width:390,height:844})
  await page.goto(base+'/studio?category=portrait&example=qwen')
  const dialog=page.getByRole('dialog',{name:'从影棚到海边'})
  await expect(dialog).toBeVisible()
  const range=dialog.getByRole('slider')
  await range.press('ArrowRight')
  await expect(range).toHaveValue('51')
  await expect.poll(()=>dialog.locator('img').evaluateAll(images=>images.filter(image=>image.naturalWidth).length)).toBe(2)
  await dialog.getByRole('button',{name:'用同款描述'}).click()
  await expect(dialog).toHaveCount(0)
  await expect(page.getByLabel('风格描述')).toBeFocused()
  await expect(page.getByLabel('风格描述')).toHaveValue(/深藏青色高领/)
  await expect(page.locator('.sign-in a')).toHaveAttribute('href',/coast/)
  await page.getByRole('button',{name:'千问样片对比'}).click()
  await page.keyboard.press('Escape')
  await expect(dialog).toHaveCount(0)
})

test('a live TokenDance route names the service, model and number of photos before consent', async ({page}) => {
  await page.addInitScript(()=>localStorage.setItem('token','synthetic-qwen-test'))
  await page.route('**/api/users/me',route=>route.fulfill({json:{
    id:8,username:'synthetic-qwen',creation_preferences:{route:'cloud'}
  }}))
  await page.route('**/api/tasks/routes',route=>route.fulfill({json:{
    default:'cloud',routes:[
      {value:'cloud',provider:'tokendance',model:'qwen-image-2.1-pro',mock:false},
      {value:'local',mock:true}
    ]
  }}))
  await page.goto(base+'/studio')
  const notice=page.locator('#cloud-notice')
  await expect(notice).toContainText('qwen-image-2.1-pro')
  await expect(notice).toContainText('TokenDance')
  await page.getByRole('combobox',{name:'方案数量'}).selectOption('3')
  await expect(notice).toContainText('3 张')
  await expect(page.getByRole('button',{name:'生成我的照片'})).toBeDisabled()
  await page.getByRole('combobox',{name:'处理引擎'}).selectOption('local')
  await expect(notice).toHaveCount(0)
  await page.getByRole('button',{name:'证件照',exact:true}).click()
  await expect(page.getByRole('button',{name:'千问样片对比'})).toHaveCount(0)
})
