# Synthetic camera regression

Start the frontend, then run from `frontend`:

```sh
npx playwright install chromium
MEMBER1_BASE_URL=http://127.0.0.1:5173 npx playwright test e2e/camera.spec.js --workers=1 --output=../output/playwright/camera
```

`PLAYWRIGHT_CHROMIUM_EXECUTABLE` optionally points to an existing compatible Chromium executable. `MEMBER1_BASE_URL` defaults to `http://127.0.0.1:5173`.

The suite intercepts every `/api/` request and uses a generated canvas stream. It does not open an OS camera, access actual account data, or submit photos to a server. It checks the 3 → 2 → 1 countdown, preview before confirmation, retake, confirmed file adoption, a permission response arriving after close, and teardown during countdown. Unexpected API requests and browser script errors fail the tests.

Verified on 2026-10-15 with the isolated frontend at port 5182 and cached Chromium 143: **3 tests passed**. This covers browser interaction and resource cleanup; real camera hardware and face quality detection are separate checks.
