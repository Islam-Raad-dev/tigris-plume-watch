import type { StatusResponse } from '../api/types';
import {
  formatBaghdadArrivalTimestamp,
  resolveHomeArrivalWindows,
} from '../utils/arrivalWindows';
import { formatHoursRange } from '../utils/format';
import { Icon } from './Icon';

interface HomeArrivalWindowsProps {
  status: StatusResponse;
}

/**
 * Downstream arrival windows block on Home (`F2.2`, `FE-13`, `FRONTEND_PRD.md` §5):
 * renders strictly in `CHECK_NOW`, listing only non-expired stations, and hiding the
 * table with an explicit non-safety notice once all windows have expired.
 */
export function HomeArrivalWindows({ status }: HomeArrivalWindowsProps) {
  const view = resolveHomeArrivalWindows(status);

  if (view.kind === 'hidden') {
    return null;
  }

  if (view.kind === 'expired') {
    return (
      <section
        className="arrival-box arrival-box--expired"
        aria-label="حالة نطاقات زمن الوصول التقديرية"
      >
        <div className="arrival-box__header">
          <Icon name="schedule" size={18} />
          <h2 className="arrival-box__heading">نطاقات زمن الوصول التقديرية</h2>
        </div>
        <p className="arrival-box__notice">{view.noticeAr}</p>
      </section>
    );
  }

  return (
    <section className="arrival-box" aria-label="نطاقات زمن الوصول التقديرية">
      <div className="arrival-box__header">
        <Icon name="schedule" size={18} />
        <h2 className="arrival-box__heading">نطاقات زمن الوصول التقديرية</h2>
      </div>

      <p className="arrival-box__disclaimer">{view.disclaimerAr}</p>

      <ul className="arrival-list">
        {view.stations.map((station) => {
          const startFormatted = formatBaghdadArrivalTimestamp(
            station.estimated_arrival_start_baghdad,
          );
          const endFormatted = formatBaghdadArrivalTimestamp(
            station.estimated_arrival_end_baghdad,
          );

          return (
            <li key={station.station_en} className="arrival-list__item">
              <div className="arrival-list__top">
                <span className="arrival-list__station">{station.station_ar}</span>
                <span className="arrival-list__hours tabular-nums">
                  <bdi className="ltr-inline" dir="ltr">
                    {formatHoursRange(station.min_hours, station.max_hours)}
                  </bdi>{' '}
                  ساعة
                </span>
              </div>

              {startFormatted && endFormatted ? (
                <p className="arrival-list__window">
                  من{' '}
                  <bdi className="ltr-inline" dir="ltr">
                    {startFormatted}
                  </bdi>{' '}
                  إلى{' '}
                  <bdi className="ltr-inline" dir="ltr">
                    {endFormatted}
                  </bdi>{' '}
                  بتوقيت بغداد
                </p>
              ) : null}
            </li>
          );
        })}
      </ul>

      {view.expiredCount > 0 ? (
        <p className="arrival-box__meta">
          تم استبعاد{' '}
          <bdi className="ltr-inline" dir="ltr">
            {view.expiredCount}
          </bdi>{' '}
          من المحطات التي انتهى نطاق وصولها التقديري قبل تاريخ هذا التقييم، وهذا لا يعني أن النهر
          آمن.
        </p>
      ) : null}
    </section>
  );
}
