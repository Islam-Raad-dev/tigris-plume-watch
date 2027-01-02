import { lazy, Suspense, useCallback, useMemo, useRef, useState, type KeyboardEvent } from 'react';
import { Link } from 'react-router-dom';
import { apiClient } from '../api/client';
import { AdvisoryBlock } from '../components/AdvisoryBlock';
import { ErrorPanel, LoadingPanel } from '../components/ApiStatePanels';
import { HomeArrivalWindows } from '../components/HomeArrivalWindows';
import { Icon } from '../components/Icon';
import { SceneDateAge } from '../components/SceneDateAge';
import { StateBadge } from '../components/StateBadge';

const LazyRiverMap = lazy(() =>
  import('../components/RiverMap').then((m) => ({ default: m.RiverMap })),
);
import { useApiResource } from '../hooks/useApiResource';
import {
  formatIsoDate,
  formatPercent,
  formatRainMm,
  formatRainUnavailableReasonAr,
  UNAVAILABLE_LABEL_AR,
} from '../utils/format';
import {
  buildReplaySlots,
  formatReplayObservationKindAr,
  getShortReplayStateLabel,
  type ReplayCalendarSlot,
} from '../utils/replayCalendar';
import { getStatePresentation } from '../utils/statePresentation';

const DESKTOP_ROW_STEP = 6;

function getSlotStateClass(slot: ReplayCalendarSlot): string {
  if (slot.kind === 'missing') {
    return 'replay-cell replay-cell--missing';
  }

  const stateClass =
    slot.day.state === 'CHECK_NOW'
      ? 'replay-cell--check-now'
      : slot.day.state === 'WATCH'
        ? 'replay-cell--watch'
        : slot.day.state === 'NORMAL'
          ? 'replay-cell--normal'
          : 'replay-cell--stale';

  const borderClass = slot.day.is_new_valid_image
    ? 'replay-cell--new-image'
    : 'replay-cell--carried';

  return `replay-cell ${stateClass} ${borderClass}`;
}

