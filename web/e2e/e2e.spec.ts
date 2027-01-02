import { expect, test, type Page } from '@playwright/test';
import { buildHomeStatusFixtures, buildReplayStaleAndMissingFixture } from './fixtures';

/**
 * Tracks browser console errors and uncaught page errors during a test.
 * Pass `ignoreHttpErrorLogs: true` ONLY in tests that intentionally inject HTTP 503/404 network failures.
 */
function attachErrorCollector(page: Page, options: { ignoreHttpErrorLogs?: boolean } = {}) {
  const consoleErrors: string[] = [];
  const pageErrors: string[] = [];

  page.on('console', (msg) => {
    if (msg.type() !== 'error') {
      return;
    }
    const text = msg.text();
    if (
      options.ignoreHttpErrorLogs &&
      (text.includes('Failed to load resource') ||
        text.includes('status of 503') ||
        text.includes('status of 404') ||
        text.includes('net::ERR_FAILED'))
    ) {
      return;
    }
    consoleErrors.push(text);
  });

  page.on('pageerror', (err) => {
    pageErrors.push(err.message);
  });

  return {
    assertClean() {
      expect(consoleErrors, `Unexpected console errors: ${consoleErrors.join('; ')}`).toEqual([]);
      expect(pageErrors, `Unexpected page errors: ${pageErrors.join('; ')}`).toEqual([]);
    },
  };
}

