export const BAGHDAD_TIME_ZONE = 'Asia/Baghdad';
export const UNAVAILABLE_LABEL_AR = 'غير متوفرة';

const baghdadPartsFormatter = new Intl.DateTimeFormat('en-US', {
  timeZone: BAGHDAD_TIME_ZONE,
  numberingSystem: 'latn',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  hour12: false,
});

function parseDateInput(value: string | Date | null | undefined): Date | null {
  if (value === null || value === undefined) {
    return null;
  }
  const date = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(date.getTime())) {
    return null;
  }
  return date;
}

function getBaghdadParts(date: Date): Record<string, string> {
  const parts: Record<string, string> = {};
  for (const part of baghdadPartsFormatter.formatToParts(date)) {
    if (part.type !== 'literal') {
      parts[part.type] = part.value;
    }
  }
  // Normalize midnight "24" from some ICU locales to "00"
  if (parts.hour === '24') {
    parts.hour = '00';
  }
  return parts;
}

/**
 * Formats a UTC ISO-8601 timestamp or Date into `YYYY-MM-DD HH:MM` in Asia/Baghdad (UTC+3),
 * strictly using Western digits (0-9).
 */
export function formatBaghdadDateTime(value: string | Date | null | undefined): string | null {
  const date = parseDateInput(value);
  if (!date) {
    return null;
  }
  const parts = getBaghdadParts(date);
  return `${parts.year}-${parts.month}-${parts.day} ${parts.hour}:${parts.minute}`;
}

/**
 * Formats a UTC ISO-8601 timestamp or Date into `YYYY-MM-DD` in Asia/Baghdad (UTC+3),
 * strictly using Western digits (0-9).
 */
export function formatBaghdadDate(value: string | Date | null | undefined): string | null {
  const date = parseDateInput(value);
  if (!date) {
    return null;
  }
  const parts = getBaghdadParts(date);
  return `${parts.year}-${parts.month}-${parts.day}`;
}

/**
 * Formats an ISO date string (`YYYY-MM-DD`) cleanly with Western digits.
 */
export function formatIsoDate(value: string | null | undefined): string | null {
  if (!value) {
    return null;
  }
  const trimmed = value.trim();
  if (/^\d{4}-\d{2}-\d{2}$/.test(trimmed)) {
    return trimmed;
  }
  return formatBaghdadDate(trimmed);
}

/**
 * Formats scene age in days matching backend Arabic phrasing (`backend/src/tpw/rules/advisory.py`)
 * with Western digits (0-9).
 */
export function formatAgeDaysAr(ageDays: number | null | undefined): string | null {
  if (ageDays === null || ageDays === undefined || !Number.isFinite(ageDays)) {
    return null;
  }
  const days = Math.max(0, Math.trunc(ageDays));
  if (days === 0) {
    return 'اليوم';
  }
  if (days === 1) {
    return 'قبل يوم واحد';
  }
  if (days === 2) {
    return 'قبل يومين';
  }
  if (days >= 3 && days <= 10) {
    return `قبل ${days} أيام`;
  }
  return `قبل ${days} يوماً`;
}

/**
 * Formats a fraction (0..1) as an integer percentage using Western digits (e.g. `0.9333` -> `93%`).
 */
export function formatPercent(fraction: number | null | undefined): string {
  if (fraction === null || fraction === undefined || !Number.isFinite(fraction)) {
    return UNAVAILABLE_LABEL_AR;
  }
  return `${Math.round(fraction * 100)}%`;
}

/**
 * Formats rainfall in millimetres using Western digits. Null/missing values are NEVER
 * formatted as `0.0 ملم`.
 */
export function formatRainMm(mm: number | null | undefined): string {
  if (mm === null || mm === undefined || !Number.isFinite(mm)) {
    return UNAVAILABLE_LABEL_AR;
  }
  return `${mm.toFixed(1)} ملم`;
}

/**
 * Formats an approximate travel-time range in hours (Western digits, 1 decimal place).
 */
export function formatHoursRange(minHours: number, maxHours: number): string {
  return `${minHours.toFixed(1)}–${maxHours.toFixed(1)}`;
}

const RAIN_UNAVAILABLE_REASONS_AR: Record<string, string> = {
  NO_RAIN_DATA: 'لا تتوفر قراءات أمطار مسجّلة لحوض حمرين في هذه الفترة.',
  RAIN_DATA_OUTDATED: 'أحدث قراءة أمطار لحوض حمرين قديمة (أقدم من يومين).',
  RAIN_DATA_MOSTLY_MISSING: 'نسبة الأيام المفقودة في نافذة أمطار حمرين تتجاوز 20%.',
  RAIN_DATA_OUTDATED_AND_MISSING: 'قراءات أمطار حمرين غير محدّثة وغير مكتملة حالياً.',
};

/**
 * Translates backend `rain_status.data_unavailable_reason` codes into plain Arabic.
 */
export function formatRainUnavailableReasonAr(reason: string | null | undefined): string {
  if (!reason) {
    return 'بيانات أمطار حمرين غير متوفرة أو غير مكتملة حالياً.';
  }
  return (
    RAIN_UNAVAILABLE_REASONS_AR[reason] ??
    'بيانات أمطار حمرين غير متوفرة أو غير مكتملة حالياً.'
  );
}

