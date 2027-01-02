import type {
  ApiErrorResponse,
  AprilReplayResponse,
  EtaQuery,
  EtaResponse,
  HealthResponse,
  ObservationDetailResponse,
  ObservationsListResponse,
  ObservationsQuery,
  ObservationSummaryResponse,
  PreviewMetadataResponse,
  RainHistoryResponse,
  RainQuery,
  RiverGeometryResponse,
  StatusResponse,
} from './types';

const DEFAULT_NETWORK_ERROR_AR =
  'تعذّر الاتصال بخادم مرصد بقعة دجلة. لا تعتمد على غياب البيانات كدليل أمان، وافحص المياه ميدانياً عند الحاجة ثم أعد المحاولة.';

const DEFAULT_SERVER_ERROR_AR =
  'تعذّر جلب البيانات من الخادم حالياً. لا تعتمد على غياب البيانات كدليل أمان، وافحص المياه ميدانياً عند الحاجة ثم أعد المحاولة.';

export class ApiClientError extends Error {
  readonly status: number | null;
  readonly errorCode: string;
  readonly detail: string;
  readonly messageAr: string;
  readonly isNetworkError: boolean;

  constructor(params: {
    status: number | null;
    errorCode: string;
    detail: string;
    messageAr: string;
    isNetworkError?: boolean;
  }) {
    super(params.detail);
    this.name = 'ApiClientError';
    this.status = params.status;
    this.errorCode = params.errorCode;
    this.detail = params.detail;
    this.messageAr = params.messageAr;
    this.isNetworkError = params.isNetworkError ?? false;
  }
}

export interface ApiClientOptions {
  baseUrl?: string;
  fetchFn?: typeof fetch;
}

export function normalizeBaseUrl(rawBaseUrl?: string): string {
  const value = (rawBaseUrl ?? '').trim();
  return value.replace(/\/+$/, '');
}

export function getConfiguredApiBaseUrl(): string {
  return normalizeBaseUrl(import.meta.env.VITE_API_BASE_URL);
}

export function buildApiUrl(
  baseUrl: string,
  path: string,
  query?: Record<string, string | number | boolean | undefined>,
): string {
  const normalizedBase = normalizeBaseUrl(baseUrl);
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  const params = new URLSearchParams();

  if (query) {
    for (const [key, value] of Object.entries(query)) {
      if (value !== undefined && value !== '') {
        params.set(key, String(value));
      }
    }
  }

  const queryString = params.toString();
  return `${normalizedBase}${normalizedPath}${queryString ? `?${queryString}` : ''}`;
}

function isApiErrorPayload(value: unknown): value is ApiErrorResponse {
  if (typeof value !== 'object' || value === null) {
    return false;
  }
  const candidate = value as Record<string, unknown>;
  return (
    typeof candidate.error_code === 'string' &&
    typeof candidate.detail === 'string' &&
    typeof candidate.message_ar === 'string'
  );
}

async function parseErrorResponse(response: Response): Promise<ApiClientError> {
  try {
    const body: unknown = await response.json();
    if (isApiErrorPayload(body)) {
      return new ApiClientError({
        status: response.status,
        errorCode: body.error_code,
        detail: body.detail,
        messageAr: body.message_ar,
      });
    }
  } catch {
    // Response body is not JSON; fall back to safe Arabic message below.
  }

  return new ApiClientError({
    status: response.status,
    errorCode: `HTTP_${response.status}`,
    detail: `HTTP ${response.status} ${response.statusText}`.trim(),
    messageAr: DEFAULT_SERVER_ERROR_AR,
  });
}

/**
 * Deduplicate observation rows by `scene_id` while preserving order (`ADR-023`, Q-03).
 */
export function mergeObservationsDeduped(
  existing: readonly ObservationSummaryResponse[],
  incoming: readonly ObservationSummaryResponse[],
): ObservationSummaryResponse[] {
  const seen = new Set<string>();
  const merged: ObservationSummaryResponse[] = [];

  for (const item of existing) {
    if (!seen.has(item.scene_id)) {
      seen.add(item.scene_id);
      merged.push(item);
    }
  }
  for (const item of incoming) {
    if (!seen.has(item.scene_id)) {
      seen.add(item.scene_id);
      merged.push(item);
    }
  }
  return merged;
}

/**
 * Returns the inclusive `to` date (`YYYY-MM-DD`) of the oldest loaded scene (`ADR-023`, Q-03).
 * Using an inclusive `to` date paired with `mergeObservationsDeduped` prevents skipping
 * additional scenes that share the same UTC acquisition date.
 */
