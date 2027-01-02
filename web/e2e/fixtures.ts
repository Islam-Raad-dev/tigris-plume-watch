import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { expect, type Page } from '@playwright/test';
import type {
  AprilReplayResponse,
  RainHistoryResponse,
  ReplayDayResponse,
  StatusResponse,
} from '../src/api/types';

/**
 * Tracks browser console errors and uncaught page errors during a test.
 * Pass `ignoreHttpErrorLogs: true` ONLY in tests that intentionally inject HTTP 503/404 network failures.
 */
export function attachErrorCollector(page: Page, options: { ignoreHttpErrorLogs?: boolean } = {}) {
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

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const fixturePath = path.resolve(__dirname, '../src/test/fixtures/realApiResponses.json');

interface RawFixtureEnvelope {
  responses: {
    replay_april_2026: AprilReplayResponse;
    rain_april_slice: RainHistoryResponse;
    status_live_stale: StatusResponse;
  };
}

const raw = JSON.parse(fs.readFileSync(fixturePath, 'utf-8')) as RawFixtureEnvelope;

export const realReplayFixture: AprilReplayResponse = raw.responses.replay_april_2026;
export const realRainAprilSlice: RainHistoryResponse = raw.responses.rain_april_slice;

function replayDayToStatus(day: ReplayDayResponse): StatusResponse {
  const att = day.same_day_scene;
  return {
    mode: 'live',
    as_of_date: day.date,
    last_updated_at: day.latest_valid_acquired_at,
    model_run_id: realReplayFixture.model_run_id,
    state: day.state,
    is_safe_claim: false,
    non_safety_note_ar: day.non_safety_note_ar,
    is_stale: day.is_stale,
    rain_flag_active: day.rain_flag_active,
    rain_data_available: day.rain_data_available,
    rain_gated_mode: realReplayFixture.rain_gated_mode,
    latest_valid_scene_id: day.latest_valid_scene_id,
    latest_valid_acquired_at: day.latest_valid_acquired_at,
    image_age_days: day.image_age_days,
    latest_attempted_scene_id: att ? att.scene_id : day.latest_valid_scene_id,
    latest_attempted_reject_reason: att && !att.valid ? att.reject_reason : null,
    latest_attempted_reject_reason_ar: att && !att.valid ? att.reject_reason_ar : null,
    plume_width_fraction: day.plume_width_fraction,
    plume_width_threshold: day.plume_width_threshold,
    is_anomalous: day.is_anomalous,
    is_wide: day.is_wide,
    rain_sum_17d_mm: day.rain_sum_17d_mm,
    rain_peak_17d_in_prior_14d_mm: day.rain_peak_17d_in_prior_14d_mm,
    rain_threshold_mm: day.rain_status.threshold_mm,
    rain_status: day.rain_status,
    reasons: day.reasons,
    advisory_heading_ar: day.advisory_heading_ar,
    advisory: day.advisory,
    eta: day.eta,
  };
}

function getReplayDay(dateIso: string): ReplayDayResponse {
  const found = realReplayFixture.days.find((day) => day.date === dateIso);
  if (!found) {
    throw new Error(`Replay fixture day ${dateIso} not found.`);
  }
  return found;
}

/**
 * TEST DATA ONLY — builds deterministic operational Home status fixtures derived from
 * real April 2026 replay responses (`data/tpw.db`) plus schema-valid edge cases.
 */
export function buildHomeStatusFixtures() {
  const checkNowActive = replayDayToStatus(getReplayDay('2026-04-05'));
  const checkNowExpired = replayDayToStatus(getReplayDay('2026-04-12'));
  const watch = replayDayToStatus(getReplayDay('2026-04-14'));
  const normal = replayDayToStatus(getReplayDay('2026-04-21'));

  const watchWithOldImage: StatusResponse = {
    ...watch,
    is_stale: true,
    latest_valid_scene_id: 'S2A_38SMB_20260404_0_L2A',
    latest_valid_acquired_at: '2026-04-04T07:51:05.608000Z',
    image_age_days: 10,
    plume_width_fraction: null,
    is_anomalous: false,
    is_wide: false,
    reasons: ['RAIN_FLAG_ACTIVE', 'IMAGE_STALE_DURING_WATCH'],
    advisory: {
      ...watch.advisory,
      reason_ar: `${watch.advisory.reason_ar} كما أن آخر صورة فضائية صالحة قديمة (قبل 10 أيام).`,
      last_valid_image_ar:
        'تاريخ آخر صورة فضائية صالحة: 2026-04-04 10:51 بتوقيت بغداد (قبل 10 أيام).',
    },
  };

  const normalRainUnavailable: StatusResponse = {
    ...normal,
    rain_data_available: false,
    rain_flag_active: false,
    rain_sum_17d_mm: null,
    rain_peak_17d_in_prior_14d_mm: null,
    rain_status: {
      ...normal.rain_status,
      is_active: false,
      data_available: false,
      data_unavailable_reason: 'RAIN_DATA_OUTDATED',
      rain_sum_17d_mm: null,
      peak_17d_in_prior_14d_mm: null,
      latest_rain_date: '2026-04-16',
      rain_age_days: 5,
    },
    reasons: ['RAIN_DATA_UNAVAILABLE', 'RAIN_DATA_OUTDATED', 'NORMAL_FRESH_IMAGE_NO_TRIGGER'],
  };

  return {
    checkNowActive,
    checkNowExpired,
    watch,
    normal,
    watchWithOldImage,
    normalRainUnavailable,
  };
}

/**
 * TEST DATA ONLY — synthetic April 2026 replay with one omitted day (`2026-04-15`)
 * and one `STALE` day (`2026-04-16`) to verify Q-06 / C-09 edge rendering.
 */
export function buildReplayStaleAndMissingFixture(): AprilReplayResponse {
  const firstDay = realReplayFixture.days[0];
  const staleDay: ReplayDayResponse = {
    ...firstDay,
    date: '2026-04-16',
    state: 'STALE',
    is_stale: true,
    is_new_valid_image: false,
    is_carried_state: true,
    day_observation_kind: 'stale_no_overpass',
    plume_width_fraction: null,
    eta: null,
    advisory: {
      ...firstDay.advisory,
      state: 'STALE',
      title_ar: 'بيانات قديمة — حالة النهر غير مؤكدة',
    },
  };

  return {
    ...realReplayFixture,
    days: realReplayFixture.days
      .filter((d) => d.date !== '2026-04-15' && d.date !== '2026-04-16')
      .concat(staleDay)
      .sort((a, b) => a.date.localeCompare(b.date)),
  };
}
