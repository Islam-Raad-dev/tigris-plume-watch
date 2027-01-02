import type { ReactNode } from 'react';
import type { StatusResponse } from '../api/types';
import {
  formatAgeDaysAr,
  formatBaghdadDateTime,
  formatIsoDate,
  formatPercent,
  formatRainMm,
  formatRainUnavailableReasonAr,
  UNAVAILABLE_LABEL_AR,
} from '../utils/format';
import { AdvisoryBlock } from './AdvisoryBlock';
import { Icon } from './Icon';
import { SceneDateAge } from './SceneDateAge';
import { StateBadge } from './StateBadge';

interface HomeStatusColumnProps {
  status: StatusResponse;
  isOnline?: boolean;
  fetchedAt?: Date | null;
  arrivalWindowsSlot?: ReactNode;
}

/**
 * Home status column displaying current operational state only (`FRONTEND_PRD.md` §4–§6,
 * `FE-01`–`FE-05`): all four risk states, old image combined with non-STALE state (`WATCH + STALE`),
 * rain data unavailable (non-active and sticky-active), rejected latest pass, scene date & age,
 * and unchanged farmer advisory under `advisory_heading_ar`.
 */
export function HomeStatusColumn({
  status,
  isOnline = true,
  fetchedAt = null,
  arrivalWindowsSlot,
}: HomeStatusColumnProps) {
  const showCombinedStaleNotice = status.is_stale && status.state !== 'STALE';
  const showRainUnavailableNotice = !status.rain_data_available;
  const showRejectedPassNotice = Boolean(status.latest_attempted_reject_reason_ar);
  const lastUpdatedBaghdad = formatBaghdadDateTime(status.last_updated_at);
  const fetchedBaghdad = formatBaghdadDateTime(fetchedAt);
  const latestValidBaghdad = formatBaghdadDateTime(status.latest_valid_acquired_at);
  const imageAgeLabel = formatAgeDaysAr(status.image_age_days);
  const rainAgeLabel = formatAgeDaysAr(status.rain_status.rain_age_days);

  const rainReadingText =
    status.rain_data_available || status.rain_flag_active
      ? formatRainMm(status.rain_peak_17d_in_prior_14d_mm)
      : UNAVAILABLE_LABEL_AR;

  return (
    <div className="home-status-stack">
      {!isOnline && fetchedBaghdad ? (
        <div className="home-notice home-notice--offline" role="note">
          <div className="home-notice__header">
            <Icon name="wifi_off" size={18} />
            <span>قراءة غير حية (دون اتصال بالإنترنت)</span>
          </div>
          <p className="home-notice__body">
            آخر جلب للبيانات في هذه الجلسة:{' '}
            <bdi className="ltr-inline" dir="ltr">
              {fetchedBaghdad}
            </bdi>{' '}
            بتوقيت بغداد. لا تعتمد على هذه القراءة كحالة حية للنهر.
          </p>
        </div>
      ) : null}

      <StateBadge state={status.state} variant="prominent" headingLevel="h1" />

      {showCombinedStaleNotice ? (
        <section
          className="home-notice home-notice--stale"
          role="note"
          aria-label="تنبيه صورة فضائية قديمة"
        >
          <div className="home-notice__header">
            <Icon name="cloud_off" size={18} />
            <span>تنبيه إضافي: لا توجد صورة فضائية حديثة</span>
          </div>
          <p className="home-notice__body">
            حالة الترقّب مفعّلة بناءً على أمطار حوض حمرين، لكن الرصد البصري غير محدّث منذ أكثر من{' '}
            <bdi className="ltr-inline" dir="ltr">
              7
            </bdi>{' '}
            أيام ولا يمكن التأكد من الوضع البصري للنهر حالياً.
          </p>
          <p className="home-notice__meta">
            {latestValidBaghdad ? (
              <>
                آخر صورة صالحة:{' '}
                <bdi className="ltr-inline" dir="ltr">
                  {latestValidBaghdad}
                </bdi>{' '}
                بتوقيت بغداد{imageAgeLabel ? ` (${imageAgeLabel})` : ''}.
              </>
            ) : (
              'لا توجد صورة فضائية صالحة مسجّلة حتى الآن.'
            )}
          </p>
        </section>
      ) : null}

      <ul className="meta-list">
        <li className="meta-list__item">
          <SceneDateAge
            acquiredAt={status.latest_valid_acquired_at}
            ageDays={status.image_age_days}
            isStale={status.is_stale}
          />
        </li>

        <li className="meta-list__item">
          <span className="meta-list__label">عرض البقعة الداكنة (نسبة من عرض النهر)</span>
          <span className="meta-list__value tabular-nums">
            {formatPercent(status.plume_width_fraction)}
          </span>
        </li>

        <li className="meta-list__item">
          <span className="meta-list__label">أعلى مجموع أمطار حمرين (17 يوماً)</span>
          <div className="meta-list__value-stack">
            <span className="meta-list__value tabular-nums">{rainReadingText}</span>
            {!status.rain_data_available && status.rain_flag_active ? (
              <span className="meta-list__subnote">أحدث القراءات غير مكتملة</span>
            ) : null}
          </div>
        </li>

        <li className="meta-list__item">
          <span className="meta-list__label">تاريخ التقييم التشغيلي</span>
          <span className="meta-list__value">
            <bdi className="ltr-inline" dir="ltr">
              {formatIsoDate(status.as_of_date)}
            </bdi>
          </span>
        </li>

        {lastUpdatedBaghdad ? (
          <li className="meta-list__item">
            <span className="meta-list__label">آخر تحديث للبيانات</span>
            <span className="meta-list__value">
              <bdi className="ltr-inline" dir="ltr">
                {lastUpdatedBaghdad}
              </bdi>{' '}
              بتوقيت بغداد
            </span>
          </li>
        ) : null}
      </ul>

      {showRainUnavailableNotice ? (
        <section
          className="home-notice home-notice--rain"
          role="note"
          aria-label="تنبيه بيانات أمطار حمرين"
        >
          <div className="home-notice__header">
            <Icon name="rain" size={18} />
            <span>بيانات أمطار حمرين غير متوفرة أو غير محدّثة</span>
          </div>
          <p className="home-notice__body">
            {formatRainUnavailableReasonAr(status.rain_status.data_unavailable_reason)}
            {status.rain_flag_active
              ? ' تبقى حالة الترقّب مفعّلة بناءً على الأمطار المرتفعة المسجّلة سابقاً.'
              : ' غياب قراءات الأمطار لا يعني أنها دون العتبة.'}
          </p>
          {status.rain_status.latest_rain_date ? (
            <p className="home-notice__meta">
              أحدث يوم مطر مسجّل:{' '}
              <bdi className="ltr-inline" dir="ltr">
                {formatIsoDate(status.rain_status.latest_rain_date)}
              </bdi>
              {rainAgeLabel ? ` (${rainAgeLabel})` : ''}.
            </p>
          ) : null}
        </section>
      ) : null}

      {showRejectedPassNotice ? (
        <section
          className="home-notice home-notice--rejected"
          role="note"
          aria-label="ملاحظة آخر مرور فضائي مرفوض"
        >
          <div className="home-notice__header">
            <Icon name="info" size={18} />
            <span>تم رفض أحدث مرور فضائي</span>
          </div>
          <p className="home-notice__body">
            سبب الاستبعاد: {status.latest_attempted_reject_reason_ar}
          </p>
        </section>
      ) : null}

      {arrivalWindowsSlot}

      <AdvisoryBlock
        headingAr={status.advisory_heading_ar}
        advisory={status.advisory}
        nonSafetyNoteAr={status.non_safety_note_ar}
      />
    </div>
  );
}
