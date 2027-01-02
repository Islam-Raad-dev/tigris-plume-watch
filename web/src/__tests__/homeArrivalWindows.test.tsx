import { render, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { StatusResponse } from '../api/types';
import { HomeArrivalWindows } from '../components/HomeArrivalWindows';
import {
  statusCheckNowActive,
  statusCheckNowExpired,
  statusLiveStale,
  statusNormal,
  statusWatch,
} from '../test/fixtures/statusFixtures';
import { resolveHomeArrivalWindows } from '../utils/arrivalWindows';

describe('Home arrival window logic (F2.2, FE-13)', () => {
  it('displays non-expired downstream arrival windows on Home in CHECK_NOW', () => {
    render(<HomeArrivalWindows status={statusCheckNowActive} />);

    const section = screen.getByRole('region', { name: 'نطاقات زمن الوصول التقديرية' });
    expect(section).toHaveTextContent(statusCheckNowActive.eta!.disclaimer_ar);

    const items = within(section).getAllByRole('listitem');
    expect(items).toHaveLength(5);
    expect(within(section).getByText('الصويرة')).toBeInTheDocument();
    expect(within(section).getByText('العزيزية')).toBeInTheDocument();
    expect(within(section).getByText('الزبيدية')).toBeInTheDocument();
    expect(within(section).getByText('النعمانية')).toBeInTheDocument();
    expect(within(section).getByText('الكوت')).toBeInTheDocument();
    expect(within(section).getByText('17.5–29.2')).toBeInTheDocument();
    expect(within(section).getByText('2026-04-06 04:30')).toBeInTheDocument();
    expect(within(section).getByText('2026-04-09 16:06')).toBeInTheDocument();
  });

  it('hides the station list in CHECK_NOW when all arrival windows are expired and shows non-safety notice', () => {
    render(<HomeArrivalWindows status={statusCheckNowExpired} />);

    expect(screen.queryByRole('listitem')).not.toBeInTheDocument();
    expect(screen.queryByText('الصويرة')).not.toBeInTheDocument();
    expect(screen.queryByText('الكوت')).not.toBeInTheDocument();
    expect(screen.getByText(statusCheckNowExpired.eta!.expired_notice_ar!)).toBeInTheDocument();
  });

  it('filters out any expired station defensively and shows partial-expiry note', () => {
    const partialStatus: StatusResponse = {
      ...statusCheckNowActive,
      as_of_date: '2026-04-07',
      eta: {
        ...statusCheckNowActive.eta!,
        as_of_date: '2026-04-07',
        expired_count: 1,
        // Include Suwaira (ends 2026-04-06 < 2026-04-07) plus Kut (ends 2026-04-09 >= 2026-04-07)
        stations: [
          statusCheckNowActive.eta!.stations[0],
          statusCheckNowActive.eta!.stations[4],
        ],
      },
    };

    render(<HomeArrivalWindows status={partialStatus} />);

    expect(screen.queryByText('الصويرة')).not.toBeInTheDocument();
    expect(screen.getByText('الكوت')).toBeInTheDocument();
    expect(screen.getByText(/تم استبعاد/)).toBeInTheDocument();
    expect(screen.getByText(/وهذا لا يعني أن النهر آمن/)).toBeInTheDocument();
  });

  it('NEVER renders arrival windows in WATCH, NORMAL, or STALE — even if eta payload is attached', () => {
    const nonCheckNowStates: StatusResponse[] = [
      statusWatch,
      statusNormal,
      statusLiveStale,
      // Adversarial check: even if an unexpected non-null ETA is present outside CHECK_NOW
      { ...statusWatch, eta: statusCheckNowActive.eta },
      { ...statusNormal, eta: statusCheckNowActive.eta },
      { ...statusLiveStale, eta: statusCheckNowActive.eta },
    ];

    for (const candidate of nonCheckNowStates) {
      expect(resolveHomeArrivalWindows(candidate)).toEqual({ kind: 'hidden' });
      const { container, unmount } = render(<HomeArrivalWindows status={candidate} />);
      expect(container).toBeEmptyDOMElement();
      unmount();
    }
  });
});
