import type { AprilReplayResponse, ReplayDayResponse, RiskState } from '../api/types';
import { shiftIsoDate } from './rainSeries';

const MAX_REPLAY_DAYS = 62;

export type ReplayCalendarSlot =
  | {
      readonly kind: 'day';
      readonly date: string;
      readonly dayNumber: number;
      readonly day: ReplayDayResponse;
    }
  | {
      readonly kind: 'missing';
      readonly date: string;
      readonly dayNumber: number;
    };

function extractDayNumber(isoDate: string, fallbackIndex: number): number {
  const parts = isoDate.split('-');
  const parsed = Number(parts[2]);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : fallbackIndex + 1;
}

/**
 * Expands `AprilReplayResponse` across every calendar date from `start_date` to `end_date`
 * so any absent calendar day appears explicitly as `{ kind: 'missing' }`, visually and
 * semantically distinct from `STALE` (`C-09`, `FRONTEND_PRD.md` §5).
 */
export function buildReplaySlots(replay: AprilReplayResponse): ReplayCalendarSlot[] {
  const byDate = new Map<string, ReplayDayResponse>();
  for (const day of replay.days) {
    byDate.set(day.date, day);
  }

  const slots: ReplayCalendarSlot[] = [];
  let cursor: string | null = replay.start_date;
  let step = 0;

  while (cursor && cursor <= replay.end_date && step < MAX_REPLAY_DAYS) {
    const found = byDate.get(cursor);
    const dayNumber = extractDayNumber(cursor, step);
    if (found) {
      slots.push({
        kind: 'day',
        date: cursor,
        dayNumber,
        day: found,
      });
    } else {
      slots.push({
        kind: 'missing',
        date: cursor,
        dayNumber,
      });
    }
    cursor = shiftIsoDate(cursor, 1);
    step += 1;
  }

  return slots;
}

export function getShortReplayStateLabel(state: RiskState): string {
  switch (state) {
    case 'CHECK_NOW':
      return 'فحص فوري';
    case 'WATCH':
      return 'ترقّب';
    case 'NORMAL':
      return 'اعتيادي';
    case 'STALE':
      return 'بيانات قديمة';
  }
}

export function formatReplayObservationKindAr(
  kind: ReplayDayResponse['day_observation_kind'],
): string {
  switch (kind) {
    case 'new_valid_scene':
      return 'صورة فضائية جديدة صالحة';
    case 'carried_no_overpass':
      return 'حالة مرحّلة (بلا مرور فضائي جديد)';
    case 'carried_with_rejected_scene':
      return 'حالة مرحّلة مع صورة مرفوضة اليوم';
    case 'stale_no_overpass':
      return 'بيانات قديمة (بلا صورة صالحة حديثة)';
    case 'stale_with_rejected_scene':
      return 'بيانات قديمة مع صورة مرفوضة اليوم';
  }
}
