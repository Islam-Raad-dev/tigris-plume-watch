import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';
import { attachErrorCollector, buildHomeStatusFixtures } from './fixtures';

const WCAG_TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];

interface AxeFinding {
  screen: string;
  id: string;
  impact: string | null | undefined;
  help: string;
  nodeCount: number;
  targets: string[];
}

async function runAxeAudit(
  page: Page,
  label: string,
  seriousBucket: AxeFinding[],
  nonCriticalBucket: AxeFinding[],
) {
  const results = await new AxeBuilder({ page }).withTags(WCAG_TAGS).analyze();

  for (const v of results.violations) {
    const entry: AxeFinding = {
      screen: label,
      id: v.id,
      impact: v.impact,
      help: v.help,
      nodeCount: v.nodes.length,
      targets: v.nodes.slice(0, 3).map((n) => n.target.join(' ')),
    };
    if (v.impact === 'serious' || v.impact === 'critical') {
      seriousBucket.push(entry);
    } else {
      nonCriticalBucket.push(entry);
    }
  }
}

test.describe('F4.2 Accessibility Verification (axe, keyboard, focus order, 200% zoom, reduced motion)', () => {
  test('passes axe WCAG 2.2 AA with 0 serious/critical violations on every screen and state', async ({
    page,
  }) => {
    test.slow();
    const errors = attachErrorCollector(page, { ignoreHttpErrorLogs: true });
    const seriousFindings: AxeFinding[] = [];
    const nonCriticalFindings: AxeFinding[] = [];

    // 1. Live Home (desktop 1440px, STALE)
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/');
    await expect(page.getByRole('heading', { level: 1, name: 'لا توجد صورة حديثة' })).toBeVisible();
    await expect(page.locator('.leaflet-image-layer')).toBeVisible();
    await runAxeAudit(page, 'home-live-stale-1440', seriousFindings, nonCriticalFindings);

    // 2. Live Home (mobile 390px, menu closed + menu open)
    await page.setViewportSize({ width: 390, height: 844 });
    await expect(page.getByRole('button', { name: 'فتح القائمة' })).toBeVisible();
    await runAxeAudit(page, 'home-live-stale-390', seriousFindings, nonCriticalFindings);
    await page.getByRole('button', { name: 'فتح القائمة' }).click();
    await expect(page.getByRole('button', { name: 'إغلاق القائمة' })).toBeVisible();
    await runAxeAudit(page, 'home-live-mobile-menu-open-390', seriousFindings, nonCriticalFindings);
    await page.getByRole('button', { name: 'إغلاق القائمة' }).click();
    await page.setViewportSize({ width: 1440, height: 900 });

    // 3. Home synthetic states (CHECK_NOW active, WATCH, NORMAL, API 503 error)
    const fixtures = buildHomeStatusFixtures();
    for (const [stateKey, payload, heading] of [
      ['home-check-now-active', fixtures.checkNowActive, 'فحص ميداني فوري'],
      ['home-watch', fixtures.watch, 'حالة ترقّب'],
      ['home-normal', fixtures.normal, 'وضع اعتيادي'],
    ] as const) {
      await page.route('**/api/v1/status', (route) => route.fulfill({ json: payload }));
      await page.goto('/');
      await expect(page.getByRole('heading', { level: 1, name: heading })).toBeVisible();
      await runAxeAudit(page, stateKey, seriousFindings, nonCriticalFindings);
      await page.unroute('**/api/v1/status');
    }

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
    await page.goto('/');
    await expect(page.getByRole('heading', { level: 2, name: 'تعذّر تحميل حالة النهر' })).toBeVisible();
    await runAxeAudit(page, 'home-api-error', seriousFindings, nonCriticalFindings);
    await page.unroute('**/api/v1/status');

    // 4. Evidence: live latest, Apr 5 valid scene, Apr 12 rejected scene, empty archive
    await page.goto('/evidence');
    await expect(page.getByRole('heading', { level: 1, name: 'الأدلة' })).toBeVisible();
    await expect(page.getByRole('heading', { level: 2, name: 'أمطار حمرين' })).toBeVisible();
    await runAxeAudit(page, 'evidence-live-latest', seriousFindings, nonCriticalFindings);

    await page.goto('/evidence/S2C_38SMB_20260405_0_L2A');
    await expect(page.getByText('S2C_38SMB_20260405_0_L2A').first()).toBeVisible();
    await runAxeAudit(page, 'evidence-apr05-valid', seriousFindings, nonCriticalFindings);

    await page.goto('/evidence/S2C_38SMB_20260412_0_L2A');
    await expect(page.getByText('SKIP_CLOUD_SCL').first()).toBeVisible();
    await runAxeAudit(page, 'evidence-apr12-rejected', seriousFindings, nonCriticalFindings);

    await page.route('**/api/v1/observations?*', (route) =>
      route.fulfill({
        json: { count: 0, total: 0, limit: 20, offset: 0, items: [] },
      }),
    );
    await page.goto('/evidence');
    await expect(page.getByRole('heading', { level: 2, name: 'لا تتوفر أدلة مسجلة حالياً' })).toBeVisible();
    await runAxeAudit(page, 'evidence-empty', seriousFindings, nonCriticalFindings);
    await page.unroute('**/api/v1/observations?*');

    // 5. Replay: Apr 1, Apr 5 (with opt-in map expanded), Apr 12 (rejected + carried)
    await page.goto('/replay');
    await expect(page.getByRole('heading', { level: 2, name: /2026-04-01/ })).toBeVisible();
    await runAxeAudit(page, 'replay-apr01', seriousFindings, nonCriticalFindings);

    await page.getByRole('button', { name: /2026-04-05/ }).click();
    await expect(page.getByRole('heading', { level: 2, name: /2026-04-05/ })).toBeVisible();
    await page.getByRole('button', { name: 'معاينة الصورة الفضائية المعتمدة لهذا اليوم' }).click();
    await expect(page.locator('.leaflet-image-layer')).toBeVisible();
    await runAxeAudit(page, 'replay-apr05-with-map', seriousFindings, nonCriticalFindings);

    await page.getByRole('button', { name: /2026-04-12/ }).click();
    await expect(page.getByText('SKIP_CLOUD_SCL')).toBeVisible();
    await runAxeAudit(page, 'replay-apr12-rejected', seriousFindings, nonCriticalFindings);

    // 6. Arrival Time (/eta)
    await page.goto('/eta');
    await expect(page.getByRole('heading', { level: 1, name: 'زمن الوصول' })).toBeVisible();
    await runAxeAudit(page, 'eta-live', seriousFindings, nonCriticalFindings);

    // 7. About (/about)
    await page.goto('/about');
    await expect(page.getByRole('heading', { level: 1, name: 'عن المشروع' })).toBeVisible();
    await runAxeAudit(page, 'about-live', seriousFindings, nonCriticalFindings);

    // 8. 404 screen
    await page.goto('/not-a-valid-route');
    await expect(page.getByRole('heading', { level: 1, name: 'الصفحة غير موجودة' })).toBeVisible();
    await runAxeAudit(page, 'not-found-404', seriousFindings, nonCriticalFindings);

    if (nonCriticalFindings.length > 0) {
      console.log('[AXE_NON_CRITICAL_SUMMARY]', JSON.stringify(nonCriticalFindings, null, 2));
    }

    expect(
      seriousFindings,
      `axe serious/critical violations across 17 views:\n${JSON.stringify(seriousFindings, null, 2)}`,
    ).toEqual([]);

    errors.assertClean();
  });

  test('supports keyboard-only navigation, skip link, logical focus order, visible focus styles, and no keyboard traps', async ({
    page,
  }) => {
    const errors = attachErrorCollector(page);
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/');
    await expect(page.getByRole('heading', { level: 1, name: 'لا توجد صورة حديثة' })).toBeVisible();

    // First Tab lands on the skip link and reveals it visually
    await page.keyboard.press('Tab');
    const skipLink = page.getByRole('link', { name: 'تخطّي إلى المحتوى الرئيسي' });
    await expect(skipLink).toBeFocused();
    const skipBox = await skipLink.boundingBox();
    expect(skipBox).not.toBeNull();
    expect((skipBox?.y ?? -100)).toBeGreaterThanOrEqual(0);

    // Activating skip link moves focus directly into #main-content
    await page.keyboard.press('Enter');
    await expect
      .poll(async () =>
        page.evaluate(() => {
          const el = document.activeElement;
          return el?.id === 'main-content' || Boolean(el?.closest('#main-content'));
        }),
      )
      .toBe(true);

    // Navigate cleanly to `/` (clearing `#main-content` hash) and verify logical focus order across brand + 5 primary nav links
    await page.goto('/');
    await expect(page.getByRole('heading', { level: 1, name: 'لا توجد صورة حديثة' })).toBeVisible();

    const expectedNavSequence = [
      'تخطّي إلى المحتوى الرئيسي',
      'مرصد بقعة دجلة',
      'الرئيسية',
      'الأدلة',
      'إعادة نيسان 2026',
      'زمن الوصول',
      'عن المشروع',
    ];

    for (const expectedName of expectedNavSequence) {
      await page.keyboard.press('Tab');
      const focusedInfo = await page.evaluate(() => {
        const el = document.activeElement as HTMLElement | null;
        if (!el) return null;
        const style = window.getComputedStyle(el);
        return {
          text: (el.getAttribute('aria-label') || el.textContent || '').trim().replace(/\s+/g, ' '),
          outlineWidth: style.outlineWidth,
          outlineStyle: style.outlineStyle,
          boxShadow: style.boxShadow,
        };
      });
      expect(focusedInfo?.text).toContain(expectedName);
      const hasVisibleFocus =
        (focusedInfo?.outlineStyle !== 'none' && focusedInfo?.outlineWidth !== '0px') ||
        (focusedInfo?.boxShadow && focusedInfo.boxShadow !== 'none');
      expect(hasVisibleFocus, `Missing visible focus indicator on "${expectedName}"`).toBe(true);
    }

    // Tab forward into the map toolbar and map application and verify no keyboard trap
    let reachedMapApp = false;
    for (let i = 0; i < 20; i += 1) {
      await page.keyboard.press('Tab');
      const role = await page.evaluate(() => document.activeElement?.getAttribute('role'));
      if (role === 'application') {
        reachedMapApp = true;
        break;
      }
    }
    expect(reachedMapApp).toBe(true);

    // Keyboard controls inside map application work without trapping focus
    await page.keyboard.press('+');
    await page.keyboard.press('ArrowLeft');
    await page.keyboard.press('0');
    await page.keyboard.press('Tab');
    const escapedMap = await page.evaluate(() => document.activeElement?.getAttribute('role') !== 'application');
    expect(escapedMap).toBe(true);

    // Keyboard-only navigation to Replay & RTL arrow/Home/End stepping
    const replayLink = page.getByRole('link', { name: 'إعادة نيسان 2026' });
    await replayLink.focus();
    await page.keyboard.press('Enter');
    await expect(page).toHaveURL(/\/replay$/);
    await expect(page.getByRole('heading', { level: 2, name: /2026-04-01/ })).toBeVisible();

    const firstCell = page.getByRole('button', { name: /2026-04-01/ });
    await firstCell.focus();
    await page.keyboard.press('ArrowLeft'); // RTL next day -> Apr 2
    await expect(page.getByRole('heading', { level: 2, name: /2026-04-02/ })).toBeVisible();
    await page.keyboard.press('End'); // Jump to last day -> Apr 30
    await expect(page.getByRole('heading', { level: 2, name: /2026-04-30/ })).toBeVisible();
    await page.keyboard.press('Home'); // Jump back to first day -> Apr 1
    await expect(page.getByRole('heading', { level: 2, name: /2026-04-01/ })).toBeVisible();

    // Mobile 390px menu keyboard open + Escape restores focus to menu button
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto('/');
    const menuBtn = page.getByRole('button', { name: 'فتح القائمة' });
    await menuBtn.focus();
    await page.keyboard.press('Enter');
    await expect(page.getByRole('button', { name: 'إغلاق القائمة' })).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(page.getByRole('button', { name: 'فتح القائمة' })).toBeFocused();

    errors.assertClean();
  });

  test('remains readable with zero horizontal overflow at 200% zoom and 200% text scaling', async ({
    page,
  }) => {
    const errors = attachErrorCollector(page);
    const routes = [
      { path: '/', heading: 'لا توجد صورة حديثة' },
      { path: '/evidence', heading: 'الأدلة' },
      { path: '/replay', heading: /إعادة نيسان\s*2026/ },
      { path: '/eta', heading: 'زمن الوصول' },
      { path: '/about', heading: 'عن المشروع' },
    ];

    // Check 1: 720px CSS viewport (exact 200% browser zoom on 1440px desktop)
    await page.setViewportSize({ width: 720, height: 450 });
    for (const r of routes) {
      await page.goto(r.path);
      const h1 = page.getByRole('heading', { level: 1, name: r.heading });
      await expect(h1).toBeVisible();
      const overflow = await page.evaluate(() => ({
        scrollWidth: document.documentElement.scrollWidth,
        clientWidth: document.documentElement.clientWidth,
      }));
      expect(
        overflow.scrollWidth,
        `Horizontal overflow at 720px (200% of 1440px) on ${r.path}: scrollWidth=${overflow.scrollWidth}, clientWidth=${overflow.clientWidth}`,
      ).toBeLessThanOrEqual(overflow.clientWidth + 1);
    }

    // Check 2: 200% root text size (32px root font-size at 1440px — WCAG 1.4.4 Resize Text)
    await page.setViewportSize({ width: 1440, height: 900 });
    for (const r of routes) {
      await page.goto(r.path);
      await page.evaluate(() => {
        document.documentElement.style.fontSize = '200%';
      });
      const h1 = page.getByRole('heading', { level: 1, name: r.heading });
      await expect(h1).toBeVisible();
      const metrics = await page.evaluate(() => ({
        scrollWidth: document.documentElement.scrollWidth,
        clientWidth: document.documentElement.clientWidth,
        bodyFontPx: Number.parseFloat(window.getComputedStyle(document.body).fontSize),
      }));
      expect(metrics.bodyFontPx).toBeGreaterThanOrEqual(28);
      expect(
        metrics.scrollWidth,
        `Horizontal overflow at 200% font-size on ${r.path}: scrollWidth=${metrics.scrollWidth}, clientWidth=${metrics.clientWidth}`,
      ).toBeLessThanOrEqual(metrics.clientWidth + 1);
    }

    errors.assertClean();
  });

  test('honors prefers-reduced-motion: reduce across all screens and interactive controls', async ({
    page,
  }) => {
    const errors = attachErrorCollector(page);
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.setViewportSize({ width: 1440, height: 900 });

    await page.goto('/');
    await expect(page.getByRole('heading', { level: 1, name: 'لا توجد صورة حديثة' })).toBeVisible();

    const motionCheck = await page.evaluate(() => {
      const rootStyle = window.getComputedStyle(document.documentElement);
      const motionVar = rootStyle.getPropertyValue('--motion-duration').trim();
      const navLink = document.querySelector('.nav-link') as HTMLElement | null;
      const navTransition = navLink ? window.getComputedStyle(navLink).transitionDuration : 'none';
      const prefersReduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      return { motionVar, navTransition, prefersReduced };
    });

    expect(motionCheck.prefersReduced).toBe(true);
    expect(motionCheck.motionVar).toBe('0ms');
    const transitionDurations = motionCheck.navTransition
      .split(',')
      .map((part) => part.trim())
      .filter(Boolean);
    expect(transitionDurations.every((d) => d === '0s' || d === '0ms' || d === 'none')).toBe(true);

    // Interactive map controls still function cleanly under reduced motion
    await page.getByRole('button', { name: 'تكبير الخريطة' }).click();
    await page.getByRole('button', { name: 'إعادة ضبط عرض الخريطة' }).click();

    errors.assertClean();
  });
});
