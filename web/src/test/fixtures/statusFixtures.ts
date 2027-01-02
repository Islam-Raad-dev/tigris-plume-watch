/**
 * TEST DATA ONLY — StatusResponse test scenarios for Phase F2 unit tests.
 *
 * Provenance:
 * - `statusLiveStale`: verbatim real local `/api/v1/status` response from `data/tpw.db`.
 * - `statusCheckNowActive`, `statusCheckNowExpired`, `statusWatch`, `statusNormal`:
 *   adapted directly from verbatim real `/api/v1/replay/april-2026` days (`2026-04-05`,
 *   `2026-04-12`, `2026-04-14`, `2026-04-21`) captured from `data/tpw.db`, keeping all
 *   backend numbers, reasons, ETA windows, and Arabic advisories untouched.
 * - `statusWatchWithOldImage`, `statusNormalRainUnavailable`,
 *   `statusWatchStickyRainUnavailable`, `statusStaleNoValidImageEver`:
 *   SYNTHETIC schema-valid edge-case test scenarios matching backend `state_machine.py`
 *   and `advisory.py` contracts (used to test states not simultaneously present in local DB).
 */
import type { ReplayDayResponse, StatusResponse } from '../../api/types';
import { getRealReplayDay, realApiFixtures } from './apiFixtures';

function replayDayToStatusFixture(day: ReplayDayResponse): StatusResponse {
  const attempted = day.same_day_scene;
  return {
    mode: 'live',
    as_of_date: day.date,
    last_updated_at: day.latest_valid_acquired_at,
    model_run_id: realApiFixtures.replayApril2026.model_run_id,
    state: day.state,
    is_safe_claim: false,
    non_safety_note_ar: day.non_safety_note_ar,
    is_stale: day.is_stale,
    rain_flag_active: day.rain_flag_active,
    rain_data_available: day.rain_data_available,
    rain_gated_mode: realApiFixtures.replayApril2026.rain_gated_mode,
    latest_valid_scene_id: day.latest_valid_scene_id,
    latest_valid_acquired_at: day.latest_valid_acquired_at,
    image_age_days: day.image_age_days,
    latest_attempted_scene_id: attempted ? attempted.scene_id : day.latest_valid_scene_id,
    latest_attempted_reject_reason: attempted && !attempted.valid ? attempted.reject_reason : null,
    latest_attempted_reject_reason_ar:
      attempted && !attempted.valid ? attempted.reject_reason_ar : null,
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

/** Verbatim real local `/api/v1/status` (`data/tpw.db` on 2027-01-02: STALE + rain unavailable). */
export const statusLiveStale: StatusResponse = realApiFixtures.statusLiveStale;

/** Real April 2026 day `2026-04-05`: CHECK_NOW with 5 non-expired arrival windows. */
export const statusCheckNowActive: StatusResponse = replayDayToStatusFixture(
  getRealReplayDay('2026-04-05'),
);

/** Real April 2026 day `2026-04-12`: CHECK_NOW with all arrival windows expired + rejected cloud pass. */
export const statusCheckNowExpired: StatusResponse = replayDayToStatusFixture(
  getRealReplayDay('2026-04-12'),
);

/** Real April 2026 day `2026-04-14`: WATCH (elevated Hamrin rainfall). */
export const statusWatch: StatusResponse = replayDayToStatusFixture(getRealReplayDay('2026-04-14'));

/** Real April 2026 day `2026-04-21`: NORMAL with mandatory non-safety note. */
export const statusNormal: StatusResponse = replayDayToStatusFixture(
  getRealReplayDay('2026-04-21'),
);

/** SYNTHETIC TEST SCENARIO: WATCH combined with old satellite image (`IMAGE_STALE_DURING_WATCH`). */
export const statusWatchWithOldImage: StatusResponse = {
  ...statusWatch,
  is_stale: true,
  latest_valid_scene_id: 'S2A_38SMB_20260404_0_L2A',
  latest_valid_acquired_at: '2026-04-04T08:00:40.000000Z',
  image_age_days: 10,
  plume_width_fraction: null,
  is_anomalous: false,
  is_wide: false,
  reasons: ['RAIN_FLAG_ACTIVE', 'IMAGE_STALE_DURING_WATCH'],
  advisory: {
    ...statusWatch.advisory,
    reason_ar:
      `${statusWatch.advisory.reason_ar} كما أن آخر صورة فضائية صالحة قديمة (قبل 10 أيام)، ` +
      'مما يمنع التحقق البصري الحديث من حالة النهر.',
    last_valid_image_ar: 'تاريخ آخر صورة فضائية صالحة: 2026-04-04 11:00 بتوقيت بغداد (قبل 10 أيام).',
  },
};

/** SYNTHETIC TEST SCENARIO: NORMAL with rain data unavailable (non-active, must never show 0.0 mm). */
export const statusNormalRainUnavailable: StatusResponse = {
  ...statusNormal,
  rain_data_available: false,
  rain_flag_active: false,
  rain_sum_17d_mm: null,
  rain_peak_17d_in_prior_14d_mm: null,
  rain_status: {
    ...statusNormal.rain_status,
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

/** SYNTHETIC TEST SCENARIO: WATCH with sticky-active rain flag while latest rain data is unavailable. */
export const statusWatchStickyRainUnavailable: StatusResponse = {
  ...statusWatch,
  rain_data_available: false,
  rain_flag_active: true,
  rain_status: {
    ...statusWatch.rain_status,
    is_active: true,
    data_available: false,
    data_unavailable_reason: 'RAIN_DATA_OUTDATED_AND_MISSING',
    latest_rain_date: '2026-04-10',
    rain_age_days: 4,
    missing_days_in_window: 5,
  },
  reasons: ['RAIN_DATA_UNAVAILABLE', 'RAIN_DATA_OUTDATED_AND_MISSING', 'RAIN_FLAG_ACTIVE'],
};

/** SYNTHETIC TEST SCENARIO: STALE when no valid image has ever been recorded (`NO_VALID_IMAGE_EVER`). */
export const statusStaleNoValidImageEver: StatusResponse = {
  ...statusLiveStale,
  latest_valid_scene_id: null,
  latest_valid_acquired_at: null,
  image_age_days: null,
  latest_attempted_scene_id: 'S2C_38SMB_20260412_0_L2A',
  latest_attempted_reject_reason: 'SKIP_CLOUD_SCL',
  latest_attempted_reject_reason_ar: 'غيوم تغطي ممر النهر',
  reasons: ['RAIN_DATA_UNAVAILABLE', 'NO_VALID_IMAGE_EVER', 'LATEST_SCENE_REJECTED:SKIP_CLOUD_SCL'],
  advisory: {
    ...statusLiveStale.advisory,
    last_valid_image_ar:
      'تاريخ آخر صورة فضائية صالحة: لا توجد صورة فضائية صالحة مسجّلة حتى الآن.',
  },
};
