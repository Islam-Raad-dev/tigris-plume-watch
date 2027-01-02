import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { getRealReplayDay, realApiFixtures, TEST_DATA_NOTICE } from '../test/fixtures/apiFixtures';

interface OpenApiSchemaDoc {
  openapi: string;
  paths: Record<string, Record<string, unknown>>;
  components: {
    schemas: Record<string, { required?: string[] }>;
  };
}

const openApiDoc = JSON.parse(
  readFileSync(resolve(process.cwd(), '../docs/openapi.json'), 'utf8'),
) as OpenApiSchemaDoc;

const generatedTypesSource = readFileSync(
  resolve(process.cwd(), 'src/api/openapi.generated.ts'),
  'utf8',
);

function expectRequiredKeys(schemaName: string, payload: Record<string, unknown>) {
  const schema = openApiDoc.components.schemas[schemaName];
  expect(schema, `Schema ${schemaName} must exist in docs/openapi.json`).toBeDefined();
  for (const field of schema.required ?? []) {
    expect(payload, `Fixture for ${schemaName} missing required field '${field}'`).toHaveProperty(
      field,
    );
  }
}

describe('OpenAPI contract parity and real local API fixtures', () => {
  it('clearly marks fixture data as TEST DATA copied from real local API responses', () => {
    expect(TEST_DATA_NOTICE).toContain('TEST DATA ONLY');
    expect(TEST_DATA_NOTICE).toContain('data/tpw.db');
  });

  it('includes all 9 backend /api/v1 paths and all 22 component schemas in openapi.generated.ts', () => {
    const paths = Object.keys(openApiDoc.paths);
    expect(paths).toHaveLength(9);
    for (const path of paths) {
      expect(generatedTypesSource).toContain(`"${path}"`);
    }

    const schemaNames = Object.keys(openApiDoc.components.schemas);
    expect(schemaNames).toHaveLength(22);
    for (const schemaName of schemaNames) {
      expect(generatedTypesSource).toContain(`${schemaName}:`);
    }
  });

  it('matches every real local fixture against its OpenAPI required fields and domain invariants', () => {
    expectRequiredKeys('HealthResponse', realApiFixtures.health as unknown as Record<string, unknown>);
    expectRequiredKeys(
      'StatusResponse',
      realApiFixtures.statusLiveStale as unknown as Record<string, unknown>,
    );
    expectRequiredKeys(
      'ObservationsListResponse',
      realApiFixtures.observationsRecent as unknown as Record<string, unknown>,
    );
    expectRequiredKeys(
      'ObservationDetailResponse',
      realApiFixtures.observationDetailApr05 as unknown as Record<string, unknown>,
    );
    expectRequiredKeys(
      'PreviewMetadataResponse',
      realApiFixtures.previewMetaApr05 as unknown as Record<string, unknown>,
    );
    expectRequiredKeys(
      'RiverGeometryResponse',
      realApiFixtures.riverGeometry as unknown as Record<string, unknown>,
    );
    expectRequiredKeys(
      'RainHistoryResponse',
      realApiFixtures.rainLiveDefault as unknown as Record<string, unknown>,
    );
    expectRequiredKeys(
      'AprilReplayResponse',
      realApiFixtures.replayApril2026 as unknown as Record<string, unknown>,
    );
    expectRequiredKeys('EtaResponse', realApiFixtures.etaHoursOnly as unknown as Record<string, unknown>);
    expectRequiredKeys(
      'ApiErrorResponse',
      realApiFixtures.error404NotFound as unknown as Record<string, unknown>,
    );
    expectRequiredKeys(
      'ApiErrorResponse',
      realApiFixtures.error422InvalidRange as unknown as Record<string, unknown>,
    );

    // Core safety & product invariants verified on real backend payloads
    expect(realApiFixtures.statusLiveStale.is_safe_claim).toBe(false);
    expect(realApiFixtures.statusLiveStale.advisory_heading_ar).toBe('الإرشاد الموجه للمربي');
    expect(realApiFixtures.riverGeometry.plume_outline_included).toBe(false);
    expect(realApiFixtures.replayApril2026.strictly_causal).toBe(true);
    expect(realApiFixtures.replayApril2026.total_days).toBe(30);
    expect(realApiFixtures.etaHoursOnly.is_approximate).toBe(true);
    expect(realApiFixtures.etaHoursOnly.is_calibrated).toBe(false);
    expect(realApiFixtures.etaHoursOnly.stations.every((s) => s.estimated_arrival_start_baghdad === null)).toBe(
      true,
    );

    // Verify all 4 states exist across real local API responses
    const checkNowDay = getRealReplayDay('2026-04-05');
    const watchDay = getRealReplayDay('2026-04-14');
    const normalDay = getRealReplayDay('2026-04-21');
    expect(checkNowDay.state).toBe('CHECK_NOW');
    expect(watchDay.state).toBe('WATCH');
    expect(normalDay.state).toBe('NORMAL');
    expect(normalDay.non_safety_note_ar).toBe('هذا لا يعني أن الماء آمن.');
    expect(realApiFixtures.statusLiveStale.state).toBe('STALE');
  });
});
