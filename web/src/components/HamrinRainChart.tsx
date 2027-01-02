import { useEffect, useId, useMemo, useState } from 'react';
import { apiClient } from '../api/client';
import { useApiResource } from '../hooks/useApiResource';
import {
  formatIsoDate,
  formatRainMm,
  formatRainUnavailableReasonAr,
  UNAVAILABLE_LABEL_AR,
} from '../utils/format';
import { buildCalendarRainSeries, shiftIsoDate } from '../utils/rainSeries';
import { ErrorPanel, LoadingPanel } from './ApiStatePanels';
import { Icon } from './Icon';

export type RainPeriodMode = 'live' | 'scene';

interface HamrinRainChartProps {
  selectedSceneDate?: string | null;
  defaultPeriodMode?: RainPeriodMode;
}

const CHART_WIDTH = 720;
const CHART_HEIGHT = 286;
const MARGIN_TOP = 28;
const MARGIN_RIGHT = 18;
const MARGIN_BOTTOM = 44;
const MARGIN_LEFT = 58;
const PLOT_WIDTH = CHART_WIDTH - MARGIN_LEFT - MARGIN_RIGHT;
const PLOT_HEIGHT = CHART_HEIGHT - MARGIN_TOP - MARGIN_BOTTOM;

function formatShortDateTick(isoDate: string): string {
  // Show MM-DD cleanly when space is tight, keeping Western digits
  return isoDate.length >= 10 ? isoDate.slice(5) : isoDate;
}

/**
 * Interactive Hamrin Basin rainfall chart (`F3.2`, `Q-01`, `FE-03`, `FE-08`):
 * - Displays explicit units (`ملم`), date period, single-point Hamrin location, and `100 ملم` threshold.
 * - Renders missing days (omitted dates, `mm: null`, or trailing outdated days up to `as_of_date`)
 *   as full-height hatched missing columns (`data-rain-status="missing"`), NEVER as `0`.
 * - Renders recorded dry days (`0.0 ملم`) as a distinct flat baseline marker (`data-rain-status="zero"`).
 * - Breaks the 17-day rolling sum polyline whenever `rolling_17d_mm === null`.
 */
