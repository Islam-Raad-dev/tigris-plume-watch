import { apiClient } from '../api/client';
import { AdvisoryBlock } from '../components/AdvisoryBlock';
import { ErrorPanel, LoadingPanel } from '../components/ApiStatePanels';
import { Icon } from '../components/Icon';
import { SceneDateAge } from '../components/SceneDateAge';
import { StateBadge } from '../components/StateBadge';
import { useApiResource } from '../hooks/useApiResource';
import { formatIsoDate, formatPercent, formatRainMm } from '../utils/format';

export function HomePage() {
  const { status, data, error, isSlowWake, retry } = useApiResource(
    (signal) => apiClient.getStatus(signal),
    [],
  );

  const sceneDateLabel =
    data?.latest_valid_acquired_at ? formatIsoDate(data.latest_valid_acquired_at) : null;

  return (
    <div className="home-layout">
      <section aria-label="حالة النهر والقياسات" className="home-status-col">
        <div className="home-status-stack">
          {status === 'loading' ? (
            <>
              <h1 className="sr-only">الحالة الحالية للنهر</h1>
              <LoadingPanel
                label="جارٍ تحميل الحالة الحالية للنهر..."
                isSlowWake={isSlowWake}
                onRetry={retry}
              />
            </>
          ) : null}

          {status === 'error' && error ? (
            <>
              <h1 className="sr-only">تعذّر تحميل حالة النهر</h1>
              <ErrorPanel title="تعذّر تحميل حالة النهر" error={error} onRetry={retry} />
            </>
          ) : null}

          {status === 'success' && data ? (
            <>
              <StateBadge state={data.state} variant="prominent" headingLevel="h1" />

              <ul className="meta-list">
                <li className="meta-list__item">
                  <SceneDateAge
                    acquiredAt={data.latest_valid_acquired_at}
                    ageDays={data.image_age_days}
                    isStale={data.is_stale}
                  />
                </li>
                <li className="meta-list__item">
                  <span className="meta-list__label">عرض البقعة الداكنة (نسبة من عرض النهر)</span>
                  <span className="meta-list__value tabular-nums">
                    {formatPercent(data.plume_width_fraction)}
                  </span>
                </li>
                <li className="meta-list__item">
                  <span className="meta-list__label">أعلى مجموع أمطار حمرين (17 يوماً)</span>
                  <span className="meta-list__value tabular-nums">
                    {data.rain_data_available || data.rain_flag_active
                      ? formatRainMm(data.rain_peak_17d_in_prior_14d_mm)
                      : 'غير متوفرة'}
                  </span>
                </li>
                <li className="meta-list__item">
                  <span className="meta-list__label">تاريخ التقييم التشغيلي</span>
                  <span className="meta-list__value">
                    <bdi className="ltr-inline" dir="ltr">
                      {formatIsoDate(data.as_of_date)}
                    </bdi>
                  </span>
                </li>
              </ul>

              <AdvisoryBlock
                headingAr={data.advisory_heading_ar}
                advisory={data.advisory}
                nonSafetyNoteAr={data.non_safety_note_ar}
              />
            </>
          ) : null}
        </div>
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
            في المرحلة{' '}
            <bdi className="ltr-inline" dir="ltr">
              F2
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
