import { describe, expect, it, vi } from 'vitest';
import {
  ApiClientError,
  buildApiUrl,
  createApiClient,
  getNextInclusiveToDate,
  mergeObservationsDeduped,
  normalizeBaseUrl,
} from '../api/client';
import { realApiFixtures } from '../test/fixtures/apiFixtures';

function makeJsonResponse(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('Typed API client contract (Q-04 zero custom headers & Q-03 inclusive pagination)', () => {
  it('normalizes API base URLs cleanly', () => {
    expect(normalizeBaseUrl(undefined)).toBe('');
    expect(normalizeBaseUrl('  ')).toBe('');
    expect(normalizeBaseUrl('http://127.0.0.1:8000///')).toBe('http://127.0.0.1:8000');
    expect(buildApiUrl('http://127.0.0.1:8000/', '/api/v1/rain', { from: '2026-04-01', to: undefined })).toBe(
      'http://127.0.0.1:8000/api/v1/rain?from=2026-04-01',
    );
  });

  it('calls all 9 endpoints as simple GET requests with ZERO custom request headers (Q-04)', async () => {
    const calls: Array<{ url: string; init?: RequestInit }> = [];
    const responsesByUrl = new Map<string, unknown>([
      ['http://127.0.0.1:8000/api/v1/health', realApiFixtures.health],
      ['http://127.0.0.1:8000/api/v1/status', realApiFixtures.statusLiveStale],
      [
        'http://127.0.0.1:8000/api/v1/observations?from=2026-04-01&to=2026-04-30&limit=5&valid=false',
        realApiFixtures.observationsRejected,
      ],
      [
        'http://127.0.0.1:8000/api/v1/observations/S2C_38SMB_20260405_0_L2A',
        realApiFixtures.observationDetailApr05,
      ],
      [
        'http://127.0.0.1:8000/api/v1/observations/S2C_38SMB_20260405_0_L2A/preview?format=json',
        realApiFixtures.previewMetaApr05,
      ],
      ['http://127.0.0.1:8000/api/v1/geometry/river', realApiFixtures.riverGeometry],
      [
        'http://127.0.0.1:8000/api/v1/rain?from=2026-04-01&to=2026-04-10',
        realApiFixtures.rainAprilSlice,
      ],
      ['http://127.0.0.1:8000/api/v1/replay/april-2026', realApiFixtures.replayApril2026],
      ['http://127.0.0.1:8000/api/v1/eta', realApiFixtures.etaHoursOnly],
    ]);

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      calls.push({ url, init });
      const payload = responsesByUrl.get(url);
      if (!payload) {
        return makeJsonResponse(realApiFixtures.error404NotFound, 404);
      }
      return makeJsonResponse(payload, 200);
    });

    const client = createApiClient({
      baseUrl: 'http://127.0.0.1:8000/',
      fetchFn: fetchMock,
    });

    expect((await client.getHealth()).database_ok).toBe(true);
    expect((await client.getStatus()).state).toBe('STALE');
    expect(
      (await client.getObservations({ from: '2026-04-01', to: '2026-04-30', limit: 5, valid: false }))
        .items.length,
    ).toBeGreaterThan(0);
    expect((await client.getObservationDetail('S2C_38SMB_20260405_0_L2A')).scene_id).toBe(
      'S2C_38SMB_20260405_0_L2A',
    );
    expect((await client.getPreviewMetadata('S2C_38SMB_20260405_0_L2A')).resolution_m).toBe(10);
    expect(client.getPreviewImageUrl('S2C_38SMB_20260405_0_L2A')).toBe(
      'http://127.0.0.1:8000/api/v1/observations/S2C_38SMB_20260405_0_L2A/preview',
    );
    expect(client.getPreviewImageUrl('S2C_38SMB_20260405_0_L2A', 0)).toBe(
      'http://127.0.0.1:8000/api/v1/observations/S2C_38SMB_20260405_0_L2A/preview',
    );
    expect(client.getPreviewImageUrl('S2C_38SMB_20260405_0_L2A', 2)).toBe(
      'http://127.0.0.1:8000/api/v1/observations/S2C_38SMB_20260405_0_L2A/preview?retry=2',
    );
    expect((await client.getRiverGeometry()).plume_outline_included).toBe(false);
    expect((await client.getRainHistory({ from: '2026-04-01', to: '2026-04-10' })).days.length).toBe(
      10,
    );
    expect((await client.getAprilReplay()).total_days).toBe(30);
    expect((await client.getEta()).stations).toHaveLength(5);

    expect(calls).toHaveLength(9);
    for (const call of calls) {
      expect(call.init?.method).toBe('GET');
      expect(call.init?.headers).toBeUndefined();
    }
  });

  it('parses structured backend 404/422 ApiErrorResponse and network failures into ApiClientError', async () => {
    const client404 = createApiClient({
      baseUrl: '',
      fetchFn: async () => makeJsonResponse(realApiFixtures.error404NotFound, 404),
    });

    await expect(client404.getObservationDetail('NONEXISTENT_SCENE')).rejects.toMatchObject({
      name: 'ApiClientError',
      status: 404,
      errorCode: 'OBSERVATION_NOT_FOUND',
      messageAr: realApiFixtures.error404NotFound.message_ar,
      isNetworkError: false,
    });

    const client422 = createApiClient({
      baseUrl: '',
      fetchFn: async () => makeJsonResponse(realApiFixtures.error422InvalidRange, 422),
    });

    await expect(
      client422.getObservations({ from: '2026-04-10', to: '2026-04-01' }),
    ).rejects.toMatchObject({
      status: 422,
      errorCode: 'INVALID_DATE_RANGE',
      messageAr: realApiFixtures.error422InvalidRange.message_ar,
    });

    const clientOffline = createApiClient({
      baseUrl: '',
      fetchFn: async () => {
        throw new TypeError('Failed to fetch');
      },
    });

    try {
      await clientOffline.getStatus();
      expect.unreachable('Expected network failure to throw ApiClientError');
    } catch (error) {
      expect(error).toBeInstanceOf(ApiClientError);
      const apiErr = error as ApiClientError;
      expect(apiErr.status).toBeNull();
      expect(apiErr.errorCode).toBe('NETWORK_ERROR');
      expect(apiErr.isNetworkError).toBe(true);
      expect(apiErr.messageAr).toContain('لا تعتمد على غياب البيانات كدليل أمان');
    }
  });

  it('paginates observations with inclusive `to` date and deduplicates by scene_id (ADR-023 Q-03)', () => {
    const page1 = realApiFixtures.observationsRecent.items.slice(0, 3);
    const nextTo = getNextInclusiveToDate(page1);
    expect(nextTo).toBe(page1[2].acquired_date);

    // Simulate overlapping boundary scene + a second scene sharing the same UTC acquired_date
    const sameDateSibling = {
      ...page1[2],
      scene_id: `${page1[2].scene_id}_SECOND_PASS`,
    };
    const page2 = [page1[2], sameDateSibling, realApiFixtures.observationsRecent.items[3]];

    const merged = mergeObservationsDeduped(page1, page2);
    expect(merged.map((item) => item.scene_id)).toEqual([
      page1[0].scene_id,
      page1[1].scene_id,
      page1[2].scene_id,
      sameDateSibling.scene_id,
      realApiFixtures.observationsRecent.items[3].scene_id,
    ]);
    expect(getNextInclusiveToDate([])).toBeUndefined();
  });
});
