import type { ObservationDetailResponse } from '../api/types';
import {
  formatAlreadyPercent,
  formatMetricDecimal,
  formatPlatformLabel,
  toGaugePercent,
} from '../utils/evidence';
import { formatBaghdadDateTime, formatPercent, UNAVAILABLE_LABEL_AR } from '../utils/format';
import { Icon } from './Icon';
import { RiverMap } from './RiverMap';

interface EvidenceSceneDetailProps {
  detail: ObservationDetailResponse;
}

/**
 * Displays the currently viewed satellite scene on Evidence (`F3.1`):
 * - Interactive 10 m true-color preview map fetched ONLY for this viewed scene (`FRONTEND_PRD.md` §8)
 * - Explicit quality / rejection badge & reason (`valid`, `reject_reason_ar`)
 * - Honest optical plume-width gauge (`Q-02`, `C-07`: NEVER colored in CHECK_NOW red or claiming
 *   CHECK_NOW solely from `is_wide`, because `/observations/{id}` does not run `M1`)
 * - Real API optical readings (`dn_over_up`, `darkening_pct`, `ndti_shift`, `b1_rain_alert`, etc.)
 */
export function EvidenceSceneDetail({ detail }: EvidenceSceneDetailProps) {
  const baghdadTimestamp = formatBaghdadDateTime(detail.acquired_at);
  const widthPct = toGaugePercent(detail.plume_width_fraction);
  const thresholdPct = toGaugePercent(detail.plume_width_threshold) ?? 50;
  const formattedWidth = formatPercent(detail.plume_width_fraction);
  const formattedThreshold = formatPercent(detail.plume_width_threshold);

  const rainFlagLabel =
    detail.b1_rain_alert === true
      ? 'فوق العتبة (≥ 100 ملم)'
      : detail.b1_rain_alert === false
        ? 'دون العتبة أو غير مفعّل'
        : UNAVAILABLE_LABEL_AR;

  return (
    <div className="evidence-detail-stack">
      <section className="evidence-section" aria-labelledby="evidence-scene-heading">
        <div className="evidence-section__header">
          <div>
            <h2 id="evidence-scene-heading" className="section-heading">
              الصورة الفضائية
            </h2>
            <p className="muted-text">
              معرّف المشهد:{' '}
              <bdi className="ltr-inline" dir="ltr">
                {detail.scene_id}
              </bdi>
            </p>
          </div>

          <div className="evidence-scene-meta">
            {baghdadTimestamp ? (
              <span className="evidence-scene-meta__date">
                تاريخ الصورة:{' '}
                <bdi className="ltr-inline" dir="ltr">
                  {baghdadTimestamp}
                </bdi>{' '}
                بتوقيت بغداد
              </span>
            ) : null}

            <span
              className={
                detail.valid
                  ? 'quality-badge quality-badge--valid'
                  : 'quality-badge quality-badge--rejected'
              }
            >
              <Icon name={detail.valid ? 'check_circle' : 'image_off'} size={16} />
              <span>{detail.valid ? 'مشهد صالح للرصد' : 'مشهد مرفوض بصرياً'}</span>
            </span>
          </div>
        </div>

        {!detail.valid ? (
          <div className="home-notice home-notice--rejected" role="status">
            <div className="home-notice__header">
              <Icon name="image_off" size={18} />
              <span>سبب رفض جودة الصورة</span>
            </div>
            <p className="home-notice__body">
              {detail.reject_reason_ar ?? 'استُبعد هذا المشهد في فحص الجودة البصرية.'}
              {detail.reject_reason ? (
                <>
                  {' '}
                  (<bdi className="ltr-inline" dir="ltr">{detail.reject_reason}</bdi>)
                </>
              ) : null}
            </p>
            <p className="home-notice__meta">
              لا يُستخدم المشهد المرفوض لتحديث حالة الرصد، ويمكن معاينة صورته أدناه للتحقق البصري
              من الغيوم أو انعكاس الشمس عند توفرها.
            </p>
          </div>
        ) : null}

        <RiverMap
          variant="embedded"
          sceneId={detail.scene_id}
          sceneAcquiredAt={detail.acquired_at}
          initialPreviewMeta={detail.preview}
        />
      </section>

      <hr className="divider" />

      <section className="evidence-section" aria-labelledby="evidence-width-heading">
        <div className="evidence-section__header">
          <h2 id="evidence-width-heading" className="section-heading">
            عرض البقعة الداكنة والمؤشرات البصرية
          </h2>

          {detail.valid && detail.plume_width_fraction !== null ? (
            <span
              className={
                detail.is_wide
                  ? 'optical-badge optical-badge--above'
                  : 'optical-badge optical-badge--below'
              }
            >
              <Icon name={detail.is_wide ? 'visibility' : 'check_circle'} size={16} />
              <span>
                <bdi className="ltr-inline" dir="ltr">
                  {formattedWidth}
                </bdi>{' '}
                (العتبة <bdi className="ltr-inline" dir="ltr">{formattedThreshold}</bdi>)
              </span>
            </span>
          ) : (
            <span className="optical-badge optical-badge--unavailable">
              <Icon name="cloud_off" size={16} />
              <span>غير متوفرة</span>
            </span>
          )}
        </div>

        {detail.valid && widthPct !== null ? (
          <div className="width-gauge-block">
            <p className="prose-text">
              عرض البقعة الداكنة:{' '}
              <strong className="tabular-nums">
                <bdi className="ltr-inline" dir="ltr">
                  {formattedWidth}
                </bdi>
              </strong>{' '}
              من عرض النهر، العتبة البصرية{' '}
              <strong className="tabular-nums">
                <bdi className="ltr-inline" dir="ltr">
                  {formattedThreshold}
                </bdi>
              </strong>
              .
            </p>

            <div
              className="width-gauge"
              role="img"
              aria-label={`مقياس عرض البقعة الداكنة: ${formattedWidth} مقابل العتبة ${formattedThreshold}`}
            >
              <div
                className={
                  detail.is_wide
                    ? 'width-gauge__fill width-gauge__fill--above'
                    : 'width-gauge__fill width-gauge__fill--below'
                }
                style={{ width: `${widthPct.toFixed(1)}%` }}
              />
              <div
                className="width-gauge__threshold"
                style={{ insetInlineStart: `${thresholdPct.toFixed(1)}%` }}
                aria-hidden="true"
              />
            </div>

            <p className="muted-text">
              {detail.is_wide
                ? 'تجاوز عرض البقعة العتبة البصرية (50%). هذا مؤشر بصري فقط؛ حالة الفحص الميداني الفوري تتطلب أيضاً شذوذ نموذج M1 وحداثة الصورة.'
                : 'عرض البقعة دون العتبة البصرية (50%) لهذا المشهد. غياب بقعة داكنة واسعة لا يعني أن الماء آمن.'}
            </p>
          </div>
        ) : (
          <p className="muted-text">
            لا يتوفر قياس لعرض البقعة الداكنة في هذا المشهد
            {!detail.valid ? ' بسبب استبعاده في فحص الجودة البصرية.' : '.'}
          </p>
        )}

        <ul className="meta-list" aria-label="القراءات البصرية وبيانات المشهد">
          <li className="meta-list__item">
            <span className="meta-list__label">القمر الصناعي والمسار</span>
            <span className="meta-list__value">
              <bdi className="ltr-inline" dir="ltr">
                {formatPlatformLabel(detail.platform)}
                {detail.orbit ? ` · ${detail.orbit}` : ''}
              </bdi>
            </span>
          </li>

          <li className="meta-list__item">
            <span className="meta-list__label">نسبة الغيوم الكلية في المشهد</span>
            <span className="meta-list__value tabular-nums">
              <bdi className="ltr-inline" dir="ltr">
                {formatAlreadyPercent(detail.cloud, 1)}
              </bdi>
            </span>
          </li>

          <li className="meta-list__item">
            <span className="meta-list__label">
              نسبة سطوع أسفل المصب إلى أعلاه (<bdi className="ltr-inline" dir="ltr">dn/up</bdi>)
            </span>
            <span className="meta-list__value tabular-nums">
              <bdi className="ltr-inline" dir="ltr">
                {formatMetricDecimal(detail.dn_over_up, 3)}
              </bdi>
            </span>
          </li>

          <li className="meta-list__item">
            <span className="meta-list__label">نسبة الاسوداد أسفل المصب</span>
            <span className="meta-list__value tabular-nums">
              <bdi className="ltr-inline" dir="ltr">
                {formatAlreadyPercent(detail.darkening_pct, 1)}
              </bdi>
            </span>
          </li>

          <li className="meta-list__item">
            <span className="meta-list__label">
              تحوّل مؤشر العكارة (<bdi className="ltr-inline" dir="ltr">NDTI shift</bdi>)
            </span>
            <span className="meta-list__value tabular-nums">
              <bdi className="ltr-inline" dir="ltr">
                {formatMetricDecimal(detail.ndti_shift, 4)}
              </bdi>
            </span>
          </li>

          <li className="meta-list__item">
            <span className="meta-list__label">حالة مؤشر أمطار حمرين يوم المشهد</span>
            <span className="meta-list__value">{rainFlagLabel}</span>
          </li>

          <li className="meta-list__item">
            <span className="meta-list__label">نسخة الخصائص والنموذج المسجّلة</span>
            <span className="meta-list__value">
              <bdi className="ltr-inline" dir="ltr">
                {detail.feature_version ?? UNAVAILABLE_LABEL_AR} / {detail.model_run_id}
              </bdi>
            </span>
          </li>
        </ul>
      </section>
    </div>
  );
}
