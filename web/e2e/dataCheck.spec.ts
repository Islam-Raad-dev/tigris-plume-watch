import { expect, test } from '@playwright/test';
import type {
  AprilReplayResponse,
  EtaResponse,
  ObservationDetailResponse,
  ObservationsListResponse,
  StatusResponse,
} from '../src/api/types';
import { attachErrorCollector } from './fixtures';

const STATE_LABELS: Record<string, string> = {
  CHECK_NOW: 'فحص ميداني فوري',
  WATCH: 'حالة ترقّب',
  NORMAL: 'وضع اعتيادي',
  STALE: 'لا توجد صورة حديثة',
};

const REQUIRED_APRIL_DATES = [
  '2026-04-04',
  '2026-04-05',
  '2026-04-14',
  '2026-04-22',
  '2026-04-30',
] as const;

test.describe('F4.6 Data Check: Live Local API Responses vs Rendered UI Values (zero mocks)', () => {
  test('matches /api/v1/replay/april-2026 and /api/v1/observations/{id} verbatim for 2026-04-04, 04-05, 04-14, 04-22, and 04-30', async ({
    page,
    request,
  }) => {
    const errors = attachErrorCollector(page);

    const replayRes = await request.get('/api/v1/replay/april-2026');
    expect(replayRes.status()).toBe(200);
    const replayData = (await replayRes.json()) as AprilReplayResponse;

    const summaryRows: Array<Record<string, unknown>> = [];

    // 1. Replay UI verification against raw API JSON
    await page.goto('/replay');
    await expect(page.getByRole('heading', { level: 2, name: /2026-04-01/ })).toBeVisible();

    for (const dateStr of REQUIRED_APRIL_DATES) {
      const apiDay = replayData.days.find((d) => d.date === dateStr);
      expect(apiDay, `Missing ${dateStr} in /api/v1/replay/april-2026`).toBeDefined();
      if (!apiDay) continue;

      await page.getByRole('button', { name: new RegExp(dateStr) }).click();
      await expect(page.getByRole('heading', { level: 2, name: new RegExp(dateStr) })).toBeVisible();

      const expectedStateLabel = STATE_LABELS[apiDay.state];
      await expect(page.getByRole('heading', { level: 3, name: expectedStateLabel })).toBeVisible();

      // Exact plume width percentage & Hamrin 17d rain peak
      const detailRegion = page.locator('section[aria-labelledby="replay-day-heading"]');
      if (apiDay.plume_width_fraction !== null) {
        const expectedPct = `${Math.round(apiDay.plume_width_fraction * 100)}%`;
        await expect(detailRegion).toContainText(expectedPct);
      } else {
        await expect(detailRegion).toContainText('غير متوفرة');
      }

      if (apiDay.rain_peak_17d_in_prior_14d_mm !== null) {
        const expectedRain = `${apiDay.rain_peak_17d_in_prior_14d_mm.toFixed(1)} ملم`;
        await expect(detailRegion).toContainText(expectedRain);
      }

      // Verbatim unchanged backend advisory under "الإرشاد الموجه للمربي"
      const advisorySection = page.getByRole('region', { name: 'الإرشاد الموجه للمربي' });
      await expect(advisorySection).toContainText(apiDay.advisory.title_ar);
      await expect(advisorySection).toContainText(apiDay.advisory.reason_ar);
      await expect(advisorySection).toContainText(apiDay.advisory.field_check_ar);
      await expect(advisorySection).toContainText(apiDay.advisory.last_valid_image_ar);
      await expect(advisorySection).toContainText(apiDay.advisory.disclaimer_ar);

      // ETA rules: active stations in CHECK_NOW when not all_expired; expiry notice when all_expired; absent otherwise
      if (apiDay.state === 'CHECK_NOW' && apiDay.eta && !apiDay.eta.all_expired) {
        const etaRegion = page.getByRole('region', {
          name: 'نطاقات زمن الوصول التقديرية',
          exact: true,
        });
        await expect(etaRegion).toBeVisible();
        for (const st of apiDay.eta.stations) {
          await expect(etaRegion).toContainText(st.station_ar);
          await expect(etaRegion).toContainText(
            `${st.min_hours.toFixed(1)}–${st.max_hours.toFixed(1)}`,
          );
        }
      } else if (apiDay.state === 'CHECK_NOW' && apiDay.eta?.all_expired) {
        await expect(
          page.getByRole('region', { name: 'حالة نطاقات زمن الوصول التقديرية', exact: true }),
        ).toBeVisible();
      } else {
        await expect(
          page.getByRole('region', { name: 'نطاقات زمن الوصول التقديرية', exact: true }),
        ).toHaveCount(0);
      }

      // Same-day rejected pass verification (2026-04-30)
      if (apiDay.same_day_scene && !apiDay.same_day_scene.valid) {
        if (apiDay.same_day_scene.reject_reason) {
          await expect(detailRegion).toContainText(apiDay.same_day_scene.reject_reason);
        }
        if (apiDay.same_day_scene.reject_reason_ar) {
          await expect(detailRegion).toContainText(apiDay.same_day_scene.reject_reason_ar);
        }
      }

      summaryRows.push({
        date: dateStr,
        replay_state: apiDay.state,
        scene_id: apiDay.same_day_scene?.scene_id ?? apiDay.latest_valid_scene_id,
        valid_same_day: apiDay.same_day_scene?.valid ?? null,
        reject_code: apiDay.same_day_scene?.reject_reason ?? null,
        pw_pct:
          apiDay.plume_width_fraction !== null
            ? `${Math.round(apiDay.plume_width_fraction * 100)}%`
            : 'null',
        rain_mm: apiDay.rain_peak_17d_in_prior_14d_mm,
        eta_all_expired: apiDay.eta ? apiDay.eta.all_expired : null,
      });
    }

    // 2. Evidence Detail UI verification against raw /api/v1/observations/{id} for all 5 April dates
    for (const dateStr of REQUIRED_APRIL_DATES) {
      const apiDay = replayData.days.find((d) => d.date === dateStr)!;
      const sceneId = apiDay.same_day_scene?.scene_id ?? apiDay.latest_valid_scene_id;
      expect(sceneId).toBeTruthy();

      const detailRes = await request.get(`/api/v1/observations/${encodeURIComponent(sceneId!)}`);
      expect(detailRes.status()).toBe(200);
      const apiDetail = (await detailRes.json()) as ObservationDetailResponse;

      await page.goto(`/evidence/${encodeURIComponent(sceneId!)}`);
      await expect(page.getByText(apiDetail.scene_id).first()).toBeVisible();

      const main = page.locator('#main-content');
      if (apiDetail.valid) {
        if (apiDetail.plume_width_fraction !== null) {
          await expect(main).toContainText(`${Math.round(apiDetail.plume_width_fraction * 100)}%`);
        }
        if (apiDetail.cloud !== null) {
          await expect(main).toContainText(`${apiDetail.cloud.toFixed(1)}%`);
        }
        if (typeof apiDetail.dn_over_up === 'number') {
          await expect(main).toContainText(apiDetail.dn_over_up.toFixed(3));
        }
        if (typeof apiDetail.darkening_pct === 'number') {
          await expect(main).toContainText(`${apiDetail.darkening_pct.toFixed(1)}%`);
        }
      } else {
        if (apiDetail.reject_reason) {
          await expect(main).toContainText(apiDetail.reject_reason);
        }
        if (apiDetail.reject_reason_ar) {
          await expect(main).toContainText(apiDetail.reject_reason_ar);
        }
        // Optical detail section must show غير متوفرة, never 0%
        const widthSection = page.locator('section[aria-labelledby="evidence-width-heading"]');
        await expect(widthSection).toContainText('غير متوفرة');
      }
    }

    console.log('[F4.6_APRIL_CHECK_SUMMARY]', JSON.stringify(summaryRows));
    errors.assertClean();
  });

  test('matches live /api/v1/status, latest /api/v1/observations scene, and /api/v1/eta verbatim', async ({
    page,
    request,
  }) => {
    const errors = attachErrorCollector(page);

    // 1. Live Home vs GET /api/v1/status
    const statusRes = await request.get('/api/v1/status');
    expect(statusRes.status()).toBe(200);
    const apiStatus = (await statusRes.json()) as StatusResponse;

    await page.goto('/');
    const expectedHomeLabel = STATE_LABELS[apiStatus.state];
    await expect(page.getByRole('heading', { level: 1, name: expectedHomeLabel })).toBeVisible();

    const statusCol = page.getByRole('region', { name: 'حالة النهر والقياسات' });
    await expect(statusCol).toContainText(apiStatus.as_of_date);

    if (apiStatus.plume_width_fraction === null) {
      await expect(statusCol).toContainText('غير متوفرة');
    } else {
      await expect(statusCol).toContainText(`${Math.round(apiStatus.plume_width_fraction * 100)}%`);
    }

    if (!apiStatus.rain_data_available && !apiStatus.rain_flag_active) {
      await expect(statusCol).toContainText('بيانات أمطار حمرين غير متوفرة أو غير محدّثة');
      await expect(statusCol).not.toContainText('0.0 ملم');
    }

    const advisorySection = page.getByRole('region', { name: 'الإرشاد الموجه للمربي' });
    await expect(advisorySection).toContainText(apiStatus.advisory.title_ar);
    await expect(advisorySection).toContainText(apiStatus.advisory.reason_ar);
    await expect(advisorySection).toContainText(apiStatus.advisory.field_check_ar);
    await expect(advisorySection).toContainText(apiStatus.advisory.last_valid_image_ar);
    await expect(advisorySection).toContainText(apiStatus.advisory.disclaimer_ar);

    // 2. Latest scene on /evidence vs GET /api/v1/observations?limit=1 + /observations/{id}
    const obsRes = await request.get('/api/v1/observations?limit=1');
    expect(obsRes.status()).toBe(200);
    const obsList = (await obsRes.json()) as ObservationsListResponse;
    expect(obsList.items.length).toBe(1);
    const latestScene = obsList.items[0];

    const latestDetailRes = await request.get(
      `/api/v1/observations/${encodeURIComponent(latestScene.scene_id)}`,
    );
    expect(latestDetailRes.status()).toBe(200);
    const latestDetail = (await latestDetailRes.json()) as ObservationDetailResponse;

    await page.goto('/evidence');
    await expect(page.getByText(latestDetail.scene_id).first()).toBeVisible();
    if (latestDetail.plume_width_fraction !== null) {
      await expect(page.locator('section[aria-labelledby="evidence-width-heading"]')).toContainText(
        `${Math.round(latestDetail.plume_width_fraction * 100)}%`,
      );
    }
    if (latestDetail.cloud !== null) {
      await expect(page.locator('#main-content')).toContainText(
        `${latestDetail.cloud.toFixed(1)}%`,
      );
    }
    const latestDnOverUp = latestDetail.dn_over_up;
    if (typeof latestDnOverUp === 'number') {
      await expect(page.locator('#main-content')).toContainText(latestDnOverUp.toFixed(3));
    }

    // 3. Travel Time (/eta) hours-only verbatim match vs GET /api/v1/eta
    const etaRes = await request.get('/api/v1/eta');
    expect(etaRes.status()).toBe(200);
    const apiEta = (await etaRes.json()) as EtaResponse;

    await page.goto('/eta');
    await expect(page.locator('#main-content')).toContainText(apiEta.disclaimer_ar);
    for (const st of apiEta.stations) {
      await expect(page.getByRole('rowheader', { name: st.station_ar })).toBeVisible();
      await expect(page.locator('#main-content')).toContainText(
        `${st.min_hours.toFixed(1)}–${st.max_hours.toFixed(1)}`,
      );
    }

    console.log(
      '[F4.6_LIVE_CHECK_SUMMARY]',
      JSON.stringify({
        as_of_date: apiStatus.as_of_date,
        live_state: apiStatus.state,
        latest_scene_id: latestDetail.scene_id,
        latest_acquired_date: latestDetail.acquired_date,
        latest_pw_pct:
          latestDetail.plume_width_fraction !== null
            ? `${Math.round(latestDetail.plume_width_fraction * 100)}%`
            : 'null',
        latest_dn_over_up: latestDnOverUp ?? null,
        eta_station_count: apiEta.stations.length,
      }),
    );

    errors.assertClean();
  });
});