test.describe('F4.1 End-to-End Verification (real local API + role/name interactions)', () => {
  test('navigates across all 5 screens via primary rail (desktop) and mobile menu (390 px) with zero console errors', async ({
    page,
  }) => {
    const errors = attachErrorCollector(page);

    await page.goto('/');
    await expect(page.getByRole('heading', { level: 1, name: 'لا توجد صورة حديثة' })).toBeVisible();

    const primaryNav = page.getByRole('navigation', { name: 'التنقل الرئيسي' });

    await primaryNav.getByRole('link', { name: 'الأدلة' }).click();
    await expect(page).toHaveURL(/\/evidence$/);
    await expect(page.getByRole('heading', { level: 1, name: 'الأدلة' })).toBeVisible();

    await primaryNav.getByRole('link', { name: 'إعادة نيسان 2026' }).click();
    await expect(page).toHaveURL(/\/replay$/);
    await expect(page.getByRole('heading', { level: 1, name: /إعادة نيسان/ })).toBeVisible();

    await primaryNav.getByRole('link', { name: 'زمن الوصول' }).click();
    await expect(page).toHaveURL(/\/eta$/);
    await expect(page.getByRole('heading', { level: 1, name: 'زمن الوصول' })).toBeVisible();
    await expect(page.getByRole('rowheader', { name: 'الصويرة' })).toBeVisible();
    await expect(page.getByRole('rowheader', { name: 'الكوت' })).toBeVisible();

    await primaryNav.getByRole('link', { name: 'عن المشروع' }).click();
    await expect(page).toHaveURL(/\/about$/);
    await expect(page.getByRole('heading', { level: 1, name: 'عن المشروع' })).toBeVisible();

    await primaryNav.getByRole('link', { name: 'الرئيسية' }).click();
    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByRole('heading', { level: 1, name: 'لا توجد صورة حديثة' })).toBeVisible();

    // Mobile 390px menu open, Escape close, and navigation via role & name
    await page.setViewportSize({ width: 390, height: 844 });
    const openMenuBtn = page.getByRole('button', { name: 'فتح القائمة' });
    await expect(openMenuBtn).toBeVisible();
    await openMenuBtn.click();

    const closeMenuBtn = page.getByRole('button', { name: 'إغلاق القائمة' });
    await expect(closeMenuBtn).toHaveAttribute('aria-expanded', 'true');
    await page.keyboard.press('Escape');
    await expect(openMenuBtn).toHaveAttribute('aria-expanded', 'false');

    await openMenuBtn.click();
    const mobileNav = page.getByRole('navigation', { name: 'قائمة التنقل' });
    await mobileNav.getByRole('link', { name: 'زمن الوصول' }).click();
    await expect(page).toHaveURL(/\/eta$/);
    await expect(openMenuBtn).toHaveAttribute('aria-expanded', 'false');

    errors.assertClean();
  });

  test('renders live Home STALE state with real 10 m satellite map, zoom/reset/corridor controls, and keyboard map pan', async ({
    page,
  }) => {
    const errors = attachErrorCollector(page);
    await page.goto('/');

    await expect(page.getByRole('heading', { level: 1, name: 'لا توجد صورة حديثة' })).toBeVisible();
    await expect(page.getByRole('heading', { level: 2, name: 'الإرشاد الموجه للمربي' })).toBeVisible();

    // Confirm real 609x718 Sentinel-2 preview PNG loads inside Leaflet with zero third-party tiles
    const mapImage = page.locator('.leaflet-image-layer');
    await expect(mapImage).toBeVisible();
    await expect
      .poll(async () =>
        mapImage.evaluate((el) => {
          const img = el as HTMLImageElement;
          return img.complete ? img.naturalWidth : 0;
        }),
      )
      .toBe(609);

    expect(await page.locator('.leaflet-tile').count()).toBe(0);

    // Click map toolbar controls strictly by role & accessible name
    await page.getByRole('button', { name: 'تكبير الخريطة' }).click();
    await page.getByRole('button', { name: 'تصغير الخريطة' }).click();
    await page.getByRole('button', { name: 'إعادة ضبط عرض الخريطة' }).click();

    const corridorBtn = page.getByRole('button', { name: 'إظهار أو إخفاء ممر النهر المرجعي' });
    await expect(corridorBtn).toHaveAttribute('aria-pressed', 'true');
    await corridorBtn.click();
    await expect(corridorBtn).toHaveAttribute('aria-pressed', 'false');
    await corridorBtn.click();
    await expect(corridorBtn).toHaveAttribute('aria-pressed', 'true');

    // Keyboard interaction on the interactive map region
    const mapRegion = page.getByRole('application', { name: /خريطة تفاعلية/ });
    await mapRegion.focus();
    await page.keyboard.press('ArrowUp');
    await page.keyboard.press('+');
    await page.keyboard.press('0');

    errors.assertClean();
  });

  test('renders all operational Home states (CHECK_NOW active/expired, WATCH, NORMAL, WATCH+STALE, rain unavailable)', async ({
    page,
  }) => {
    const errors = attachErrorCollector(page);
    const fixtures = buildHomeStatusFixtures();

    // 1. CHECK_NOW active -> arrival windows visible
    await page.route('**/api/v1/status', (route) =>
      route.fulfill({ json: fixtures.checkNowActive }),
    );
    await page.goto('/', { waitUntil: 'networkidle' });
    await expect(page.getByRole('heading', { level: 1, name: 'فحص ميداني فوري' })).toBeVisible();
    await expect(
      page.getByRole('heading', { level: 2, name: 'نطاقات زمن الوصول التقديرية' }),
    ).toBeVisible();
    await expect(page.getByRole('region', { name: 'نطاقات زمن الوصول التقديرية' })).toContainText(
      'الصويرة',
    );
    await page.unroute('**/api/v1/status');

    // 2. CHECK_NOW expired -> arrival station list hidden, expiry notice visible
    await page.route('**/api/v1/status', (route) =>
      route.fulfill({ json: fixtures.checkNowExpired }),
    );
    await page.reload({ waitUntil: 'networkidle' });
    await expect(page.getByRole('heading', { level: 1, name: 'فحص ميداني فوري' })).toBeVisible();
    await expect(
      page.getByRole('region', { name: 'حالة نطاقات زمن الوصول التقديرية', exact: true }),
    ).toBeVisible();
    await expect(
      page.getByRole('region', { name: 'نطاقات زمن الوصول التقديرية', exact: true }),
    ).toHaveCount(0);
    await page.unroute('**/api/v1/status');

    // 3. WATCH -> no arrival windows on Home
    await page.route('**/api/v1/status', (route) => route.fulfill({ json: fixtures.watch }));
    await page.reload({ waitUntil: 'networkidle' });
    await expect(page.getByRole('heading', { level: 1, name: 'حالة ترقّب' })).toBeVisible();
    await expect(
      page.getByRole('region', { name: 'نطاقات زمن الوصول التقديرية', exact: true }),
    ).toHaveCount(0);
    await page.unroute('**/api/v1/status');

    // 4. NORMAL -> mandatory "هذا لا يعني أن الماء آمن." visible, no arrival windows
    await page.route('**/api/v1/status', (route) => route.fulfill({ json: fixtures.normal }));
    await page.reload({ waitUntil: 'networkidle' });
    await expect(page.getByRole('heading', { level: 1, name: 'وضع اعتيادي' })).toBeVisible();
    await expect(page.getByText('هذا لا يعني أن الماء آمن.')).toBeVisible();
    await expect(
      page.getByRole('region', { name: 'نطاقات زمن الوصول التقديرية', exact: true }),
    ).toHaveCount(0);
    await page.unroute('**/api/v1/status');

    // 5. Combined WATCH + old image (FE-04)
    await page.route('**/api/v1/status', (route) =>
      route.fulfill({ json: fixtures.watchWithOldImage }),
    );
    await page.reload({ waitUntil: 'networkidle' });
    await expect(page.getByRole('heading', { level: 1, name: 'حالة ترقّب' })).toBeVisible();
    await expect(page.getByText('تنبيه إضافي: لا توجد صورة فضائية حديثة')).toBeVisible();
    await page.unroute('**/api/v1/status');

    // 6. NORMAL + rain data unavailable (FE-03) -> never 0.0 ملم
    await page.route('**/api/v1/status', (route) =>
      route.fulfill({ json: fixtures.normalRainUnavailable }),
    );
    await page.reload({ waitUntil: 'networkidle' });
    await expect(page.getByRole('heading', { level: 1, name: 'وضع اعتيادي' })).toBeVisible();
    await expect(page.getByText('بيانات أمطار حمرين غير متوفرة أو غير محدّثة')).toBeVisible();
    await expect(page.getByText('0.0 ملم')).toHaveCount(0);

    errors.assertClean();
  });

  test('handles API down (never NORMAL) and recovers on Retry button click', async ({
    page,
  }) => {
    const errors = attachErrorCollector(page, { ignoreHttpErrorLogs: true });

    // API down on /api/v1/status
    let statusCalls = 0;
    await page.route('**/api/v1/status', (route) => {
      statusCalls += 1;
      if (statusCalls === 1) {
        return route.fulfill({
          status: 503,
          json: {
            error_code: 'SERVICE_UNAVAILABLE',
            detail: 'Simulated outage',
            message_ar: 'تعذّر الاتصال بخادم مرصد بقعة دجلة حالياً.',
          },
        });
      }
      return route.continue();
    });

    await page.goto('/');
    await expect(page.getByRole('heading', { level: 2, name: 'تعذّر تحميل حالة النهر' })).toBeVisible();
    await expect(page.getByRole('heading', { level: 1, name: 'وضع اعتيادي' })).toHaveCount(0);

    // Click Retry strictly by role & name
    await page.getByRole('button', { name: 'إعادة المحاولة' }).click();
    await expect(page.getByRole('heading', { level: 1, name: 'لا توجد صورة حديثة' })).toBeVisible();
    await page.unroute('**/api/v1/status');

    errors.assertClean();
  });

  test('recovers from preview PNG HTTP 503 when clicking the map Retry button', async ({
    page,
  }) => {
    const errors = attachErrorCollector(page, { ignoreHttpErrorLogs: true });

    const previewUrls: string[] = [];
    await page.route('**/api/v1/observations/*/preview*', (route) => {
      const url = route.request().url();
      if (url.includes('format=json')) {
        return route.continue();
      }
      previewUrls.push(url);
      if (previewUrls.length === 1) {
        return route.fulfill({
          status: 503,
          json: {
            error_code: 'PREVIEW_FETCH_FAILED',
            detail: 'Simulated preview 503',
            message_ar: 'تعذّر تحميل صورة المعاينة مؤقتاً.',
          },
        });
      }
      return route.continue();
    });

    await page.goto('/');
    const mapAlert = page.getByRole('alert');
    await expect(mapAlert).toContainText('تعذّر تحميل صورة المعاينة الفضائية');
    await mapAlert.getByRole('button', { name: 'إعادة المحاولة' }).click();

    await expect(mapAlert).toHaveCount(0);
    await expect
      .poll(async () =>
        page.locator('.leaflet-image-layer').evaluate((el) => (el as HTMLImageElement).naturalWidth),
      )
      .toBe(609);
    expect(previewUrls.length).toBeGreaterThanOrEqual(2);
    expect(previewUrls[1]).toContain('retry=1');

    errors.assertClean();
  });

  test('shows slow-wake loading state (never NORMAL) and offline banner without SW caching', async ({
    page,
    context,
  }) => {
    const errors = attachErrorCollector(page);

    let releaseStatus!: () => void;
    const statusGate = new Promise<void>((resolve) => {
      releaseStatus = resolve;
    });

    await page.route('**/api/v1/status', async (route) => {
      await statusGate;
      await route.continue();
    });

    await page.goto('/');
    await expect(page.getByRole('status', { name: 'جارٍ تحميل الحالة الحالية للنهر...' })).toBeVisible();
    await expect(page.getByRole('heading', { level: 1, name: 'وضع اعتيادي' })).toHaveCount(0);
    await expect(page.getByText(/الاستضافة المجانية تدخل وضع السكون/)).toBeVisible({ timeout: 7000 });
    releaseStatus();
    await expect(page.getByRole('heading', { level: 1, name: 'لا توجد صورة حديثة' })).toBeVisible({
      timeout: 8000,
    });
    await expect(page.locator('.leaflet-image-layer')).toBeVisible();
    await page.unroute('**/api/v1/status');

    // Offline banner (FE-11)
    await context.setOffline(true);
    await expect(page.getByText(/أنت غير متصل بالإنترنت حالياً/)).toBeVisible();
    await context.setOffline(false);
    await expect(page.getByText(/أنت غير متصل بالإنترنت حالياً/)).toHaveCount(0);

    errors.assertClean();
  });

  test('steps through April 2026 replay from first day (04-01) to last day (04-30), handles rejected & missing/stale days, and loads preview lazily', async ({
    page,
  }) => {
    const errors = attachErrorCollector(page);
    const previewPngRequests: string[] = [];

    page.on('request', (req) => {
      const url = req.url();
      if (url.includes('/api/v1/observations/') && url.includes('/preview') && !url.includes('format=json')) {
        previewPngRequests.push(url);
      }
    });

    await page.goto('/replay');
    await expect(page.getByRole('heading', { level: 2, name: /2026-04-01/ })).toBeVisible();

    const prevBtn = page.getByRole('button', { name: 'السابق' });
    const nextBtn = page.getByRole('button', { name: 'التالي' });

    await expect(prevBtn).toBeDisabled();
    await expect(nextBtn).toBeEnabled();

    // Step chronologically from day 1 (2026-04-01) through day 30 (2026-04-30) via Next button
    for (let day = 2; day <= 30; day += 1) {
      await nextBtn.click();
      const iso = `2026-04-${String(day).padStart(2, '0')}`;
      await expect(page.getByRole('heading', { level: 2, name: new RegExp(iso) })).toBeVisible();

      if (day === 5) {
        await expect(page.getByRole('heading', { level: 3, name: 'فحص ميداني فوري' })).toBeVisible();
        await expect(
          page.getByRole('region', { name: 'نطاقات زمن الوصول التقديرية' }),
        ).toContainText('الصويرة');
      } else if (day === 12) {
        await expect(page.getByRole('heading', { level: 3, name: 'فحص ميداني فوري' })).toBeVisible();
        await expect(page.getByText('SKIP_CLOUD_SCL')).toBeVisible();
      } else if (day === 14) {
        await expect(page.getByRole('heading', { level: 3, name: 'حالة ترقّب' })).toBeVisible();
      } else if (day === 21) {
        await expect(page.getByRole('heading', { level: 3, name: 'وضع اعتيادي' })).toBeVisible();
        await expect(page.getByText('هذا لا يعني أن الماء آمن.')).toBeVisible();
      } else if (day === 22) {
        await expect(page.getByRole('heading', { level: 3, name: 'فحص ميداني فوري' })).toBeVisible();
      } else if (day === 30) {
        await expect(page.getByRole('heading', { level: 3, name: 'فحص ميداني فوري' })).toBeVisible();
        await expect(page.getByText('SKIP_GLINT_ASYMMETRIC')).toBeVisible();
        await expect(nextBtn).toBeDisabled();
      }
    }

    // Zero preview PNGs fetched across all 30 days until explicitly expanded
    expect(previewPngRequests).toHaveLength(0);

    // Explicitly open opt-in satellite preview for day 30's carried scene (2026-04-24)
    await page.getByRole('button', { name: 'معاينة الصورة الفضائية المعتمدة لهذا اليوم' }).click();
    await expect(page.locator('.leaflet-image-layer')).toBeVisible();
    await expect.poll(() => previewPngRequests.length).toBe(1);

    // Synthetic STALE vs missing day edge check (Q-06)
    await page.route('**/api/v1/replay/april-2026', (route) =>
      route.fulfill({ json: buildReplayStaleAndMissingFixture() }),
    );
    await page.reload();
    await page.getByRole('button', { name: /2026-04-15: لا بيانات/ }).click();
    await expect(page.getByText('لا توجد بيانات مسجّلة لهذا اليوم')).toBeVisible();

    await page.getByRole('button', { name: /2026-04-16 — لا توجد صورة حديثة/ }).click();
    await expect(page.getByRole('heading', { level: 3, name: 'لا توجد صورة حديثة' })).toBeVisible();

    errors.assertClean();
  });

  test('verifies Evidence view-only preview, rain chart missing days, filters, and empty archive', async ({
    page,
  }) => {
    const errors = attachErrorCollector(page);
    const previewPngRequests: string[] = [];

    page.on('request', (req) => {
      const url = req.url();
      if (url.includes('/api/v1/observations/') && url.includes('/preview') && !url.includes('format=json')) {
        previewPngRequests.push(url);
      }
    });

    await page.goto('/evidence');
    await expect(page.getByRole('heading', { level: 1, name: 'الأدلة' })).toBeVisible();
    await expect(page.locator('.leaflet-image-layer')).toBeVisible();
    await expect(page.locator('[data-rain-status="missing"]')).toHaveCount(7);
    expect(previewPngRequests).toHaveLength(1);

    // Switch rain chart to 30-day scene-aligned window via role & name
    await page.getByRole('button', { name: '30 يوماً حتى تاريخ المشهد' }).click();
    await expect(page.getByRole('button', { name: '30 يوماً حتى تاريخ المشهد' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );

    // Filter to rejected scenes by role & name
    await page.getByRole('button', { name: 'المرفوضة فقط' }).click();
    await expect(page.getByRole('button', { name: 'المرفوضة فقط' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );

    // Empty observations archive state
    await page.route('**/api/v1/observations*', (route) =>
      route.fulfill({ json: { total: 0, limit: 50, items: [] } }),
    );
    await page.reload();
    await expect(
      page.getByRole('heading', { level: 2, name: 'لا تتوفر أدلة مسجلة حالياً' }),
    ).toBeVisible();
    await page.getByRole('link', { name: 'العودة إلى الرئيسية' }).click();
    await expect(page).toHaveURL(/\/$/);

    errors.assertClean();
  });

  test('supports direct URL refresh on every screen and renders Arabic 404 for unknown routes & unknown scenes', async ({
    page,
  }) => {
    const errors = attachErrorCollector(page, { ignoreHttpErrorLogs: true });

    for (const routeCheck of [
      { path: '/evidence/S2C_38SMB_20260405_0_L2A', heading: 'الأدلة' },
      { path: '/replay', heading: /إعادة نيسان/ },
      { path: '/eta', heading: 'زمن الوصول' },
      { path: '/about', heading: 'عن المشروع' },
    ]) {
      await page.goto(routeCheck.path, { waitUntil: 'networkidle' });
      await expect(page.getByRole('heading', { level: 1, name: routeCheck.heading })).toBeVisible();
      await page.reload({ waitUntil: 'networkidle' });
      await expect(page.getByRole('heading', { level: 1, name: routeCheck.heading })).toBeVisible();
    }

    // Unknown scene_id -> 404 panel on Evidence
    await page.goto('/evidence/SCENE_DOES_NOT_EXIST_404', { waitUntil: 'networkidle' });
    await expect(
      page.getByRole('heading', { level: 2, name: 'المشهد المطلوب غير موجود' }),
    ).toBeVisible();
    await page.getByRole('link', { name: 'عرض أحدث مشهد متاح' }).click();
    await expect(page).toHaveURL(/\/evidence$/);
    await page.waitForLoadState('networkidle');

    // Unknown top-level route -> 404 page with working link back to Home
    await page.goto('/unknown-page-404', { waitUntil: 'networkidle' });
    await expect(page.getByRole('heading', { level: 1, name: 'الصفحة غير موجودة' })).toBeVisible();
    await page.getByRole('link', { name: 'العودة إلى الرئيسية' }).click();
    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByRole('heading', { level: 1, name: 'لا توجد صورة حديثة' })).toBeVisible();
    await page.waitForLoadState('networkidle');

    errors.assertClean();
  });
});