export function HamrinRainChart({
  selectedSceneDate = null,
  defaultPeriodMode = 'live',
}: HamrinRainChartProps) {
  const patternId = useId();
  const [periodMode, setPeriodMode] = useState<RainPeriodMode>(
    defaultPeriodMode === 'scene' && selectedSceneDate ? 'scene' : 'live',
  );
  const [selectedDay, setSelectedDay] = useState<{ key: string; index: number } | null>(null);
  const [tableOpen, setTableOpen] = useState(false);

  // Sync default mode cleanly when navigating directly to a historical scene URL
  useEffect(() => {
    if (defaultPeriodMode === 'scene' && selectedSceneDate) {
      setPeriodMode('scene');
    }
  }, [defaultPeriodMode, selectedSceneDate]);

  const effectiveMode: RainPeriodMode =
    periodMode === 'scene' && selectedSceneDate ? 'scene' : 'live';

  const sceneWindowFrom =
    effectiveMode === 'scene' && selectedSceneDate
      ? shiftIsoDate(selectedSceneDate, -29)
      : null;

  const rainResource = useApiResource(
    (signal) => {
      if (effectiveMode === 'scene' && selectedSceneDate && sceneWindowFrom) {
        return apiClient.getRainHistory(
          { from: sceneWindowFrom, to: selectedSceneDate },
          signal,
        );
      }
      return apiClient.getRainHistory({}, signal);
    },
    [effectiveMode, selectedSceneDate, sceneWindowFrom],
  );

  const series = useMemo(() => {
    if (rainResource.status !== 'success' || !rainResource.data) {
      return null;
    }
    return buildCalendarRainSeries(rainResource.data, {
      includeTrailingAsOf: effectiveMode === 'live',
    });
  }, [rainResource.status, rainResource.data, effectiveMode]);

  const seriesKey = series
    ? `${effectiveMode}:${series.periodFrom}:${series.periodTo}:${series.points.length}`
    : '';

  const selectedDayIndex =
    !series || series.points.length === 0
      ? null
      : selectedDay && selectedDay.key === seriesKey && selectedDay.index < series.points.length
        ? selectedDay.index
        : series.points.length - 1;

  const selectDayIndex = (index: number) => {
    if (!series || series.points.length === 0) {
      return;
    }
    const clamped = Math.max(0, Math.min(series.points.length - 1, index));
    setSelectedDay({ key: seriesKey, index: clamped });
  };

  const rainData = rainResource.status === 'success' ? rainResource.data : null;
  const summary = rainData?.summary ?? null;

  const yTicks = useMemo(() => {
    const maxY = series?.yAxisMaxMm ?? 120;
    const steps = 4;
    return Array.from({ length: steps + 1 }, (_, i) => Math.round((maxY / steps) * i));
  }, [series?.yAxisMaxMm]);

  const xTickIndices = useMemo(() => {
    if (!series || series.points.length === 0) {
      return [];
    }
    const count = series.points.length;
    if (count <= 6) {
      return series.points.map((_, index) => index);
    }
    const indices = new Set<number>([0, count - 1]);
    const step = Math.max(1, Math.floor((count - 1) / 5));
    for (let idx = step; idx < count - 1; idx += step) {
      if (count - 1 - idx >= Math.ceil(step / 2)) {
        indices.add(idx);
      }
    }
    return Array.from(indices).sort((a, b) => a - b);
  }, [series]);

  const selectedPoint =
    series && selectedDayIndex !== null ? (series.points[selectedDayIndex] ?? null) : null;

  const peakLabel = summary ? formatRainMm(summary.peak_17d_in_prior_14d_mm) : UNAVAILABLE_LABEL_AR;
  const thresholdMm = rainData?.threshold_mm ?? 100;
  const rollingDays = rainData?.rolling_window_days ?? 17;
  const lookbackDays = rainData?.lookback_days ?? 14;

  const scaleY = (mm: number, yMax: number) =>
    MARGIN_TOP + PLOT_HEIGHT - (Math.max(0, mm) / yMax) * PLOT_HEIGHT;

  return (
    <section className="evidence-section rain-section" aria-labelledby="evidence-rain-heading">
      <div className="evidence-section__header">
        <div>
          <h2 id="evidence-rain-heading" className="section-heading">
            أمطار حمرين
          </h2>
          <p className="muted-text">
            مراقبة الأمطار اليومية والمجموع التراكمي لـ{' '}
            <bdi className="ltr-inline" dir="ltr">
              {rollingDays}
            </bdi>{' '}
            يوماً في نقطة حوض حمرين الواحدة (الوحدة: ملم).
          </p>
        </div>

        {summary ? (
          <span
            className={
              summary.is_active
                ? 'rain-summary-pill rain-summary-pill--active'
                : !summary.data_available
                  ? 'rain-summary-pill rain-summary-pill--unavailable'
                  : 'rain-summary-pill'
            }
          >
            <Icon name="rain" size={16} />
            <span className="tabular-nums">
              {peakLabel} (العتبة{' '}
              <bdi className="ltr-inline" dir="ltr">
                {thresholdMm}
              </bdi>{' '}
              ملم)
            </span>
          </span>
        ) : null}
      </div>

      <div className="rain-controls">
        <div
          className="filter-segmented"
          role="group"
          aria-label="فترة مخطط أمطار حمرين"
        >
          <button
            type="button"
            className={effectiveMode === 'live' ? 'filter-tab filter-tab--active' : 'filter-tab'}
            aria-pressed={effectiveMode === 'live'}
            onClick={() => setPeriodMode('live')}
          >
            آخر قراءات حمرين (المباشر)
          </button>
          <button
            type="button"
            className={effectiveMode === 'scene' ? 'filter-tab filter-tab--active' : 'filter-tab'}
            aria-pressed={effectiveMode === 'scene'}
            disabled={!selectedSceneDate}
            onClick={() => setPeriodMode('scene')}
          >
            30 يوماً حتى تاريخ المشهد
          </button>
        </div>
      </div>

      {rainResource.status === 'loading' ? (
        <LoadingPanel
          label="جارٍ تحميل سجل أمطار حوض حمرين..."
          isSlowWake={rainResource.isSlowWake}
          onRetry={rainResource.retry}
        />
      ) : rainResource.status === 'error' && rainResource.error ? (
        <ErrorPanel
          title="تعذّر تحميل بيانات أمطار حمرين"
          error={rainResource.error}
          onRetry={rainResource.retry}
        />
      ) : rainData && summary && series ? (
        <>
          <p className="prose-text">
            {summary.peak_17d_in_prior_14d_mm !== null ? (
              <>
                أعلى مجموع لمدة{' '}
                <bdi className="ltr-inline" dir="ltr">
                  {rollingDays}
                </bdi>{' '}
                يوماً خلال الـ{' '}
                <bdi className="ltr-inline" dir="ltr">
                  {lookbackDays}
                </bdi>{' '}
                يوماً السابقة بلغ{' '}
                <strong className="tabular-nums">{peakLabel}</strong>، العتبة{' '}
                <strong className="tabular-nums">
                  <bdi className="ltr-inline" dir="ltr">
                    {thresholdMm}
                  </bdi>{' '}
                  ملم
                </strong>
                .
              </>
            ) : (
              <>
                أعلى مجموع لمدة{' '}
                <bdi className="ltr-inline" dir="ltr">
                  {rollingDays}
                </bdi>{' '}
                يوماً خلال الـ{' '}
                <bdi className="ltr-inline" dir="ltr">
                  {lookbackDays}
                </bdi>{' '}
                يوماً السابقة: <strong>{UNAVAILABLE_LABEL_AR}</strong> (العتبة{' '}
                <bdi className="ltr-inline" dir="ltr">
                  {thresholdMm}
                </bdi>{' '}
                ملم).
              </>
            )}
          </p>

          <p className="rain-meta-line">
            <span>
              الفترة المعروضة:{' '}
              <bdi className="ltr-inline" dir="ltr">
                {formatIsoDate(series.periodFrom) ?? series.periodFrom}
              </bdi>{' '}
              إلى{' '}
              <bdi className="ltr-inline" dir="ltr">
                {formatIsoDate(series.periodTo) ?? series.periodTo}
              </bdi>{' '}
              (<bdi className="ltr-inline" dir="ltr">{series.totalCalendarDays}</bdi> يوماً)
            </span>
            <span>
              الموقع: {rainData.location.name_ar} (
              <bdi className="ltr-inline" dir="ltr">
                {rainData.location.lat.toFixed(2)}°N, {rainData.location.lon.toFixed(2)}°E
              </bdi>
              )
            </span>
            <span>الوحدة: ملم</span>
          </p>

          {!summary.data_available ? (
            <div className="home-notice home-notice--rain" role="status">
              <div className="home-notice__header">
                <Icon name="rain" size={18} />
                <span>
                  {summary.is_active
                    ? 'تنبيه: بيانات أمطار حمرين غير محدّثة (حالة الترقّب مفعّلة بقراءة سابقة)'
                    : 'بيانات أمطار حمرين غير متوفرة أو غير محدّثة'}
                </span>
              </div>
              <p className="home-notice__body">
                {formatRainUnavailableReasonAr(summary.data_unavailable_reason)}{' '}
                {summary.is_active
                  ? 'بلغت القراءات المسجّلة سابقاً عتبة 100 ملم، لكن القراءات الأحدث غير مكتملة أو متأخرة.'
                  : 'غياب قراءات الأمطار لا يعني أنها صفر أو دون العتبة.'}
              </p>
              {summary.latest_rain_date ? (
                <p className="home-notice__meta">
                  أحدث يوم مطر مسجّل:{' '}
                  <bdi className="ltr-inline" dir="ltr">
                    {formatIsoDate(summary.latest_rain_date)}
                  </bdi>
                  {summary.rain_age_days !== null ? (
                    <>
                      {' '}
                      (قبل <bdi className="ltr-inline" dir="ltr">{summary.rain_age_days}</bdi> أيام)
                    </>
                  ) : null}
                  .
                </p>
              ) : null}
            </div>
          ) : null}

          {series.missingDaysCount > 0 || summary.missing_days_in_window > 0 ? (
            <div className="rain-missing-notice" role="status">
              <Icon name="info" size={16} />
              <span>
                أيام مفقودة في الفترة المعروضة:{' '}
                <strong className="tabular-nums">
                  <bdi className="ltr-inline" dir="ltr">
                    {series.missingDaysCount}
                  </bdi>
                </strong>{' '}
                من أصل{' '}
                <bdi className="ltr-inline" dir="ltr">
                  {series.totalCalendarDays}
                </bdi>{' '}
                يوماً — تظهر كفجوات مخطّطة وليست <bdi className="ltr-inline" dir="ltr">0</bdi> ملم.
                {summary.data_available && summary.missing_days_in_window > 0
                  ? ' (ضمن نافذة الـ 17 يوماً المتاحة، تُجمع الأيام المفقودة القليلة كـ 0.0 ملم في المجموع التراكمي فقط وفق قاعدة التوفر، وتبقى مفقودة في القراءة اليومية.)'
                  : ''}
              </span>
            </div>
          ) : null}

          {series.points.length === 0 ? (
            <div className="home-notice home-notice--stale" role="status">
              <div className="home-notice__header">
                <Icon name="rain" size={18} />
                <span>لا توجد قراءات أمطار مسجّلة لهذه الفترة</span>
              </div>
              <p className="home-notice__body">
                لم تُسجّل بيانات أمطار لحوض حمرين في هذا النطاق. غياب القراءات لا يعني جفاف الحوض أو
                أمان المياه.
              </p>
            </div>
          ) : (
            <div className="rain-chart-frame">
              <svg
                className="rain-chart-svg"
                viewBox={`0 0 ${CHART_WIDTH} ${CHART_HEIGHT}`}
                role="group"
                aria-label={`مخطط أمطار حوض حمرين اليومية والمجموع التراكمي لـ ${rollingDays} يوماً بالملليمتر من ${series.periodFrom} إلى ${series.periodTo}. أيام مسجّلة: ${series.recordedDaysCount}، أيام مفقودة: ${series.missingDaysCount}.`}
              >
                <defs>
                  <pattern
                    id={patternId}
                    width="8"
                    height="8"
                    patternUnits="userSpaceOnUse"
                    patternTransform="rotate(45)"
                  >
                    <rect width="8" height="8" fill="#ECF1F7" />
                    <line x1="0" y1="0" x2="0" y2="8" stroke="#8F9699" strokeWidth="1.5" />
                  </pattern>
                </defs>

                {/* Horizontal gridlines + Y-axis labels in mm */}
                {yTicks.map((tickMm) => {
                  const y = scaleY(tickMm, series.yAxisMaxMm);
                  return (
                    <g key={tickMm}>
                      <line
                        x1={MARGIN_LEFT}
                        x2={CHART_WIDTH - MARGIN_RIGHT}
                        y1={y}
                        y2={y}
                        stroke={tickMm === 0 ? '#8F9699' : '#DCE4E7'}
                        strokeWidth={tickMm === 0 ? 1.25 : 1}
                      />
                      <text
                        x={MARGIN_LEFT - 8}
                        y={y + 4}
                        textAnchor="end"
                        className="rain-axis-label"
                      >
                        {tickMm}
                      </text>
                    </g>
                  );
                })}

                {/* Explicit Y-axis unit label */}
                <text x={MARGIN_LEFT - 8} y={MARGIN_TOP - 12} textAnchor="end" className="rain-axis-unit">
                  ملم
                </text>

                {/* 100 mm watch threshold line */}
                {(() => {
                  const thresholdY = scaleY(thresholdMm, series.yAxisMaxMm);
                  const pillW = 74;
                  const pillH = 18;
                  const pillX = MARGIN_LEFT + 6;
                  const pillY = Math.max(MARGIN_TOP + 2, thresholdY - pillH - 3);
                  return (
                    <g data-testid="rain-threshold-line">
                      <line
                        x1={MARGIN_LEFT}
                        x2={CHART_WIDTH - MARGIN_RIGHT}
                        y1={thresholdY}
                        y2={thresholdY}
                        stroke="#8F5B08"
                        strokeWidth="1.75"
                        strokeDasharray="6 4"
                      />
                      <rect
                        x={pillX}
                        y={pillY}
                        width={pillW}
                        height={pillH}
                        rx="3"
                        fill="#FFFFFF"
                        stroke="#8F5B08"
                        strokeWidth="0.75"
                      />
                      <text
                        x={pillX + pillW / 2}
                        y={pillY + 12.5}
                        textAnchor="middle"
                        className="rain-threshold-label"
                      >
                        {`عتبة ${thresholdMm} ملم`}
                      </text>
                    </g>
                  );
                })()}

                {/* Daily bars, zero baseline markers, and visibly hatched missing-day slots */}
                {(() => {
                  const slotWidth = PLOT_WIDTH / series.points.length;
                  const barWidth = Math.max(4, Math.min(20, slotWidth * 0.68));
                  const baselineY = MARGIN_TOP + PLOT_HEIGHT;

                  return series.points.map((point, index) => {
                    const slotX = MARGIN_LEFT + index * slotWidth;
                    const barX = slotX + (slotWidth - barWidth) / 2;
                    const isFocused = selectedDayIndex === index;

                    if (point.status === 'missing') {
                      return (
                        <g key={point.date}>
                          <rect
                            x={barX}
                            y={MARGIN_TOP + 1}
                            width={barWidth}
                            height={PLOT_HEIGHT - 2}
                            fill={`url(#${patternId})`}
                            stroke={isFocused ? '#0B4F5C' : '#8F9699'}
                            strokeWidth={isFocused ? 1.5 : 1}
                            strokeDasharray="3 2"
                            data-rain-date={point.date}
                            data-rain-status="missing"
                          >
                            <title>{`${point.date}: بيانات مفقودة (غير متوفرة — ليست 0 ملم)`}</title>
                          </rect>
                          <line
                            x1={barX + 2}
                            x2={barX + barWidth - 2}
                            y1={baselineY - 6}
                            y2={baselineY - 6}
                            stroke="#63696E"
                            strokeWidth="1.5"
                          />
                        </g>
                      );
                    }

                    const dailyVal = point.dailyMm ?? 0;
                    if (dailyVal === 0) {
                      return (
                        <rect
                          key={point.date}
                          x={barX}
                          y={baselineY - 3}
                          width={barWidth}
                          height={3}
                          fill={isFocused ? '#0B4F5C' : '#385B6E'}
                          data-rain-date={point.date}
                          data-rain-status="zero"
                        >
                          <title>{`${point.date}: 0.0 ملم (مسجّل)`}</title>
                        </rect>
                      );
                    }

                    const barTopY = scaleY(dailyVal, series.yAxisMaxMm);
                    const barHeight = Math.max(4, baselineY - barTopY);

                    return (
                      <rect
                        key={point.date}
                        x={barX}
                        y={baselineY - barHeight}
                        width={barWidth}
                        height={barHeight}
                        rx="1.5"
                        fill={isFocused ? '#083A44' : '#0B4F5C'}
                        data-rain-date={point.date}
                        data-rain-status="recorded"
                      >
                        <title>{`${point.date}: ${dailyVal.toFixed(1)} ملم`}</title>
                      </rect>
                    );
                  });
                })()}

                {/* 17-day rolling sum curve (segmented cleanly; gaps wherever rolling_17d_mm is null) */}
                {(() => {
                  const slotWidth = PLOT_WIDTH / series.points.length;

                  return series.rollingSegments.map((segment, segIndex) => {
                    const polyPoints = segment
                      .map((pt) => {
                        const cx = MARGIN_LEFT + pt.index * slotWidth + slotWidth / 2;
                        const cy = scaleY(pt.rolling17dMm, series.yAxisMaxMm);
                        return `${cx.toFixed(1)},${cy.toFixed(1)}`;
                      })
                      .join(' ');

                    return (
                      <g key={segIndex} data-testid="rain-rolling-segment">
                        {segment.length > 1 ? (
                          <polyline
                            fill="none"
                            stroke="#8F5B08"
                            strokeWidth="2.25"
                            strokeLinejoin="round"
                            strokeLinecap="round"
                            points={polyPoints}
                          />
                        ) : null}
                        {segment.map((pt) => {
                          const cx = MARGIN_LEFT + pt.index * slotWidth + slotWidth / 2;
                          const cy = scaleY(pt.rolling17dMm, series.yAxisMaxMm);
                          const isFocused = selectedDayIndex === pt.index;
                          return (
                            <circle
                              key={pt.date}
                              cx={cx}
                              cy={cy}
                              r={isFocused ? 4.5 : 2.75}
                              fill={isFocused ? '#0B4F5C' : '#8F5B08'}
                              stroke="#FFFFFF"
                              strokeWidth="1"
                            />
                          );
                        })}
                      </g>
                    );
                  });
                })()}

                {/* X-axis calendar date ticks */}
                {xTickIndices.map((idx) => {
                  const slotWidth = PLOT_WIDTH / series.points.length;
                  const cx = MARGIN_LEFT + idx * slotWidth + slotWidth / 2;
                  const dateLabel = formatShortDateTick(series.points[idx]?.date ?? '');
                  return (
                    <g key={idx}>
                      <line
                        x1={cx}
                        x2={cx}
                        y1={MARGIN_TOP + PLOT_HEIGHT}
                        y2={MARGIN_TOP + PLOT_HEIGHT + 5}
                        stroke="#8F9699"
                        strokeWidth="1"
                      />
                      <text
                        x={cx}
                        y={MARGIN_TOP + PLOT_HEIGHT + 22}
                        textAnchor="middle"
                        className="rain-axis-label"
                      >
                        {dateLabel}
                      </text>
                    </g>
                  );
                })}

                {/* Transparent interactive overlay slots for keyboard & pointer day inspection */}
                {(() => {
                  const slotWidth = PLOT_WIDTH / series.points.length;
                  return series.points.map((point, index) => {
                    const slotX = MARGIN_LEFT + index * slotWidth;
                    const daySummaryLabel =
                      point.status === 'missing'
                        ? `${point.date}: قراءة يومية مفقودة، غير متوفرة`
                        : `${point.date}: ${point.dailyMm?.toFixed(1)} ملم يومياً${
                            point.rolling17dMm !== null
                              ? `، مجموع 17 يوماً ${point.rolling17dMm.toFixed(1)} ملم`
                              : '، مجموع 17 يوماً غير متوفر'
                          }`;

                    return (
                      <rect
                        key={`hit-${point.date}`}
                        x={slotX}
                        y={MARGIN_TOP}
                        width={slotWidth}
                        height={PLOT_HEIGHT}
                        fill="transparent"
                        className="rain-hit-slot"
                        tabIndex={0}
                        role="button"
                        aria-label={daySummaryLabel}
                        onMouseEnter={() => selectDayIndex(index)}
                        onFocus={() => selectDayIndex(index)}
                        onClick={() => selectDayIndex(index)}
                        onKeyDown={(event) => {
                          if (event.key === 'Enter' || event.key === ' ') {
                            event.preventDefault();
                            selectDayIndex(index);
                          } else if (event.key === 'ArrowLeft') {
                            event.preventDefault();
                            selectDayIndex((selectedDayIndex ?? 0) + 1);
                          } else if (event.key === 'ArrowRight') {
                            event.preventDefault();
                            selectDayIndex((selectedDayIndex ?? 0) - 1);
                          }
                        }}
                      />
                    );
                  });
                })()}
              </svg>

              {selectedPoint ? (
                <div className="rain-inspector" aria-live="polite">
                  <span className="rain-inspector__item">
                    اليوم المحدد:{' '}
                    <strong className="tabular-nums">
                      <bdi className="ltr-inline" dir="ltr">
                        {selectedPoint.date}
                      </bdi>
                    </strong>
                  </span>
                  <span className="rain-inspector__item">
                    الأمطار اليومية:{' '}
                    {selectedPoint.status === 'missing' ? (
                      <strong className="rain-inspector__missing">
                        بيانات مفقودة (غير متوفرة — ليست 0 ملم)
                      </strong>
                    ) : (
                      <strong className="tabular-nums">
                        {formatRainMm(selectedPoint.dailyMm)}
                      </strong>
                    )}
                  </span>
                  <span className="rain-inspector__item">
                    مجموع <bdi className="ltr-inline" dir="ltr">{rollingDays}</bdi> يوماً:{' '}
                    <strong className="tabular-nums">
                      {formatRainMm(selectedPoint.rolling17dMm)}
                    </strong>
                  </span>
                </div>
              ) : null}

              <div className="rain-legend" aria-label="دليل مخطط الأمطار">
                <span className="rain-legend__item">
                  <span className="rain-swatch rain-swatch--bar" aria-hidden="true" />
                  <span>أمطار يومية مسجّلة (ملم)</span>
                </span>
                <span className="rain-legend__item">
                  <span className="rain-swatch rain-swatch--zero" aria-hidden="true" />
                  <span>يوم جاف مسجّل (<bdi className="ltr-inline" dir="ltr">0.0</bdi> ملم)</span>
                </span>
                <span className="rain-legend__item">
                  <span className="rain-swatch rain-swatch--missing" aria-hidden="true">
                    <svg width="14" height="12" viewBox="0 0 14 12" aria-hidden="true">
                      <line x1="0" y1="12" x2="12" y2="0" stroke="#8F9699" strokeWidth="1.5" />
                      <line x1="6" y1="12" x2="14" y2="4" stroke="#8F9699" strokeWidth="1.5" />
                      <line x1="0" y1="6" x2="6" y2="0" stroke="#8F9699" strokeWidth="1.5" />
                    </svg>
                  </span>
                  <span>يوم مفقود (غير متوفر — ليس <bdi className="ltr-inline" dir="ltr">0</bdi> ملم)</span>
                </span>
                <span className="rain-legend__item">
                  <span className="rain-swatch rain-swatch--rolling" aria-hidden="true" />
                  <span>مجموع <bdi className="ltr-inline" dir="ltr">{rollingDays}</bdi> يوماً (ملم)</span>
                </span>
                <span className="rain-legend__item">
                  <span className="rain-swatch rain-swatch--threshold" aria-hidden="true" />
                  <span>عتبة الترقّب (<bdi className="ltr-inline" dir="ltr">{thresholdMm}</bdi> ملم)</span>
                </span>
              </div>
            </div>
          )}

          {series.points.length > 0 ? (
            <details
              className="rain-table-details"
              onToggle={(event) => setTableOpen(event.currentTarget.open)}
            >
              <summary className="rain-table-summary">
                عرض جدول القراءات اليومية (
                <bdi className="ltr-inline" dir="ltr">
                  {series.totalCalendarDays}
                </bdi>{' '}
                يوماً)
              </summary>
              {tableOpen ? (
                <div className="table-scroll">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th scope="col">التاريخ</th>
                        <th scope="col">الأمطار اليومية (ملم)</th>
                        <th scope="col">
                          مجموع <bdi className="ltr-inline" dir="ltr">{rollingDays}</bdi> يوماً (ملم)
                        </th>
                        <th scope="col">حالة القراءة</th>
                      </tr>
                    </thead>
                    <tbody>
                      {[...series.points].reverse().map((point) => (
                        <tr key={point.date}>
                          <td className="tabular-nums">
                            <bdi className="ltr-inline" dir="ltr">
                              {point.date}
                            </bdi>
                          </td>
                          <td className="tabular-nums">
                            {point.status === 'missing'
                              ? 'مفقودة (غير متوفرة)'
                              : formatRainMm(point.dailyMm)}
                          </td>
                          <td className="tabular-nums">{formatRainMm(point.rolling17dMm)}</td>
                          <td>
                            {point.status === 'missing'
                              ? 'مفقودة — ليست 0 ملم'
                              : point.source ?? 'مسجّلة'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : null}
            </details>
          ) : null}
        </>
      ) : null}
    </section>
  );
}
