import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiClientError } from '../api/client';
import type { StatusResponse } from '../api/types';
import { ErrorPanel, LoadingPanel, OfflineBanner } from '../components/ApiStatePanels';
import { useApiResource } from '../hooks/useApiResource';
import { useOnlineStatus } from '../hooks/useOnlineStatus';
import { realApiFixtures } from '../test/fixtures/apiFixtures';

function StatusResourceHarness({
  fetcher,
  slowWakeMs = 4000,
}: {
  fetcher: (signal: AbortSignal) => Promise<StatusResponse>;
  slowWakeMs?: number;
}) {
  const { status, data, error, isSlowWake, retry } = useApiResource(fetcher, [], { slowWakeMs });

  if (status === 'loading') {
    return (
      <LoadingPanel
        label="جارٍ تحميل الحالة الحالية للنهر..."
        isSlowWake={isSlowWake}
        onRetry={retry}
      />
    );
  }

  if (status === 'error' && error) {
    return <ErrorPanel title="تعذّر تحميل حالة النهر" error={error} onRetry={retry} />;
  }

  return <div data-testid="loaded-state">{data?.state}</div>;
}

function OfflineHarness({ fetchedTime }: { fetchedTime?: string }) {
  const isOnline = useOnlineStatus();
  return <OfflineBanner isOnline={isOnline} lastFetchedBaghdad={fetchedTime} />;
}

describe('Loading, slow-wake, API error + retry, and offline banner states (FE-01/FE-02/FE-11)', () => {
  afterEach(() => {
    vi.useRealTimers();
    Object.defineProperty(window.navigator, 'onLine', {
      configurable: true,
      value: true,
    });
  });

  it('never displays NORMAL during loading and reveals slow-wake notice after timeout', () => {
    vi.useFakeTimers();

    const neverResolving = () => new Promise<StatusResponse>(() => {});
    render(<StatusResourceHarness fetcher={neverResolving} slowWakeMs={4000} />);

    const statusRegion = screen.getByRole('status');
    expect(statusRegion).toHaveAttribute('aria-busy', 'true');
    expect(statusRegion).toHaveTextContent('جارٍ تحميل الحالة الحالية للنهر...');
    expect(screen.queryByText(/وضع اعتيادي/)).not.toBeInTheDocument();
    expect(screen.queryByText('NORMAL')).not.toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(4000);
    });

    expect(screen.getByText(/الاستضافة المجانية تدخل وضع السكون/)).toBeInTheDocument();
    expect(screen.getByText(/لا يعني تأخر التحميل أن وضع النهر اعتيادي/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'إعادة المحاولة الآن' })).toBeInTheDocument();
  });

  it('shows Arabic error alert with manual field-check reminder and recovers on retry', async () => {
    const user = userEvent.setup();
    let callCount = 0;

    const flakyFetcher = async (): Promise<StatusResponse> => {
      callCount += 1;
      if (callCount === 1) {
        throw new ApiClientError({
          status: 503,
          errorCode: 'SERVICE_UNAVAILABLE',
          detail: 'Backend waking up',
          messageAr: 'تعذّر الاتصال بالخادم مؤقتاً.',
        });
      }
      return realApiFixtures.statusLiveStale;
    };

    render(<StatusResourceHarness fetcher={flakyFetcher} />);

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('تعذّر تحميل حالة النهر');
    expect(alert).toHaveTextContent('تعذّر الاتصال بالخادم مؤقتاً.');
    expect(alert).toHaveTextContent('افحص المياه ميدانياً بنفسك');
    expect(screen.queryByText(/وضع اعتيادي/)).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'إعادة المحاولة' }));

    await waitFor(() => {
      expect(screen.getByTestId('loaded-state')).toHaveTextContent('STALE');
    });
    expect(callCount).toBe(2);
  });

  it('shows and hides OfflineBanner on browser offline/online events with cached timestamp note', () => {
    Object.defineProperty(window.navigator, 'onLine', {
      configurable: true,
      value: true,
    });

    render(<OfflineHarness fetchedTime="2027-01-02 03:45" />);
    expect(screen.queryByRole('status')).not.toBeInTheDocument();

    act(() => {
      Object.defineProperty(window.navigator, 'onLine', {
        configurable: true,
        value: false,
      });
      window.dispatchEvent(new Event('offline'));
    });

    const banner = screen.getByRole('status');
    expect(banner).toHaveTextContent('أنت غير متصل بالإنترنت حالياً');
    expect(banner).toHaveTextContent('لا تعكس الحالة الحية للنهر');
    expect(banner).toHaveTextContent('2027-01-02 03:45');

    act(() => {
      Object.defineProperty(window.navigator, 'onLine', {
        configurable: true,
        value: true,
      });
      window.dispatchEvent(new Event('online'));
    });

    expect(screen.queryByRole('status')).not.toBeInTheDocument();
  });
});