export function ReplayPage() {
  const replayResource = useApiResource((signal) => apiClient.getAprilReplay(signal), []);
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [previewExpandedDate, setPreviewExpandedDate] = useState<string | null>(null);
  const cellRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const slots = useMemo(() => {
    if (replayResource.status !== 'success' || !replayResource.data) {
      return [];
    }
    return buildReplaySlots(replayResource.data);
  }, [replayResource.status, replayResource.data]);

  const clampedIndex = slots.length > 0 ? Math.min(selectedIndex, slots.length - 1) : 0;
  const activeSlot = slots[clampedIndex] ?? null;

  const isFirstDay = clampedIndex <= 0;
  const isLastDay = slots.length === 0 || clampedIndex >= slots.length - 1;

  const selectIndex = useCallback(
    (nextIndex: number, moveFocus = false) => {
      if (slots.length === 0) {
        return;
      }
      const bounded = Math.max(0, Math.min(slots.length - 1, nextIndex));
      setSelectedIndex(bounded);
      if (moveFocus) {
        cellRefs.current[bounded]?.focus();
      }
    },
    [slots.length],
  );

  const handlePrevDay = useCallback(() => {
    selectIndex(clampedIndex - 1);
  }, [clampedIndex, selectIndex]);

  const handleNextDay = useCallback(() => {
    selectIndex(clampedIndex + 1);
  }, [clampedIndex, selectIndex]);

  const handleCellKeyDown = useCallback(
    (index: number, event: KeyboardEvent<HTMLButtonElement>) => {
      switch (event.key) {
        case 'ArrowLeft':
          // In RTL grid, visually left advances to the next chronological day
          event.preventDefault();
          selectIndex(index + 1, true);
          break;
        case 'ArrowRight':
          // In RTL grid, visually right moves back to the previous day
          event.preventDefault();
          selectIndex(index - 1, true);
          break;
        case 'ArrowDown':
          event.preventDefault();
          selectIndex(index + DESKTOP_ROW_STEP, true);
          break;
        case 'ArrowUp':
          event.preventDefault();
          selectIndex(index - DESKTOP_ROW_STEP, true);
          break;
        case 'Home':
          event.preventDefault();
          selectIndex(0, true);
          break;
        case 'End':
          event.preventDefault();
          selectIndex(slots.length - 1, true);
          break;
        default:
          break;
      }
    },
    [selectIndex, slots.length],
  );

  return (
    <div className="reading-page">
      <div className="reading-container">
        <header className="page-header">
          <div className="replay-header-row">
            <h1 className="page-title">
              إعادة نيسان <bdi className="ltr-inline" dir="ltr">2026</bdi>
            </h1>
            <span className="replay-historical-pill">
              <Icon name="history" size={16} />
              <span>
                سجل تاريخي: نيسان <bdi className="ltr-inline" dir="ltr">2026</bdi>
              </span>
            </span>
          </div>

          <p className="page-subtitle">
            عرض تاريخي سببي يوماً بيوم لحادثة نيسان{' '}
            <bdi className="ltr-inline" dir="ltr">
              2026
            </bdi>{' '}
            (بيانات تاريخية ماضية وليست حالة النهر اليوم): يعتمد كل يوم على البيانات المتوفرة حتى
            ذلك اليوم فقط دون أي بيانات مستقبلية.
          </p>
        </header>

        {replayResource.status === 'loading' ? (
          <LoadingPanel
            label="جارٍ تحميل سجل إعادة نيسان 2026..."
            isSlowWake={replayResource.isSlowWake}
            onRetry={replayResource.retry}
          />
        ) : replayResource.status === 'error' && replayResource.error ? (
          <ErrorPanel
            title="تعذّر تحميل إعادة نيسان 2026"
            error={replayResource.error}
            onRetry={replayResource.retry}
          />
        ) : slots.length === 0 ? (
          <section className="empty-state-panel" aria-labelledby="replay-empty-heading">
            <div className="empty-state-panel__header">
              <span className="empty-state-panel__icon" aria-hidden="true">
                <Icon name="history" size={24} />
              </span>
              <h2 id="replay-empty-heading" className="section-heading">
                لا تتوفر أيام مسجّلة في إعادة نيسان 2026
              </h2>
            </div>
            <p className="prose-text">
              لم يُرجِع الخادم أياماً مسجّلة لهذا السجل التاريخي حالياً.
            </p>
            <Link to="/" className="btn-action btn-action--tinted">
              <Icon name="arrow_home" size={18} />
              <span>العودة إلى الرئيسية</span>
            </Link>
          </section>
        ) : (
          <>
            {/* Manual stepping bar (C-10: clamped first/last day, zero autoplay) */}
            <section className="replay-controls-section" aria-label="التحكم في أيام الإعادة">
              <div className="replay-controls-bar">
                <div className="replay-step-buttons">
                  <button
                    type="button"
                    className="btn-action"
                    disabled={isFirstDay}
                    onClick={handlePrevDay}
                  >
                    <Icon name="chevron_right" size={18} />
                    <span>السابق</span>
                  </button>

                  <button
                    type="button"
                    className="btn-action btn-action--tinted"
                    disabled={isLastDay}
                    onClick={handleNextDay}
                  >
                    <span>التالي</span>
                    <Icon name="chevron_left" size={18} />
                  </button>
                </div>

                {activeSlot ? (
                  <p className="replay-current-indicator tabular-nums" aria-live="polite">
                    اليوم المحدد:{' '}
                    <strong>
                      <bdi className="ltr-inline" dir="ltr">
                        {activeSlot.date}
                      </bdi>
                    </strong>{' '}
                    (<bdi className="ltr-inline" dir="ltr">{clampedIndex + 1} / {slots.length}</bdi>)
                  </p>
                ) : null}
              </div>

              <p className="muted-text replay-kbd-hint">
                استخدم زرّي السابق والتالي أو لوحة المفاتيح على التقويم: السهم الأيسر لليوم التالي،
                السهم الأيمن لليوم السابق، <bdi className="ltr-inline" dir="ltr">Home</bdi> لليوم
                الأول، و<bdi className="ltr-inline" dir="ltr">End</bdi> لليوم الأخير.
              </p>

              {/* 30-day interactive calendar grid */}
              <div
                className="replay-grid"
                role="group"
                aria-label="أيام إعادة نيسان 2026 التاريخية"
              >
                {slots.map((slot, index) => {
                  const isSelected = index === clampedIndex;

                  if (slot.kind === 'missing') {
                    return (
                      <button
                        key={slot.date}
                        ref={(el) => {
                          cellRefs.current[index] = el;
                        }}
                        type="button"
                        className={
                          isSelected
                            ? `${getSlotStateClass(slot)} replay-cell--selected`
                            : getSlotStateClass(slot)
                        }
                        aria-pressed={isSelected}
                        aria-current={isSelected ? 'date' : undefined}
                        aria-label={`${slot.date}: لا بيانات مسجّلة في هذا اليوم`}
                        data-replay-date={slot.date}
                        data-replay-kind="missing"
                        onClick={() => selectIndex(index)}
                        onKeyDown={(event) => handleCellKeyDown(index, event)}
                      >
                        <div className="replay-cell__top">
                          <span className="replay-cell__day tabular-nums">{slot.dayNumber}</span>
                          <Icon name="help_circle" size={16} className="replay-cell__icon" />
                        </div>
                        <span className="replay-cell__state">لا بيانات</span>
                        <span className="replay-cell__source">يوم مفقود</span>
                      </button>
                    );
                  }

                  const presentation = getStatePresentation(slot.day.state);
                  const hasRejectedSameDay =
                    slot.day.same_day_scene !== null && !slot.day.same_day_scene.valid;
                  const shortState = getShortReplayStateLabel(slot.day.state);
                  const sourceShort = slot.day.is_new_valid_image ? 'صورة جديدة' : 'مرحّلة';

                  const ariaDescription = [
                    slot.date,
                    presentation.labelAr,
                    slot.day.is_new_valid_image ? 'صورة جديدة صالحة' : 'حالة مرحّلة',
                    hasRejectedSameDay
                      ? `صورة اليوم مرفوضة: ${slot.day.same_day_scene?.reject_reason_ar ?? 'فشل الجودة'}`
                      : null,
                  ]
                    .filter(Boolean)
                    .join(' — ');

                  return (
                    <button
                      key={slot.date}
                      ref={(el) => {
                        cellRefs.current[index] = el;
                      }}
                      type="button"
                      className={
                        isSelected
                          ? `${getSlotStateClass(slot)} replay-cell--selected`
                          : getSlotStateClass(slot)
                      }
                      aria-pressed={isSelected}
                      aria-current={isSelected ? 'date' : undefined}
                      aria-label={ariaDescription}
                      data-replay-date={slot.date}
                      data-replay-state={slot.day.state}
                      data-replay-kind={slot.day.day_observation_kind}
                      data-rejected-pass={hasRejectedSameDay ? 'true' : undefined}
                      onClick={() => selectIndex(index)}
                      onKeyDown={(event) => handleCellKeyDown(index, event)}
                    >
                      <div className="replay-cell__top">
                        <span className="replay-cell__day tabular-nums">{slot.dayNumber}</span>
                        <span className="replay-cell__icons">
                          <Icon name={presentation.icon} size={16} className="replay-cell__icon" />
                          {hasRejectedSameDay ? (
                            <span
                              className="replay-cell__rejected-badge"
                              title={`صورة اليوم مرفوضة: ${slot.day.same_day_scene?.reject_reason_ar ?? ''}`}
                              aria-hidden="true"
                            >
                              <Icon name="image_off" size={13} />
                            </span>
                          ) : null}
                        </span>
                      </div>
                      <span className="replay-cell__state">{shortState}</span>
                      <span className="replay-cell__source">
                        {hasRejectedSameDay ? 'مرحّلة · مرفوضة' : sourceShort}
                      </span>
                    </button>
                  );
                })}
              </div>

              {/* Unified legend separating STALE from Missing/No-Data (C-09) */}
              <div className="replay-legend" aria-label="دليل رموز إعادة نيسان 2026">
                <div className="replay-legend__row">
                  <span className="replay-legend__group-title">الحالات:</span>
                  <span className="replay-legend__item replay-legend__item--check-now">
                    <Icon name="warning" size={15} />
                    <span>فحص ميداني فوري</span>
                  </span>
                  <span className="replay-legend__item replay-legend__item--watch">
                    <Icon name="visibility" size={15} />
                    <span>حالة ترقّب</span>
                  </span>
                  <span className="replay-legend__item replay-legend__item--normal">
                    <Icon name="check_circle" size={15} />
                    <span>وضع اعتيادي</span>
                  </span>
                  <span className="replay-legend__item replay-legend__item--stale">
                    <Icon name="cloud_off" size={15} />
                    <span>بيانات قديمة</span>
                  </span>
                  <span className="replay-legend__item replay-legend__item--missing">
                    <Icon name="help_circle" size={15} />
                    <span>لا بيانات (يوم مفقود)</span>
                  </span>
                </div>

                <div className="replay-legend__row">
                  <span className="replay-legend__group-title">المصدر والجودة:</span>
                  <span className="replay-legend__item">
                    <span className="replay-border-swatch replay-border-swatch--solid" aria-hidden="true" />
                    <span>صورة فضائية جديدة (إطار متصل)</span>
                  </span>
                  <span className="replay-legend__item">
                    <span className="replay-border-swatch replay-border-swatch--dashed" aria-hidden="true" />
                    <span>حالة مرحّلة (إطار متقطع)</span>
                  </span>
                  <span className="replay-legend__item">
                    <Icon name="image_off" size={15} />
                    <span>صورة اليوم مرفوضة مع إبقاء الحالة المرحّلة</span>
                  </span>
                </div>
              </div>
            </section>

            <hr className="divider" />

            {/* Selected Day Detail Panel */}
            {activeSlot ? (
              <section className="replay-detail-section" aria-labelledby="replay-day-heading">
                <div className="evidence-section__header">
                  <div>
                    <h2 id="replay-day-heading" className="section-heading">
                      سجل اليوم:{' '}
                      <bdi className="ltr-inline" dir="ltr">
                        {activeSlot.date}
                      </bdi>
                    </h2>
                    <p className="muted-text">
                      {activeSlot.kind === 'missing'
                        ? 'يوم مفقود من سجل الإعادة — بيانات تاريخية'
                        : `${formatReplayObservationKindAr(activeSlot.day.day_observation_kind)} — بيانات تاريخية (إعادة نيسان 2026)`}
                    </p>
                  </div>

                  {replayResource.data ? (
                    <span className="muted-text">
                      إعادة سببية:{' '}
                      <bdi className="ltr-inline" dir="ltr">
                        {replayResource.data.model_run_id}
                      </bdi>
                    </span>
                  ) : null}
                </div>

                {activeSlot.kind === 'missing' ? (
                  <div className="home-notice home-notice--stale" role="status">
                    <div className="home-notice__header">
                      <Icon name="help_circle" size={18} />
                      <span>لا توجد بيانات مسجّلة لهذا اليوم</span>
                    </div>
                    <p className="home-notice__body">
                      لم يتضمن سجل الإعادة تقييماً مسجّلاً ليوم{' '}
                      <bdi className="ltr-inline" dir="ltr">
                        {activeSlot.date}
                      </bdi>
                      . هذا اليوم مفقود ومختلف عن حالة «بيانات قديمة»، ولا يعني أن وضع النهر
                      اعتيادي أو آمن.
                    </p>
                  </div>
                ) : (
                  (() => {
                    const day = activeSlot.day;
                    const hasRejectedSameDay =
                      day.same_day_scene !== null && !day.same_day_scene.valid;
                    const showCombinedStale = day.is_stale && day.state !== 'STALE';
                    const isPreviewOpen = previewExpandedDate === day.date;
                    const previewSceneId = day.latest_valid_scene_id;
                    const showRainValue = day.rain_data_available || day.rain_flag_active;

                    return (
                      <div className="replay-detail-stack">
                        <StateBadge state={day.state} variant="prominent" headingLevel="h3" />

                        {hasRejectedSameDay && day.same_day_scene ? (
                          <div className="home-notice home-notice--rejected" role="status">
                            <div className="home-notice__header">
                              <Icon name="image_off" size={18} />
                              <span>
                                صورة هذا اليوم مرفوضة في فحص الجودة — أُبقيت الحالة المرحّلة
                              </span>
                            </div>
                            <p className="home-notice__body">
                              سبب رفض مرور{' '}
                              <bdi className="ltr-inline" dir="ltr">
                                {day.date}
                              </bdi>
                              :{' '}
                              <strong>
                                {day.same_day_scene.reject_reason_ar ?? 'فشل فحص الجودة البصرية'}
                              </strong>
                              {day.same_day_scene.reject_reason ? (
                                <>
                                  {' '}
                                  (
                                  <bdi className="ltr-inline" dir="ltr">
                                    {day.same_day_scene.reject_reason}
                                  </bdi>
                                  )
                                </>
                              ) : null}
                              . استمرت الحالة المرحّلة من آخر صورة صالحة بدلاً من إخفاء التنبيه.
                            </p>
                            <p className="home-notice__meta">
                              <Link
                                to={`/evidence/${encodeURIComponent(day.same_day_scene.scene_id)}`}
                              >
                                فحص المشهد المرفوض في صفحة الأدلة (
                                <bdi className="ltr-inline" dir="ltr">
                                  {day.same_day_scene.scene_id}
                                </bdi>
                                )
                              </Link>
                            </p>
                          </div>
                        ) : null}

                        {showCombinedStale ? (
                          <div className="home-notice home-notice--stale" role="status">
                            <div className="home-notice__header">
                              <Icon name="cloud_off" size={18} />
                              <span>تنبيه إضافي: لا توجد صورة فضائية حديثة في هذا اليوم</span>
                            </div>
                            <p className="home-notice__body">
                              تجاوز عمر آخر صورة فضائية صالحة 7 أيام أثناء بقاء حالة الترقّب مفعّلة.
                            </p>
                          </div>
                        ) : null}

                        {!day.rain_data_available ? (
                          <div className="home-notice home-notice--rain" role="status">
                            <div className="home-notice__header">
                              <Icon name="rain" size={18} />
                              <span>بيانات أمطار حمرين غير متوفرة أو غير محدّثة في هذا اليوم</span>
                            </div>
                            <p className="home-notice__body">
                              {formatRainUnavailableReasonAr(day.rain_status.data_unavailable_reason)}
                            </p>
                          </div>
                        ) : null}

                        <ul className="meta-list" aria-label="ملخص قراءات يوم الإعادة">
                          <li className="meta-list__item meta-list__item--stack">
                            <span className="meta-list__label">آخر صورة فضائية صالحة معتمدة</span>
                            <div className="meta-list__value-stack">
                              <SceneDateAge
                                label=""
                                acquiredAt={day.latest_valid_acquired_at}
                                ageDays={day.image_age_days}
                                isStale={day.is_stale}
                              />
                              {day.latest_valid_scene_id ? (
                                <Link
                                  to={`/evidence/${encodeURIComponent(day.latest_valid_scene_id)}`}
                                  className="replay-evidence-link"
                                >
                                  فتح المشهد في الأدلة (
                                  <bdi className="ltr-inline" dir="ltr">
                                    {day.latest_valid_scene_id}
                                  </bdi>
                                  )
                                </Link>
                              ) : null}
                            </div>
                          </li>

                          <li className="meta-list__item">
                            <span className="meta-list__label">
                              عرض البقعة الداكنة (نسبة من عرض النهر)
                            </span>
                            <span className="meta-list__value tabular-nums">
                              {day.is_stale ? (
                                UNAVAILABLE_LABEL_AR
                              ) : (
                                <bdi className="ltr-inline" dir="ltr">
                                  {formatPercent(day.plume_width_fraction)}
                                </bdi>
                              )}
                            </span>
                          </li>

                          <li className="meta-list__item">
                            <span className="meta-list__label">
                              أعلى مجموع أمطار حمرين (
                              <bdi className="ltr-inline" dir="ltr">
                                17
                              </bdi>{' '}
                              يوماً)
                            </span>
                            <span className="meta-list__value tabular-nums">
                              {showRainValue
                                ? formatRainMm(day.rain_peak_17d_in_prior_14d_mm)
                                : UNAVAILABLE_LABEL_AR}
                            </span>
                          </li>

                          <li className="meta-list__item">
                            <span className="meta-list__label">تاريخ التقييم التاريخي</span>
                            <span className="meta-list__value tabular-nums">
                              <bdi className="ltr-inline" dir="ltr">
                                {formatIsoDate(day.date) ?? day.date}
                              </bdi>
                            </span>
                          </li>
                        </ul>

                        {/* Arrival windows in CHECK_NOW only (non-expired list or expired notice) */}
                        <HomeArrivalWindows
                          status={{
                            state: day.state,
                            eta: day.eta,
                            as_of_date: day.date,
                          }}
                        />

                        {/* Unchanged approved farmer advisory under "الإرشاد الموجه للمربي" */}
                        <AdvisoryBlock
                          headingAr={day.advisory_heading_ar}
                          advisory={day.advisory}
                          nonSafetyNoteAr={day.non_safety_note_ar}
                        />

                        {/* Lazy view-only satellite preview map (fetched ONLY when opened) */}
                        {previewSceneId ? (
                          <div className="replay-preview-block">
                            <button
                              type="button"
                              className="btn-action"
                              aria-expanded={isPreviewOpen}
                              onClick={() =>
                                setPreviewExpandedDate((current) =>
                                  current === day.date ? null : day.date,
                                )
                              }
                            >
                              <Icon name="satellite" size={18} />
                              <span>
                                {isPreviewOpen
                                  ? 'إخفاء معاينة الصورة الفضائية'
                                  : 'معاينة الصورة الفضائية المعتمدة لهذا اليوم'}
                              </span>
                            </button>

                            {isPreviewOpen ? (
                              <Suspense fallback={<LoadingPanel label="جارٍ تهيئة الخريطة الفضائية..." />}>
                                <LazyRiverMap
                                  variant="embedded"
                                  sceneId={previewSceneId}
                                  sceneAcquiredAt={day.latest_valid_acquired_at}
                                  isStaleScene={day.is_stale}
                                />
                              </Suspense>
                            ) : null}
                          </div>
                        ) : null}
                      </div>
                    );
                  })()
                )}
              </section>
            ) : null}
          </>
        )}
      </div>
    </div>
  );
}
