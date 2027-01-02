import fs from 'node:fs';
import path from 'node:path';
import { expect, test, type Page } from '@playwright/test';
import { attachErrorCollector, buildHomeStatusFixtures } from './fixtures';

const SCREENSHOT_DIR = process.env.F4_SCREENSHOT_DIR || '';
const CAPTURE_WIDTHS = [360, 390, 1440] as const;
const ALL_PRD_WIDTHS = [360, 390, 768, 1024, 1440] as const;

async function assertNoHorizontalOverflow(page: Page, label: string, width: number) {
  const metrics = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  expect(
    metrics.scrollWidth,
    `Horizontal overflow on ${label} at ${width}px: scrollWidth=${metrics.scrollWidth} > clientWidth=${metrics.clientWidth}`,
  ).toBeLessThanOrEqual(metrics.clientWidth + 1);
}

async function maybeCapture(page: Page, name: string, width: number) {
  if (!SCREENSHOT_DIR) {
    return;
  }
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
  await page.screenshot({
    path: path.join(SCREENSHOT_DIR, `${name}_${width}.png`),
    fullPage: true,
  });
}

async function waitForMapImageLoaded(page: Page) {
  await expect(page.locator('.leaflet-image-layer')).toBeVisible();
  await expect
    .poll(async () =>
      page
        .locator('.leaflet-image-layer')
        .first()
        .evaluate((el) => (el as HTMLImageElement).naturalWidth),
    )
    .toBeGreaterThan(0);
}

