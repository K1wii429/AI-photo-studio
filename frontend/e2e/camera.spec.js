import { test, expect } from '@playwright/test';

// Start the frontend first. API calls are intercepted: this suite never changes
// server data, contacts a model provider, or requests access to a real camera.
const baseURL = process.env.MEMBER1_BASE_URL || 'http://127.0.0.1:5173';
test.use({
  launchOptions: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE
    ? { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE }
    : {},
});

async function prepare(page) {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.addInitScript(() => {
    localStorage.setItem('token', 'synthetic-camera-test');
    const state = window.cameraAudit = {
      opens: 0, stops: 0, captures: 0, hold: false, pending: [],
    };
    const originalBlob = HTMLCanvasElement.prototype.toBlob;
    HTMLCanvasElement.prototype.toBlob = function (callback, type, quality) {
      if (quality === .95) state.captures++;
      return originalBlob.call(this, callback, type, quality);
    };
    function syntheticStream() {
      const canvas = document.createElement('canvas');
      canvas.width = 640; canvas.height = 480;
      const context = canvas.getContext('2d');
      let position = 0;
      const draw = () => {
        context.fillStyle = '#a4b5cc'; context.fillRect(0, 0, 640, 480);
        context.fillStyle = '#123'; context.fillRect(position++ % 600, 40, 30, 30);
      };
      draw();
      const timer = setInterval(draw, 33);
      const stream = canvas.captureStream(30);
      stream.getTracks().forEach(track => {
        const stop = track.stop.bind(track);
        track.stop = () => { state.stops++; clearInterval(timer); stop(); };
      });
      return stream;
    }
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', {
      value: async () => {
        state.opens++;
        if (state.hold) return new Promise(resolve => {
          state.pending.push(() => resolve(syntheticStream()));
        });
        return syntheticStream();
      },
    });
  });
  await page.route('**/api/**', async route => {
    const path = new URL(route.request().url()).pathname;
    const responses = {
      '/api/users/me': {
        id: 123, username: 'synthetic-camera-test', display_name: '相机回归测试',
        creation_preferences: { route: 'local', category: 'portrait', spec: 'portrait' },
      },
      '/api/tasks/routes': {
        default: 'local', routes: [{ value: 'cloud', mock: true }, { value: 'local', mock: true }],
      },
      '/api/templates': [],
      '/api/photos/guidance': {
        passed: true, face_count: 1, issues: [], faces: [], landmarks: [],
        metrics: { width: 640, height: 480 },
      },
    };
    if (!(path in responses)) {
      errors.push(`Unexpected API request: ${route.request().method()} ${path}`);
      await route.fulfill({ status: 500, contentType: 'application/json', body: '{"detail":"Unexpected test request"}' });
      return;
    }
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(responses[path]) });
  });
  await page.goto(baseURL + '/studio');
  await expect(page.getByRole('button', { name: '打开摄像头 / 重拍' })).toBeVisible();
  return errors;
}

async function openReadyCamera(page) {
  await page.getByRole('button', { name: '打开摄像头 / 重拍' }).click();
  await page.waitForFunction(() => document.querySelector('video')?.videoWidth > 0);
  await expect(page.getByRole('button', { name: '3 秒倒计时拍摄' })).toBeEnabled();
}

async function countdownToPreview(page) {
  await page.getByRole('button', { name: '3 秒倒计时拍摄' }).click();
  const counter = page.locator('.camera-countdown');
  await expect(counter).toHaveText('3');
  await expect(counter).toHaveText('2', { timeout: 1800 });
  await expect(counter).toHaveText('1', { timeout: 1800 });
  await expect(page.getByRole('button', { name: '确认使用照片' })).toBeVisible({ timeout: 1800 });
}

test('countdown, preview, retake and confirmation adopt only the confirmed file', async ({ page }) => {
  const errors = await prepare(page);
  await openReadyCamera(page);
  await countdownToPreview(page);
  await expect(page.locator('.selected-file')).toHaveCount(0);
  expect(await page.evaluate(() => ({ opens: cameraAudit.opens, stops: cameraAudit.stops, captures: cameraAudit.captures })))
    .toEqual({ opens: 1, stops: 1, captures: 1 });

  await page.getByRole('button', { name: '重新拍摄', exact: true }).click();
  await page.waitForFunction(() => document.querySelector('video')?.videoWidth > 0);
  await countdownToPreview(page);
  expect(await page.evaluate(() => ({ opens: cameraAudit.opens, stops: cameraAudit.stops, captures: cameraAudit.captures })))
    .toEqual({ opens: 2, stops: 2, captures: 2 });
  await page.getByRole('button', { name: '确认使用照片' }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(page.locator('.selected-file')).toHaveText('camera.jpg');
  await expect(page.getByAltText('当前处理照片预览')).toHaveAttribute('src', /^blob:/);
  expect(errors).toEqual([]);
});

test('closing while permission is pending stops a late stream and does not adopt a file', async ({ page }) => {
  const errors = await prepare(page);
  await page.evaluate(() => { cameraAudit.hold = true; });
  await page.getByRole('button', { name: '打开摄像头 / 重拍' }).click();
  await expect(page.getByText('正在打开摄像头，可随时关闭此窗口。')).toBeVisible();
  await page.getByRole('button', { name: '关闭对话框' }).click();
  await page.evaluate(() => { cameraAudit.pending.splice(0).forEach(resolve => resolve()); });
  await expect.poll(() => page.evaluate(() => cameraAudit.stops)).toBe(1);
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(page.locator('.selected-file')).toHaveCount(0);
  expect(await page.evaluate(() => cameraAudit.captures)).toBe(0);
  expect(errors).toEqual([]);
});

test('unmount during countdown stops the stream and cancels the pending capture', async ({ page }) => {
  const errors = await prepare(page);
  await openReadyCamera(page);
  await page.getByRole('button', { name: '3 秒倒计时拍摄' }).click();
  await expect(page.locator('.camera-countdown')).toHaveText('3');
  // Trigger the app router while the dialog is open to exercise component teardown.
  await page.getByRole('link', { name: '风格探索', exact: true }).evaluate(link => link.click());
  await expect(page).toHaveURL(baseURL + '/styles');
  await expect.poll(() => page.evaluate(() => cameraAudit.stops)).toBe(1);
  await page.waitForTimeout(3300);
  expect(await page.evaluate(() => cameraAudit.captures)).toBe(0);
  await expect(page.getByRole('dialog')).toHaveCount(0);
  expect(errors).toEqual([]);
});
