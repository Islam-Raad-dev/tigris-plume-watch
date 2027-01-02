import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { RiskState } from '../api/types';
import { AdvisoryBlock } from '../components/AdvisoryBlock';
import { SceneDateAge } from '../components/SceneDateAge';
import { StateBadge } from '../components/StateBadge';
import { getRealReplayDay, realApiFixtures } from '../test/fixtures/apiFixtures';

describe('Shared components across all four operational states (F1.4)', () => {
  const realStateFixtures = [
    {
      state: 'CHECK_NOW' as RiskState,
      expectedBadge: 'فحص ميداني فوري',
      expectedClass: 'state-badge--check-now',
      record: getRealReplayDay('2026-04-05'),
    },
    {
      state: 'WATCH' as RiskState,
      expectedBadge: 'حالة ترقّب',
      expectedClass: 'state-badge--watch',
      record: getRealReplayDay('2026-04-14'),
    },
    {
      state: 'NORMAL' as RiskState,
      expectedBadge: 'وضع اعتيادي',
      expectedClass: 'state-badge--normal',
      record: getRealReplayDay('2026-04-21'),
    },
    {
      state: 'STALE' as RiskState,
      expectedBadge: 'لا توجد صورة حديثة',
      expectedClass: 'state-badge--stale',
      record: realApiFixtures.statusLiveStale,
    },
  ];

  it.each(realStateFixtures)(
    'renders StateBadge with icon + Arabic text and unchanged AdvisoryBlock for $state',
    ({ state, expectedBadge, expectedClass, record }) => {
      const { container } = render(
        <div>
          <StateBadge state={record.state} variant="prominent" headingLevel="h1" />
          <AdvisoryBlock
            headingAr={record.advisory_heading_ar}
            advisory={record.advisory}
            nonSafetyNoteAr={record.non_safety_note_ar}
          />
        </div>,
      );

      const badge = screen.getByRole('status');
      expect(badge).toHaveAttribute('data-risk-state', state);
      expect(badge).toHaveClass('state-badge', expectedClass, 'state-badge--prominent');
      expect(badge.querySelector('svg')).not.toBeNull();
      expect(screen.getByRole('heading', { level: 1, name: expectedBadge })).toBeInTheDocument();

      // Advisory heading and verbatim backend fields
      expect(
        screen.getByRole('heading', { level: 2, name: 'الإرشاد الموجه للمربي' }),
      ).toBeInTheDocument();
      expect(screen.getByText(record.advisory.title_ar)).toBeInTheDocument();
      expect(screen.getByText(record.advisory.reason_ar)).toBeInTheDocument();
      expect(screen.getByText(record.advisory.field_check_ar)).toBeInTheDocument();
      const lastImageMeta = container.querySelector('.advisory-block__meta');
      expect(lastImageMeta?.textContent).toBe(record.advisory.last_valid_image_ar);
      const isolatedDate = lastImageMeta?.querySelector('bdi[dir="ltr"]');
      expect(isolatedDate).not.toBeNull();
      expect(isolatedDate?.textContent).toMatch(/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$/);
      expect(screen.getByText(record.advisory.disclaimer_ar)).toBeInTheDocument();

      // Mandatory non-safety line on NORMAL (ADR-015 #9, FRONTEND_PRD §5-§6)
      if (state === 'NORMAL') {
        expect(screen.getByText('هذا لا يعني أن الماء آمن.')).toBeInTheDocument();
      } else {
        expect(container.querySelector('.advisory-block__non-safety')).toBeNull();
      }
    },
  );

  it('renders SceneDateAge with LTR-isolated Baghdad timestamp, Arabic age, and no-valid-scene handling', () => {
    const apr05 = getRealReplayDay('2026-04-05');
    const { rerender } = render(
      <SceneDateAge
        acquiredAt={apr05.latest_valid_acquired_at}
        ageDays={apr05.image_age_days}
        isStale={apr05.is_stale}
      />,
    );

    const bdi = screen.getByText('2026-04-05 11:00');
    expect(bdi.tagName).toBe('BDI');
    expect(bdi).toHaveAttribute('dir', 'ltr');
    expect(screen.getByText('اليوم')).toBeInTheDocument();

    const stale = realApiFixtures.statusLiveStale;
    rerender(
      <SceneDateAge
        acquiredAt={stale.latest_valid_acquired_at}
        ageDays={stale.image_age_days}
        isStale={stale.is_stale}
      />,
    );

    expect(screen.getByText('2026-12-23 11:00')).toBeInTheDocument();
    expect(screen.getByText(`قبل ${stale.image_age_days} أيام`)).toHaveClass(
      'scene-date-age__age--stale',
    );

    // NO_VALID_IMAGE_EVER case
    rerender(<SceneDateAge acquiredAt={null} ageDays={null} isStale />);
    expect(screen.getByText('لا توجد صورة فضائية صالحة مسجّلة حتى الآن.')).toBeInTheDocument();
  });
});
