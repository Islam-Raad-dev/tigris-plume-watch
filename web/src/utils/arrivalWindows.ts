import type { EtaStationResponse, StatusResponse } from '../api/types';
import { formatBaghdadDate, formatBaghdadDateTime } from './format';

const DEFAULT_EXPIRED_NOTICE_AR =
  'انتهت نطاقات زمن الوصول التقديرية المحسوبة من هذه الصورة الفضائية قبل تاريخ هذا التقييم، وهذا لا يعني أن النهر آمن؛ يُرجى الاعتماد على الفحص الميداني.';

export type HomeArrivalWindowView =
  | { readonly kind: 'hidden' }
  | {
      readonly kind: 'expired';
      readonly noticeAr: string;
      readonly disclaimerAr: string;
    }
  | {
      readonly kind: 'active';
      readonly stations: readonly EtaStationResponse[];
      readonly expiredCount: number;
      readonly disclaimerAr: string;
    };

export function formatBaghdadArrivalTimestamp(
  isoTimestamp: string | null | undefined,
): string | null {
  return formatBaghdadDateTime(isoTimestamp);
}

/**
 * Mirrors backend ADR-014 date-level expiry (`end_bgd.date() < as_of_date`) as a defensive
 * client-side safeguard so an expired arrival window is never rendered on Home.
 */
export function isArrivalStationExpired(
  station: EtaStationResponse,
  asOfDate: string,
): boolean {
  if (!station.estimated_arrival_end_baghdad) {
    return false;
  }
  const endDateBaghdad = formatBaghdadDate(station.estimated_arrival_end_baghdad);
  if (!endDateBaghdad) {
    return false;
  }
  return endDateBaghdad < asOfDate;
}

export type ArrivalWindowSource = Pick<StatusResponse, 'state' | 'eta' | 'as_of_date'>;

/**
 * Resolves arrival window presentation (`FRONTEND_PRD.md` §5, `ADR-015 #5`, `Q-05`):
 * - NEVER shows arrival windows outside `CHECK_NOW`.
 * - NEVER shows expired station windows; when all windows are expired, returns the backend
 *   non-safety expiry notice without listing stations.
 */
export function resolveHomeArrivalWindows(status: ArrivalWindowSource): HomeArrivalWindowView {
  if (status.state !== 'CHECK_NOW') {
    return { kind: 'hidden' };
  }

  const eta = status.eta;
  if (!eta) {
    return { kind: 'hidden' };
  }

  const nonExpiredStations = eta.stations.filter(
    (station) => !isArrivalStationExpired(station, status.as_of_date),
  );
  const clientFilteredCount = eta.stations.length - nonExpiredStations.length;

  if (eta.all_expired || nonExpiredStations.length === 0) {
    return {
      kind: 'expired',
      noticeAr: eta.expired_notice_ar ?? DEFAULT_EXPIRED_NOTICE_AR,
      disclaimerAr: eta.disclaimer_ar,
    };
  }

  return {
    kind: 'active',
    stations: nonExpiredStations,
    expiredCount: eta.expired_count + clientFilteredCount,
    disclaimerAr: eta.disclaimer_ar,
  };
}
