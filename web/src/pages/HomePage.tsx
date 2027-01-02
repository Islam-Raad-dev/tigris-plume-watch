import { apiClient } from '../api/client';
import { ErrorPanel, LoadingPanel } from '../components/ApiStatePanels';
import { HomeArrivalWindows } from '../components/HomeArrivalWindows';
import { HomeStatusColumn } from '../components/HomeStatusColumn';
import { Icon } from '../components/Icon';
import { useApiResource } from '../hooks/useApiResource';
import { useOnlineStatus } from '../hooks/useOnlineStatus';
import { formatIsoDate } from '../utils/format';

export function HomePage() {
  const isOnline = useOnlineStatus();
  const { status, data, error, isSlowWake, fetchedAt, retry } = useApiResource(
    (signal) => apiClient.getStatus(signal),
    [],
  );

  const sceneDateLabel =
    data?.latest_valid_acquired_at ? formatIsoDate(data.latest_valid_acquired_at) : null;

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

      <section aria-label="الخريطة الفضائية" className="home-map-col">
        <div className="map-placeholder-box">
          <span className="map-placeholder-icon" aria-hidden="true">
            <Icon name="satellite" size={24} />
          </span>
          <h2 className="section-heading">منطقة الخريطة الفضائية</h2>
          <p className="muted-text">
            التقاء نهر ديالى بنهر دجلة — تُضاف الخريطة التفاعلية لصور Sentinel-2 بدقة{' '}
            <bdi className="ltr-inline" dir="ltr">
              10 m
            </bdi>{' '}
            في المهمة{' '}
            <bdi className="ltr-inline" dir="ltr">
              F2.3
            </bdi>
            .
          </p>
          {sceneDateLabel ? (
            <p className="muted-text">
              أحدث مشهد صالح في السجل:{' '}
              <bdi className="ltr-inline" dir="ltr">
                {sceneDateLabel}
              </bdi>
            </p>
          ) : null}
        </div>
      </section>
    </div>
  );
}
