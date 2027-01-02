import { apiClient } from '../api/client';
import { ErrorPanel, LoadingPanel } from '../components/ApiStatePanels';
import { Icon } from '../components/Icon';
import { useApiResource } from '../hooks/useApiResource';
import { formatHoursRange } from '../utils/format';

/**
 * Travel Time reference screen (`F3.4`, `FE-13`, `ADR-015 #5`, `FRONTEND_PRD.md` §4):
 * - Requests `GET /api/v1/eta` with zero query parameters (hours-only mode).
 * - Displays approximate, uncalibrated travel-time ranges in HOURS ONLY from Al-Suwaira to Kut.
 * - NEVER renders arrival calendar dates or clock timestamps on this page.
 */
export function EtaPage() {
  const etaResource = useApiResource((signal) => apiClient.getEta({}, signal), []);

  return (
    <div className="reading-page">
      <div className="reading-container">
        <header className="page-header">
          <h1 className="page-title">زمن الوصول</h1>
          <p className="page-subtitle">
            الساعات التقديرية لوصول التدفق من نقطة التقاء نهر ديالى بنهر دجلة بين الصويرة والكوت
            (بالساعات فقط).
          </p>
        </header>

        {etaResource.status === 'loading' ? (
          <LoadingPanel
            label="جارٍ تحميل جدول الساعات التقديرية..."
            isSlowWake={etaResource.isSlowWake}
            onRetry={etaResource.retry}
          />
        ) : etaResource.status === 'error' && etaResource.error ? (
          <ErrorPanel
            title="تعذّر تحميل بيانات زمن الوصول"
            error={etaResource.error}
            onRetry={etaResource.retry}
          />
        ) : etaResource.data ? (
          <>
            <section className="callout-box" aria-labelledby="eta-disclaimer-heading">
              <div className="callout-box__header">
                <Icon name="info" size={20} />
                <h2 id="eta-disclaimer-heading" className="callout-box__title">
                  تقديرات تقريبية غير معايرة ميدانياً
                </h2>
              </div>
              <p className="callout-box__body">{etaResource.data.disclaimer_ar}</p>
              <p className="callout-box__body">
                توضح القيم أدناه نطاق الساعات التقديري فقط دون تواريخ أو أوقات وصول محددة، ولا تعني
                أن البقعة متجهة بالضرورة إلى موقع محدد.
              </p>
            </section>

            <section className="evidence-section" aria-labelledby="eta-table-heading">
              <h2 id="eta-table-heading" className="section-heading">
                المدد التقديرية من نقطة الالتقاء
              </h2>

              {etaResource.data.stations.length === 0 ? (
                <p className="muted-text">لا تتوفر محطات مسجّلة في استجابة الخادم حالياً.</p>
              ) : (
                <div className="table-scroll table-scroll--bordered">
                  <table className="data-table eta-table">
                    <thead>
                      <tr>
                        <th scope="col">الموقع</th>
                        <th scope="col">الزمن التقديري (ساعة، تقريبي غير معاير ميدانياً)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {etaResource.data.stations.map((station) => (
                        <tr key={station.station_en}>
                          <th scope="row" className="eta-table__station">
                            {station.station_ar}
                          </th>
                          <td className="eta-table__hours tabular-nums">
                            <bdi className="ltr-inline" dir="ltr">
                              {formatHoursRange(station.min_hours, station.max_hours)}
                            </bdi>{' '}
                            ساعة
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </>
        ) : null}
      </div>
    </div>
  );
}
