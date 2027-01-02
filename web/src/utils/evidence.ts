import { UNAVAILABLE_LABEL_AR } from './format';

/**
 * Formats Sentinel-2 platform identifiers cleanly in LTR text (e.g. `sentinel-2c` -> `Sentinel-2C`).
 */
export function formatPlatformLabel(platform: string | null | undefined): string {
  if (!platform) {
    return UNAVAILABLE_LABEL_AR;
  }
  const normalized = platform.trim().toLowerCase();
  if (normalized === 'sentinel-2a') {
    return 'Sentinel-2A';
  }
  if (normalized === 'sentinel-2b') {
    return 'Sentinel-2B';
  }
  if (normalized === 'sentinel-2c') {
    return 'Sentinel-2C';
  }
  return platform;
}

/**
 * Formats a numeric optical metric with fixed decimals using Western digits.
 * Null or non-finite values are NEVER rendered as `0`.
 */
export function formatMetricDecimal(
  value: number | null | undefined,
  decimals = 3,
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return UNAVAILABLE_LABEL_AR;
  }
  return value.toFixed(decimals);
}

/**
 * Formats a percentage value already in the 0..100 range (such as `cloud` or `darkening_pct`).
 * Null or non-finite values are NEVER rendered as `0%`.
 */
export function formatAlreadyPercent(
  value: number | null | undefined,
  decimals = 1,
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return UNAVAILABLE_LABEL_AR;
  }
  return `${value.toFixed(decimals)}%`;
}

/**
 * Clamps a 0..1 fraction into a 0..100 CSS percentage for visual width gauges.
 */
export function toGaugePercent(fraction: number | null | undefined): number | null {
  if (fraction === null || fraction === undefined || !Number.isFinite(fraction)) {
    return null;
  }
  return Math.max(0, Math.min(100, fraction * 100));
}
