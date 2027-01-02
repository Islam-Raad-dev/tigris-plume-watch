import type { components } from './openapi.generated';

export type ApiSchemas = components['schemas'];

export type ApiErrorResponse = ApiSchemas['ApiErrorResponse'];
export type HealthResponse = ApiSchemas['HealthResponse'];
export type StatusResponse = ApiSchemas['StatusResponse'];
export type RiskState = StatusResponse['state'];
export type ArabicAdvisoryResponse = ApiSchemas['ArabicAdvisoryResponse'];
export type EtaResponse = ApiSchemas['EtaResponse'];
export type EtaStationResponse = ApiSchemas['EtaStationResponse'];
export type RainLocationResponse = ApiSchemas['RainLocationResponse'];
export type RainFlagStatusResponse = ApiSchemas['RainFlagStatusResponse'];
export type RainDayItem = ApiSchemas['RainDayItem'];
export type RainHistoryResponse = ApiSchemas['RainHistoryResponse'];
export type ObservationSummaryResponse = ApiSchemas['ObservationSummaryResponse'];
export type ObservationsListResponse = ApiSchemas['ObservationsListResponse'];
export type ObservationDetailResponse = ApiSchemas['ObservationDetailResponse'];
export type PreviewMetadataResponse = ApiSchemas['PreviewMetadataResponse'];
export type ReplaySameDaySceneResponse = ApiSchemas['ReplaySameDaySceneResponse'];
export type ReplayDayResponse = ApiSchemas['ReplayDayResponse'];
export type AprilReplayResponse = ApiSchemas['AprilReplayResponse'];
export type GeoJsonPolygonGeometry = ApiSchemas['GeoJsonPolygonGeometry'];
export type GeoJsonFeature = ApiSchemas['GeoJsonFeature'];
export type RiverGeometryResponse = ApiSchemas['RiverGeometryResponse'];

export interface ObservationsQuery {
  from?: string;
  to?: string;
  limit?: number;
  valid?: boolean;
}

export interface RainQuery {
  from?: string;
  to?: string;
}

export interface EtaQuery {
  referenceUtc?: string;
  asOfDate?: string;
}
