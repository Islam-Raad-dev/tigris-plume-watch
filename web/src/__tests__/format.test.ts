import { describe, expect, it } from 'vitest';
import {
  formatAgeDaysAr,
  formatBaghdadDate,
  formatBaghdadDateTime,
  formatHoursRange,
  formatIsoDate,
  formatPercent,
  formatRainMm,
  UNAVAILABLE_LABEL_AR,
} from '../utils/format';

const ARABIC_INDIC_DIGITS = /[\u0660-\u0669\u06F0-\u06F9]/;

describe('Date, Baghdad timezone, Arabic age, and Western-digit number formatters', () => {
  it('converts UTC timestamps to Asia/Baghdad (UTC+3) with Western digits including day rollover', () => {
    const apr05 = formatBaghdadDateTime('2026-04-05T08:00:40.801000Z');
    expect(apr05).toBe('2026-04-05 11:00');
    expect(apr05).not.toMatch(ARABIC_INDIC_DIGITS);

    // 22:30 UTC on Apr 4 is 01:30 next day (Apr 5) in Asia/Baghdad (+03:00)
    expect(formatBaghdadDateTime('2026-04-04T22:30:00Z')).toBe('2026-04-05 01:30');
    expect(formatBaghdadDate('2026-04-04T22:30:00Z')).toBe('2026-04-05');
    expect(formatBaghdadDateTime(null)).toBeNull();
    expect(formatBaghdadDateTime('not-a-date')).toBeNull();
    expect(formatIsoDate('2026-04-05')).toBe('2026-04-05');
    expect(formatIsoDate(null)).toBeNull();
  });

  it('formats scene age in Arabic matching backend phrasing with Western digits', () => {
    expect(formatAgeDaysAr(0)).toBe('اليوم');
    expect(formatAgeDaysAr(1)).toBe('قبل يوم واحد');
    expect(formatAgeDaysAr(2)).toBe('قبل يومين');
    expect(formatAgeDaysAr(3)).toBe('قبل 3 أيام');
    expect(formatAgeDaysAr(9)).toBe('قبل 9 أيام');
    expect(formatAgeDaysAr(10)).toBe('قبل 10 أيام');
    expect(formatAgeDaysAr(11)).toBe('قبل 11 يوماً');
    expect(formatAgeDaysAr(null)).toBeNull();
    expect(formatAgeDaysAr(undefined)).toBeNull();
  });

  it('formats percentages, rainfall (never null as 0.0), and hour ranges with Western digits', () => {
    expect(formatPercent(0.9333)).toBe('93%');
    expect(formatPercent(1)).toBe('100%');
    expect(formatPercent(null)).toBe(UNAVAILABLE_LABEL_AR);

    expect(formatRainMm(204.3)).toBe('204.3 ملم');
    expect(formatRainMm(0)).toBe('0.0 ملم');
    expect(formatRainMm(null)).toBe(UNAVAILABLE_LABEL_AR);
    expect(formatRainMm(undefined)).toBe(UNAVAILABLE_LABEL_AR);
    expect(formatRainMm(Number.NaN)).toBe(UNAVAILABLE_LABEL_AR);

    expect(formatHoursRange(17.5, 29.2)).toBe('17.5–29.2');
  });
});
