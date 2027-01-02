/**
 * TEST DATA ONLY — COPIED VERBATIM FROM REAL LOCAL API RESPONSES (data/tpw.db).
 * See ./README.md and ./realApiResponses.json for provenance.
 */
import type {
  ApiErrorResponse,
  AprilReplayResponse,
  EtaResponse,
  HealthResponse,
  ObservationDetailResponse,
  ObservationsListResponse,
  PreviewMetadataResponse,
  RainHistoryResponse,
  ReplayDayResponse,
  RiverGeometryResponse,
  StatusResponse,
} from '../../api/types';
import rawCapture from './realApiResponses.json';

export const TEST_DATA_NOTICE: string = rawCapture._test_data_notice;

export const realApiFixtures = {
  health: rawCapture.responses.health as HealthResponse,
  statusLiveStale: rawCapture.responses.status_live_stale as StatusResponse,
  observationsRecent: rawCapture.responses.observations_recent as ObservationsListResponse,
  observationsRejected: rawCapture.responses.observations_rejected as ObservationsListResponse,
  observationDetailApr05: rawCapture.responses
    .observation_detail_apr05 as ObservationDetailResponse,
  previewMetaApr05: rawCapture.responses.preview_meta_apr05 as PreviewMetadataResponse,
  riverGeometry: rawCapture.responses.river_geometry as RiverGeometryResponse,
  rainLiveDefault: rawCapture.responses.rain_live_default as RainHistoryResponse,
  rainAprilSlice: rawCapture.responses.rain_april_slice as RainHistoryResponse,
  replayApril2026: rawCapture.responses.replay_april_2026 as AprilReplayResponse,
  etaHoursOnly: rawCapture.responses.eta_hours_only as EtaResponse,
  error404NotFound: rawCapture.responses.error_404_not_found as ApiErrorResponse,
  error422InvalidRange: rawCapture.responses.error_422_invalid_range as ApiErrorResponse,
} as const;

export function getRealReplayDay(dateIso: string): ReplayDayResponse {
  const found = realApiFixtures.replayApril2026.days.find((day) => day.date === dateIso);
  if (!found) {
    throw new Error(`Real April 2026 fixture day '${dateIso}' not found.`);
  }
  return found;
}