export function getNextInclusiveToDate(
  items: readonly ObservationSummaryResponse[],
): string | undefined {
  if (items.length === 0) {
    return undefined;
  }
  return items[items.length - 1]?.acquired_date;
}

export function createApiClient(options: ApiClientOptions = {}) {
  const baseUrl =
    options.baseUrl !== undefined
      ? normalizeBaseUrl(options.baseUrl)
      : getConfiguredApiBaseUrl();
  const fetchImpl = options.fetchFn ?? ((input: RequestInfo | URL, init?: RequestInit) => fetch(input, init));

  /**
   * Executes a strictly simple CORS-safelisted GET request with ZERO custom headers
   * (`ADR-018` allow_headers=[], `reports/frontend_audit.md` Q-04).
   */
  async function getJson<T>(
    path: string,
    query?: Record<string, string | number | boolean | undefined>,
    signal?: AbortSignal,
  ): Promise<T> {
    const url = buildApiUrl(baseUrl, path, query);
    let response: Response;

    try {
      const init: RequestInit = signal ? { method: 'GET', signal } : { method: 'GET' };
      response = await fetchImpl(url, init);
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') {
        throw error;
      }
      throw new ApiClientError({
        status: null,
        errorCode: 'NETWORK_ERROR',
        detail: error instanceof Error ? error.message : 'Network request failed.',
        messageAr: DEFAULT_NETWORK_ERROR_AR,
        isNetworkError: true,
      });
    }

    if (!response.ok) {
      throw await parseErrorResponse(response);
    }

    try {
      return (await response.json()) as T;
    } catch (error) {
      throw new ApiClientError({
        status: response.status,
        errorCode: 'INVALID_JSON',
        detail: error instanceof Error ? error.message : 'Failed to parse JSON response.',
        messageAr: DEFAULT_SERVER_ERROR_AR,
      });
    }
  }

  return {
    baseUrl,

    getHealth(signal?: AbortSignal): Promise<HealthResponse> {
      return getJson<HealthResponse>('/api/v1/health', undefined, signal);
    },

    getStatus(signal?: AbortSignal): Promise<StatusResponse> {
      return getJson<StatusResponse>('/api/v1/status', undefined, signal);
    },

    getObservations(
      params: ObservationsQuery = {},
      signal?: AbortSignal,
    ): Promise<ObservationsListResponse> {
      return getJson<ObservationsListResponse>(
        '/api/v1/observations',
        {
          from: params.from,
          to: params.to,
          limit: params.limit,
          valid: params.valid,
        },
        signal,
      );
    },

    getObservationDetail(
      sceneId: string,
      signal?: AbortSignal,
    ): Promise<ObservationDetailResponse> {
      return getJson<ObservationDetailResponse>(
        `/api/v1/observations/${encodeURIComponent(sceneId)}`,
        undefined,
        signal,
      );
    },

    getPreviewMetadata(
      sceneId: string,
      signal?: AbortSignal,
    ): Promise<PreviewMetadataResponse> {
      return getJson<PreviewMetadataResponse>(
        `/api/v1/observations/${encodeURIComponent(sceneId)}/preview`,
        { format: 'json' },
        signal,
      );
    },

    getPreviewImageUrl(sceneId: string, retryAttempt?: number): string {
      return buildApiUrl(
        baseUrl,
        `/api/v1/observations/${encodeURIComponent(sceneId)}/preview`,
        retryAttempt !== undefined && retryAttempt > 0 ? { retry: retryAttempt } : undefined,
      );
    },

    getRiverGeometry(signal?: AbortSignal): Promise<RiverGeometryResponse> {
      return getJson<RiverGeometryResponse>('/api/v1/geometry/river', undefined, signal);
    },

    getRainHistory(
      params: RainQuery = {},
      signal?: AbortSignal,
    ): Promise<RainHistoryResponse> {
      return getJson<RainHistoryResponse>(
        '/api/v1/rain',
        {
          from: params.from,
          to: params.to,
        },
        signal,
      );
    },

    getAprilReplay(signal?: AbortSignal): Promise<AprilReplayResponse> {
      return getJson<AprilReplayResponse>('/api/v1/replay/april-2026', undefined, signal);
    },

    getEta(params: EtaQuery = {}, signal?: AbortSignal): Promise<EtaResponse> {
      return getJson<EtaResponse>(
        '/api/v1/eta',
        {
          reference_utc: params.referenceUtc,
          as_of_date: params.asOfDate,
        },
        signal,
      );
    },
  };
}

export const apiClient = createApiClient();
