import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiClientError } from '../api/client';

export const DEFAULT_SLOW_WAKE_MS = 4000;

export type ResourceStatus = 'loading' | 'success' | 'error';

export interface ApiResourceState<T> {
  status: ResourceStatus;
  data: T | null;
  error: ApiClientError | null;
  isSlowWake: boolean;
  fetchedAt: Date | null;
  retry: () => void;
}

export interface UseApiResourceOptions {
  slowWakeMs?: number;
  enabled?: boolean;
}

function toApiClientError(err: unknown): ApiClientError {
  if (err instanceof ApiClientError) {
    return err;
  }
  return new ApiClientError({
    status: null,
    errorCode: 'UNEXPECTED_ERROR',
    detail: err instanceof Error ? err.message : 'Unexpected error while loading data.',
    messageAr:
      'حدث خطأ غير متوقع أثناء جلب البيانات. لا تعتمد على غياب البيانات كدليل أمان، وافحص المياه ميدانياً عند الحاجة ثم أعد المحاولة.',
  });
}

/**
 * Fetches an API resource with loading, Render Free slow-wake detection, error handling,
 * retry, and abort cleanup. Never falls back to NORMAL or synthetic monitoring data.
 */
export function useApiResource<T>(
  fetcher: (signal: AbortSignal) => Promise<T>,
  deps: readonly unknown[] = [],
  options: UseApiResourceOptions = {},
): ApiResourceState<T> {
  const { slowWakeMs = DEFAULT_SLOW_WAKE_MS, enabled = true } = options;
  const [attempt, setAttempt] = useState(0);
  const [status, setStatus] = useState<ResourceStatus>('loading');
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiClientError | null>(null);
  const [isSlowWake, setIsSlowWake] = useState(false);
  const [fetchedAt, setFetchedAt] = useState<Date | null>(null);

  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;

  const retry = useCallback(() => {
    setAttempt((count) => count + 1);
  }, []);

  useEffect(() => {
    if (!enabled) {
      return;
    }

    const controller = new AbortController();
    let isActive = true;

    setStatus('loading');
    setError(null);
    setIsSlowWake(false);

    const slowTimer = window.setTimeout(() => {
      if (isActive) {
        setIsSlowWake(true);
      }
    }, slowWakeMs);

    fetcherRef
      .current(controller.signal)
      .then((result) => {
        if (!isActive) {
          return;
        }
        window.clearTimeout(slowTimer);
        setData(result);
        setError(null);
        setIsSlowWake(false);
        setFetchedAt(new Date());
        setStatus('success');
      })
      .catch((err: unknown) => {
        if (!isActive) {
          return;
        }
        if (err instanceof DOMException && err.name === 'AbortError') {
          return;
        }
        window.clearTimeout(slowTimer);
        setData(null);
        setError(toApiClientError(err));
        setIsSlowWake(false);
        setStatus('error');
      });

    return () => {
      isActive = false;
      window.clearTimeout(slowTimer);
      controller.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [attempt, enabled, slowWakeMs, ...deps]);

  return {
    status,
    data,
    error,
    isSlowWake,
    fetchedAt,
    retry,
  };
}
