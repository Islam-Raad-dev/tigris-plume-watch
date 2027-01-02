import { lazy, Suspense } from 'react';
import { apiClient } from '../api/client';
import { ErrorPanel, LoadingPanel } from '../components/ApiStatePanels';
import { HomeArrivalWindows } from '../components/HomeArrivalWindows';
import { HomeStatusColumn } from '../components/HomeStatusColumn';
import { useApiResource } from '../hooks/useApiResource';
import { useOnlineStatus } from '../hooks/useOnlineStatus';

const LazyRiverMap = lazy(() =>
  import('../components/RiverMap').then((m) => ({ default: m.RiverMap })),
);

export function HomePage() {
  const isOnline = useOnlineStatus();
  const { status, data, error, isSlowWake, fetchedAt, retry } = useApiResource(
    (signal) => apiClient.getStatus(signal),
    [],
  );

  return (
    <div className="home-layout">
      <section aria-label="حالة النهر والقياسات" className="home-status-col">
        {status === 'loading' ? (
          <div className="home-status-stack">
            <h1 className="sr-only">الحالة الحالية للنهر</h1>
            <LoadingPanel
              label="جارٍ تحميل الحالة الحالية للنهر..."
              isSlowWake={isSlowWake}
              onRetry={retry}
            />
          </div>
        ) : null}

        {status === 'error' && error ? (
          <div className="home-status-stack">
            <h1 className="sr-only">تعذّر تحميل حالة النهر</h1>
            <ErrorPanel title="تعذّر تحميل حالة النهر" error={error} onRetry={retry} />
          </div>
        ) : null}

        {status === 'success' && data ? (
          <HomeStatusColumn
            status={data}
            isOnline={isOnline}
            fetchedAt={fetchedAt}
            arrivalWindowsSlot={<HomeArrivalWindows status={data} />}
          />
        ) : null}
      </section>

      <Suspense
        fallback={
          <section aria-label="الخريطة الفضائية" className="home-map-col">
            <LoadingPanel label="جارٍ تهيئة الخريطة الفضائية..." />
          </section>
        }
      >
        <LazyRiverMap
          sceneId={status === 'success' ? (data?.latest_valid_scene_id ?? null) : null}
          sceneAcquiredAt={status === 'success' ? (data?.latest_valid_acquired_at ?? null) : null}
          statusLoading={status === 'loading'}
          statusError={status === 'error'}
          isStaleScene={status === 'success' ? Boolean(data?.is_stale) : false}
        />
      </Suspense>
    </div>
  );
}