test.describe('F4.3 Responsive Verification (360/390/768/1024/1440 px), Screenshots, & River Corridor Alignment', () => {
  test('verifies zero horizontal overflow at all 5 PRD widths and captures 360/390/1440 px screenshots for all live screens', async ({
    page,
  }) => {
    const errors = attachErrorCollector(page);

    const liveScreens: Array<{
      slug: string;
      url: string;
      waitReady: (p: Page) => Promise<void>;
    }> = [
      {
        slug: 'home_live_stale',
        url: '/',
        waitReady: async (p) => {
          await expect(p.getByRole('heading', { level: 1, name: 'لا توجد صورة حديثة' })).toBeVisible();
          await waitForMapImageLoaded(p);
        },
      },
      {
        slug: 'evidence_live_latest',
        url: '/evidence',
        waitReady: async (p) => {
          await expect(p.getByRole('heading', { level: 1, name: 'الأدلة' })).toBeVisible();
          await expect(p.getByRole('heading', { level: 2, name: 'أمطار حمرين' })).toBeVisible();
          await waitForMapImageLoaded(p);
        },
      },
      {
        slug: 'evidence_apr05_valid',
        url: '/evidence/S2C_38SMB_20260405_0_L2A',
        waitReady: async (p) => {
          await expect(p.getByText('S2C_38SMB_20260405_0_L2A').first()).toBeVisible();
          await waitForMapImageLoaded(p);
        },
      },
      {
        slug: 'evidence_apr12_rejected',
        url: '/evidence/S2C_38SMB_20260412_0_L2A',
        waitReady: async (p) => {
          await expect(p.getByText('SKIP_CLOUD_SCL').first()).toBeVisible();
          await waitForMapImageLoaded(p);
        },
      },
      {
        slug: 'replay_apr05_active',
        url: '/replay',
        waitReady: async (p) => {
          await expect(p.getByRole('heading', { level: 2, name: /2026-04-01/ })).toBeVisible();
          await p.getByRole('button', { name: /2026-04-05/ }).click();
          await expect(p.getByRole('heading', { level: 2, name: /2026-04-05/ })).toBeVisible();
          await p.getByRole('button', { name: 'معاينة الصورة الفضائية المعتمدة لهذا اليوم' }).click();
          await waitForMapImageLoaded(p);
        },
      },
      {
        slug: 'replay_apr12_rejected',
        url: '/replay',
        waitReady: async (p) => {
          await expect(p.getByRole('heading', { level: 2, name: /2026-04-01/ })).toBeVisible();
          await p.getByRole('button', { name: /2026-04-12/ }).click();
          await expect(p.getByText('SKIP_CLOUD_SCL')).toBeVisible();
        },
      },
      {
        slug: 'eta_live',
        url: '/eta',
        waitReady: async (p) => {
          await expect(p.getByRole('heading', { level: 1, name: 'زمن الوصول' })).toBeVisible();
          await expect(p.getByRole('rowheader', { name: 'الصويرة' })).toBeVisible();
        },
      },
      {
        slug: 'about_live',
        url: '/about',
        waitReady: async (p) => {
          await expect(p.getByRole('heading', { level: 1, name: 'عن المشروع' })).toBeVisible();
          await expect(p.getByRole('heading', { level: 2, name: 'كيف يعمل المرصد' })).toBeVisible();
        },
      },
      {
        slug: 'not_found_404',
        url: '/does-not-exist',
        waitReady: async (p) => {
          await expect(p.getByRole('heading', { level: 1, name: 'الصفحة غير موجودة' })).toBeVisible();
        },
      },
    ];

    for (const screen of liveScreens) {
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.goto(screen.url);
      await screen.waitReady(page);

      for (const width of ALL_PRD_WIDTHS) {
        await page.setViewportSize({ width, height: width >= 1024 ? 900 : 844 });
        // Give Leaflet ResizeObserver one paint cycle
        await page.waitForTimeout(80);
        await assertNoHorizontalOverflow(page, screen.slug, width);
        if ((CAPTURE_WIDTHS as readonly number[]).includes(width)) {
          await maybeCapture(page, screen.slug, width);
        }
      }
    }

    errors.assertClean();
  });

  test('verifies zero horizontal overflow and captures 360/390/1440 px screenshots for simulated Home states (TEST DATA)', async ({
    page,
  }) => {
    const errors = attachErrorCollector(page, { ignoreHttpErrorLogs: true });
    const fixtures = buildHomeStatusFixtures();

    const simulatedStates = [
      { slug: 'home_check_now_active_test', payload: fixtures.checkNowActive, heading: 'فحص ميداني فوري', level: 1 as const },
      { slug: 'home_watch_test', payload: fixtures.watch, heading: 'حالة ترقّب', level: 1 as const },
      { slug: 'home_normal_test', payload: fixtures.normal, heading: 'وضع اعتيادي', level: 1 as const },
      { slug: 'home_watch_stale_test', payload: fixtures.watchWithOldImage, heading: 'حالة ترقّب', level: 1 as const },
    ];

    for (const state of simulatedStates) {
      await page.route('**/api/v1/status', (route) => route.fulfill({ json: state.payload }));
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.goto('/');
      await expect(page.getByRole('heading', { level: state.level, name: state.heading })).toBeVisible();
      await waitForMapImageLoaded(page);

      for (const width of CAPTURE_WIDTHS) {
        await page.setViewportSize({ width, height: width >= 1024 ? 900 : 844 });
        await page.waitForTimeout(80);
        await assertNoHorizontalOverflow(page, state.slug, width);
        await maybeCapture(page, state.slug, width);
      }
      await page.unroute('**/api/v1/status');
    }

    // Home API 503 error state (TEST DATA)
    await page.route('**/api/v1/status', (route) =>
      route.fulfill({
        status: 503,
        json: {
          error_code: 'SERVICE_UNAVAILABLE',
          detail: 'Simulated outage',
          message_ar: 'تعذّر الاتصال بخادم مرصد بقعة دجلة حالياً.',
        },
      }),
    );
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/');
    await expect(page.getByRole('heading', { level: 2, name: 'تعذّر تحميل حالة النهر' })).toBeVisible();
    for (const width of CAPTURE_WIDTHS) {
      await page.setViewportSize({ width, height: width >= 1024 ? 900 : 844 });
      await page.waitForTimeout(80);
      await assertNoHorizontalOverflow(page, 'home_api_error_test', width);
      await maybeCapture(page, 'home_api_error_test', width);
    }
    await page.unroute('**/api/v1/status');

    // Mobile expanded navigation menu at 360px & 390px
    await page.goto('/');
    await expect(page.getByRole('heading', { level: 1, name: 'لا توجد صورة حديثة' })).toBeVisible();
    for (const width of [360, 390] as const) {
      await page.setViewportSize({ width, height: 844 });
      await page.getByRole('button', { name: 'فتح القائمة' }).click();
      await expect(page.getByRole('button', { name: 'إغلاق القائمة' })).toBeVisible();
      await assertNoHorizontalOverflow(page, 'mobile_menu_open', width);
      await maybeCapture(page, 'mobile_menu_open', width);
      await page.getByRole('button', { name: 'إغلاق القائمة' }).click();
    }

    errors.assertClean();
  });

  test('verifies river corridor polygons sit inside real preview image bounds and captures ON/OFF alignment pairs', async ({
    page,
  }) => {
    const errors = attachErrorCollector(page);
    await page.setViewportSize({ width: 1440, height: 900 });

    const alignmentScenes = [
      { id: 'S2A_38SMB_20261223_1_L2A', slug: 'corridor_align_20261223' },
      { id: 'S2C_38SMB_20260405_0_L2A', slug: 'corridor_align_20260405' },
      { id: 'S2A_38SMB_20260414_0_L2A', slug: 'corridor_align_20260414' },
      { id: 'S2C_38SMB_20260422_0_L2A', slug: 'corridor_align_20260422' },
    ];

    for (const scene of alignmentScenes) {
      await page.goto(`/evidence/${scene.id}`);
      await expect(page.getByText(scene.id).first()).toBeVisible();
      await waitForMapImageLoaded(page);

      const mapBox = page.getByRole('application').first();
      await expect(mapBox).toBeVisible();

      // Verify SVG corridor polygons exist and lie strictly inside the rendered 10 m satellite image box
      const geometryCheck = await page.evaluate(() => {
        const img = document.querySelector('.leaflet-image-layer') as HTMLElement | null;
        const paths = Array.from(document.querySelectorAll('.leaflet-overlay-pane svg path'));
        if (!img || paths.length < 2) {
          return { ok: false, pathCount: paths.length, reason: 'Missing image or corridor paths' };
        }
        const imgRect = img.getBoundingClientRect();
        const pathRects = paths.map((p) => p.getBoundingClientRect());
        const allInside = pathRects.every(
          (r) =>
            r.width > 5 &&
            r.height > 5 &&
            // Allow 4px tolerance for SVG stroke-width (2.5px) + subpixel rounding in Firefox/Chromium
            r.left >= imgRect.left - 4 &&
            r.right <= imgRect.right + 4 &&
            r.top >= imgRect.top - 4 &&
            r.bottom <= imgRect.bottom + 4,
        );
        return {
          ok: allInside,
          pathCount: paths.length,
          imgRect: {
            width: Math.round(imgRect.width),
            height: Math.round(imgRect.height),
          },
          pathRects: pathRects.map((r) => ({
            relLeftPct: Number((((r.left - imgRect.left) / imgRect.width) * 100).toFixed(1)),
            relTopPct: Number((((r.top - imgRect.top) / imgRect.height) * 100).toFixed(1)),
            relWidthPct: Number(((r.width / imgRect.width) * 100).toFixed(1)),
            relHeightPct: Number(((r.height / imgRect.height) * 100).toFixed(1)),
          })),
        };
      });

      expect(geometryCheck.ok, `Corridor alignment geometry check failed on ${scene.id}: ${JSON.stringify(geometryCheck)}`).toBe(true);
      // /api/v1/geometry/river contains 3 features: upstream corridor, downstream corridor, and confluence point
      expect(geometryCheck.pathCount).toBe(3);

      if (SCREENSHOT_DIR) {
        fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
        await mapBox.screenshot({
          path: path.join(SCREENSHOT_DIR, `${scene.slug}_on.png`),
        });
        const corridorToggle = page.getByRole('button', { name: 'إظهار أو إخفاء ممر النهر المرجعي' });
        await corridorToggle.click();
        await expect(corridorToggle).toHaveAttribute('aria-pressed', 'false');
        await page.waitForTimeout(80);
        await mapBox.screenshot({
          path: path.join(SCREENSHOT_DIR, `${scene.slug}_off.png`),
        });
      }
    }

    errors.assertClean();
  });
});
