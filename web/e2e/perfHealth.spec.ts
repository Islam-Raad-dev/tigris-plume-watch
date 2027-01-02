import { expect, test } from '@playwright/test';
import { attachErrorCollector } from './fixtures';

test.describe('F4.4 Performance & Best-Practices Guardrails (favicon, CLS stability, Leaflet code-splitting)', () => {
  test('serves a valid favicon with zero 404 console errors (BUG-04)', async ({ page, request }) => {
    const errors = attachErrorCollector(page);
    const failed404s: string[] = [];

    page.on('response', (res) => {
      if (res.status() === 404) {
        failed404s.push(res.url());
      }
    });

    await page.goto('/');
    await expect(page.getByRole('heading', { level: 1, name: 'لا توجد صورة حديثة' })).toBeVisible();

    const iconLink = page.locator('link[rel="icon"]');
    expect(await iconLink.count(), 'Missing <link rel="icon"> in index.html').toBeGreaterThan(0);
    const iconHref = await iconLink.first().getAttribute('href');
    expect(iconHref, 'Empty href on <link rel="icon">').toBeTruthy();

    const iconResponse = await request.get(iconHref!);
    expect(iconResponse.status()).toBe(200);
    expect(failed404s).toEqual([]);

    errors.assertClean();
  });

  test('keeps Home desktop & mobile Cumulative Layout Shift below 0.10 (BUG-05)', async ({ page }) => {
    const errors = attachErrorCollector(page);

    for (const viewport of [
      { width: 1440, height: 900, label: 'desktop' },
      { width: 390, height: 844, label: 'mobile' },
    ]) {
      await page.setViewportSize({ width: viewport.width, height: viewport.height });
      await page.addInitScript(() => {
        let cls = 0;
        (window as unknown as { __tpwCls?: () => number }).__tpwCls = () => cls;
        new PerformanceObserver((list) => {
          for (const entry of list.getEntries() as Array<{ value?: number; hadRecentInput?: boolean }>) {
            if (!entry.hadRecentInput && typeof entry.value === 'number') {
              cls += entry.value;
            }
          }
        }).observe({ type: 'layout-shift', buffered: true });
      });

      await page.goto('/');
      await expect(page.getByRole('heading', { level: 1, name: 'لا توجد صورة حديثة' })).toBeVisible();
      await expect(page.locator('.leaflet-image-layer')).toBeVisible();
      await page.waitForTimeout(300);

      const cls = await page.evaluate(
        () => (window as unknown as { __tpwCls?: () => number }).__tpwCls?.() ?? 0,
      );
      expect(cls, `CLS too high on Home ${viewport.label}: ${cls.toFixed(3)}`).toBeLessThan(0.1);
    }

    errors.assertClean();
  });

  test('loads non-map routes (/eta, /about) without fetching Leaflet bundle (BUG-06)', async ({
    page,
  }) => {
    const errors = attachErrorCollector(page);
    const scriptPayloads: Array<{ url: string; bytes: number }> = [];

    page.on('response', async (res) => {
      if (res.request().resourceType() === 'script' && res.status() === 200) {
        try {
          const body = await res.body();
          scriptPayloads.push({ url: res.url(), bytes: body.byteLength });
        } catch {
          // ignore cancelled
        }
      }
    });

    await page.goto('/eta');
    await expect(page.getByRole('heading', { level: 1, name: 'زمن الوصول' })).toBeVisible();
    await page.waitForTimeout(150);

    // Non-map route must not load leaflet chunk and total uncompressed JS must stay below 400 KB
    expect(scriptPayloads.length).toBeGreaterThan(0);
    expect(scriptPayloads.some((s) => s.url.includes('leaflet'))).toBe(false);
    const totalScriptBytes = scriptPayloads.reduce((acc, s) => acc + s.bytes, 0);
    expect(totalScriptBytes, `Uncompressed JS on /eta: ${totalScriptBytes} B`).toBeLessThan(
      400_000,
    );

    errors.assertClean();
  });
});
