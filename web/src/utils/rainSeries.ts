import type { RainDayItem, RainHistoryResponse } from '../api/types';

const ISO_DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;
const MAX_CALENDAR_DAYS = 400;

export type RainPointStatus = 'recorded' | 'missing';
export type RainMissingKind = 'none' | 'null_value' | 'omitted_date' | 'trailing_outdated';

export interface RainCalendarPoint {
  date: string;
  status: RainPointStatus;
  missingKind: RainMissingKind;
  dailyMm: number | null;
  rolling17dMm: number | null;
  source: string | null;
}

export interface RainRollingSegmentPoint {
  index: number;
  date: string;
  rolling17dMm: number;
}

export interface RainChartSeries {
  periodFrom: string;
  periodTo: string;
  points: RainCalendarPoint[];
  rollingSegments: RainRollingSegmentPoint[][];
  totalCalendarDays: number;
  recordedDaysCount: number;
  missingDaysCount: number;
  zeroMmDaysCount: number;
  maxDailyMm: number;
  maxRollingMm: number;
  yAxisMaxMm: number;
}

function parseUtcIsoDate(isoDate: string): Date | null {
  const match = ISO_DATE_RE.exec(isoDate.trim());
  if (!match) {
    return null;
  }
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const date = new Date(Date.UTC(year, month - 1, day));
  if (
    date.getUTCFullYear() !== year ||
    date.getUTCMonth() !== month - 1 ||
    date.getUTCDate() !== day
  ) {
    return null;
  }
  return date;
}

function formatUtcIsoDate(date: Date): string {
  const y = String(date.getUTCFullYear()).padStart(4, '0');
  const m = String(date.getUTCMonth() + 1).padStart(2, '0');
  const d = String(date.getUTCDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

/**
 * Shifts an ISO date (`YYYY-MM-DD`) by `deltaDays` strictly in UTC without local DST drift.
 */
export function shiftIsoDate(isoDate: string, deltaDays: number): string | null {
  const parsed = parseUtcIsoDate(isoDate);
  if (!parsed) {
    return null;
  }
  parsed.setUTCDate(parsed.getUTCDate() + deltaDays);
  return formatUtcIsoDate(parsed);
}

function computeNiceYMax(rawMax: number): number {
  const minFloor = Math.max(rawMax, 120);
  if (minFloor <= 120) {
    return 120;
  }
  if (minFloor <= 160) {
    return 160;
  }
  if (minFloor <= 220) {
    return 240;
  }
  return Math.ceil(minFloor / 50) * 50;
}

/**
 * Builds a complete daily calendar rainfall series (`Q-01`, `F3.2`):
 * - Every calendar day from `periodFrom` to `periodTo` is represented explicitly.
 * - Omitted dates, trailing outdated dates (between `to_date` and `summary.as_of_date` on
 *   live default responses), and rows with `mm === null` are marked `status: 'missing'`
 *   with `dailyMm: null` — NEVER coerced to `0`.
 * - The 17-day rolling sum curve is split into separate segments wherever `rolling_17d_mm`
 *   is `null`, preventing misleading drops to zero across unavailable windows.
 */
export function buildCalendarRainSeries(
  rain: RainHistoryResponse,
  options: { includeTrailingAsOf?: boolean } = {},
): RainChartSeries {
  const { includeTrailingAsOf = false } = options;

  const daysByDate = new Map<string, RainDayItem>();
  for (const item of rain.days) {
    daysByDate.set(item.date, item);
  }

  const firstDayDate = rain.days[0]?.date ?? null;
  const lastDayDate = rain.days[rain.days.length - 1]?.date ?? null;
  const baseFrom = rain.from_date ?? firstDayDate ?? rain.summary.as_of_date;
  const baseTo = rain.to_date ?? lastDayDate ?? rain.summary.as_of_date;

  const periodFrom = baseFrom;
  const periodTo =
    includeTrailingAsOf && rain.summary.as_of_date > baseTo ? rain.summary.as_of_date : baseTo;

  const startDateObj = parseUtcIsoDate(periodFrom);
  const endDateObj = parseUtcIsoDate(periodTo);

  const points: RainCalendarPoint[] = [];
  const rollingSegments: RainRollingSegmentPoint[][] = [];
  let currentSegment: RainRollingSegmentPoint[] = [];

  let recordedDaysCount = 0;
  let missingDaysCount = 0;
  let zeroMmDaysCount = 0;
  let maxDailyMm = 0;
  let maxRollingMm = 0;

  if (startDateObj && endDateObj && startDateObj.getTime() <= endDateObj.getTime()) {
    const cursor = new Date(startDateObj.getTime());
    let step = 0;

    while (cursor.getTime() <= endDateObj.getTime() && step < MAX_CALENDAR_DAYS) {
      const iso = formatUtcIsoDate(cursor);
      const row = daysByDate.get(iso);

      const hasValidDaily =
        row !== undefined && row.mm !== null && Number.isFinite(row.mm);
      const hasValidRolling =
        row !== undefined &&
        row.rolling_17d_mm !== null &&
        Number.isFinite(row.rolling_17d_mm);

      let missingKind: RainMissingKind = 'none';
      if (!hasValidDaily) {
        if (row !== undefined) {
          missingKind = 'null_value';
        } else if (includeTrailingAsOf && iso > baseTo) {
          missingKind = 'trailing_outdated';
        } else {
          missingKind = 'omitted_date';
        }
      }

      const dailyMm = hasValidDaily ? (row.mm as number) : null;
      const rolling17dMm = hasValidRolling ? (row.rolling_17d_mm as number) : null;

      if (dailyMm !== null) {
        recordedDaysCount += 1;
        if (dailyMm === 0) {
          zeroMmDaysCount += 1;
        }
        if (dailyMm > maxDailyMm) {
          maxDailyMm = dailyMm;
        }
      } else {
        missingDaysCount += 1;
      }

      if (rolling17dMm !== null) {
        if (rolling17dMm > maxRollingMm) {
          maxRollingMm = rolling17dMm;
        }
        currentSegment.push({
          index: points.length,
          date: iso,
          rolling17dMm,
        });
      } else if (currentSegment.length > 0) {
        rollingSegments.push(currentSegment);
        currentSegment = [];
      }

      points.push({
        date: iso,
        status: dailyMm !== null ? 'recorded' : 'missing',
        missingKind,
        dailyMm,
        rolling17dMm,
        source: row?.source ?? null,
      });

      cursor.setUTCDate(cursor.getUTCDate() + 1);
      step += 1;
    }

    if (currentSegment.length > 0) {
      rollingSegments.push(currentSegment);
    }
  }

  const rawMax = Math.max(rain.threshold_mm * 1.15, maxDailyMm, maxRollingMm);

  return {
    periodFrom,
    periodTo,
    points,
    rollingSegments,
    totalCalendarDays: points.length,
    recordedDaysCount,
    missingDaysCount,
    zeroMmDaysCount,
    maxDailyMm,
    maxRollingMm,
    yAxisMaxMm: computeNiceYMax(rawMax),
  };
}
