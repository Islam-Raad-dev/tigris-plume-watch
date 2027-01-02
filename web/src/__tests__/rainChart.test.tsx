import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiClientError, apiClient } from '../api/client';
import type { RainHistoryResponse } from '../api/types';
import { HamrinRainChart } from '../components/HamrinRainChart';
import { realApiFixtures } from '../test/fixtures/apiFixtures';
import { buildCalendarRainSeries, shiftIsoDate } from '../utils/rainSeries';

describe('Hamrin rain series & chart (F3.2, Q-01): units, period, and visibly missing days (never zero)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('keeps omitted calendar dates, trailing outdated days, and null mm rows strictly missing (never 0) and splits rolling line on null', () => {
    const rainWithGaps: RainHistoryResponse = {
      ...realApiFixtures.rainAprilSlice,
      from_date: '2026-04-01',
      to_date: '2026-04-06',
      summary: {
        ...realApiFixtures.rainAprilSlice.summary,
        as_of_date: '2026-04-08',
        data_available: false,
        data_unavailable_reason: 'RAIN_DATA_OUTDATED_AND_MISSING',
        missing_days_in_window: 4,
      },
      days: [
        { date: '2026-04-01', mm: 12.5, source: 'open_meteo', rolling_17d_mm: 150.0 },
        { date: '2026-04-02', mm: 0.0, source: 'open_meteo', rolling_17d_mm: 145.0 },
        // 2026-04-03 omitted entirely from days[]
        { date: '2026-04-04', mm: null, source: 'open_meteo', rolling_17d_mm: null },
        { date: '2026-04-05', mm: 5.0, source: 'open_meteo', rolling_17d_mm: 130.0 },
        { date: '2026-04-06', mm: 0.0, source: 'open_meteo', rolling_17d_mm: 120.0 },
      ],
    };

    const series = buildCalendarRainSeries(rainWithGaps, { includeTrailingAsOf: true });

    expect(series.periodFrom).toBe('2026-04-01');
    expect(series.periodTo).toBe('2026-04-08');
    expect(series.totalCalendarDays).toBe(8);
    expect(series.recordedDaysCount).toBe(4);
    expect(series.zeroMmDaysCount).toBe(2);
    expect(series.missingDaysCount).toBe(4);

    // Omitted 2026-04-03, null 2026-04-04, and trailing 2026-04-07/08 are ALL missing with dailyMm === null
    const byDate = new Map(series.points.map((pt) => [pt.date, pt]));
    expect(byDate.get('2026-04-02')).toMatchObject({ status: 'recorded', dailyMm: 0 });
    expect(byDate.get('2026-04-03')).toMatchObject({
      status: 'missing',
      missingKind: 'omitted_date',
      dailyMm: null,
      rolling17dMm: null,
    });
    expect(byDate.get('2026-04-04')).toMatchObject({
      status: 'missing',
      missingKind: 'null_value',
      dailyMm: null,
      rolling17dMm: null,
    });
    expect(byDate.get('2026-04-07')).toMatchObject({
      status: 'missing',
      missingKind: 'trailing_outdated',
      dailyMm: null,
    });
    expect(byDate.get('2026-04-08')).toMatchObject({
      status: 'missing',
      missingKind: 'trailing_outdated',
      dailyMm: null,
    });

    // Rolling curve is broken into 2 separate segments around the null/omitted days
    expect(series.rollingSegments).toHaveLength(2);
    expect(series.rollingSegments[0]?.map((p) => p.date)).toEqual(['2026-04-01', '2026-04-02']);
    expect(series.rollingSegments[1]?.map((p) => p.date)).toEqual(['2026-04-05', '2026-04-06']);
    expect(shiftIsoDate('2026-04-05', -29)).toBe('2026-03-07');
  });

  it('renders live outdated Hamrin rain with visibly hatched missing trailing days (never 0 mm) and unavailable banner', async () => {
    vi.spyOn(apiClient, 'getRainHistory').mockResolvedValue(realApiFixtures.rainLiveDefault);

    const { container } = render(<HamrinRainChart selectedSceneDate="2026-12-23" />);

    expect(
      await screen.findByText('بيانات أمطار حمرين غير متوفرة أو غير محدّثة'),
    ).toBeInTheDocument();

    // Units, period (2026-11-27 to 2027-01-02), and location rendered explicitly
    expect(screen.getByText('الوحدة: ملم')).toBeInTheDocument();
    expect(screen.getAllByText('2026-11-27').length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText('2027-01-02').length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(/حوض حمرين/).length).toBeGreaterThanOrEqual(1);

    // Trailing 7 outdated days (2026-12-27..2027-01-02) render as data-rain-status="missing" hatched slots
    const missingSlots = container.querySelectorAll('[data-rain-status="missing"]');
    expect(missingSlots).toHaveLength(7);

    // Default selected day (latest calendar day 2027-01-02) shows missing notice, NEVER 0.0 ملم
    expect(screen.getByText('بيانات مفقودة (غير متوفرة — ليست 0 ملم)')).toBeInTheDocument();
    expect(screen.getByTestId('rain-threshold-line')).toBeInTheDocument();
  });

  it('switches to 30-day scene-aligned window and displays real April 2026 peak (204.3 mm) & segmented rolling curve', async () => {
    const user = userEvent.setup();
    const rainSpy = vi.spyOn(apiClient, 'getRainHistory').mockImplementation(async (params) => {
      if (params?.to === '2026-04-05') {
        return realApiFixtures.rainAprilSlice;
      }
      return realApiFixtures.rainLiveDefault;
    });

    const { container } = render(<HamrinRainChart selectedSceneDate="2026-04-05" />);

    await screen.findByText('بيانات أمطار حمرين غير متوفرة أو غير محدّثة');

    await user.click(screen.getByRole('button', { name: '30 يوماً حتى تاريخ المشهد' }));

    await waitFor(() => {
      expect(rainSpy).toHaveBeenCalledWith(
        { from: '2026-03-07', to: '2026-04-05' },
        expect.any(AbortSignal),
      );
    });

    expect((await screen.findAllByText(/204\.3 ملم/)).length).toBeGreaterThanOrEqual(1);
    expect(container.querySelectorAll('[data-rain-status="missing"]')).toHaveLength(0);
    expect(screen.getAllByTestId('rain-rolling-segment')).toHaveLength(1);
  });

  it('renders sticky-active rain unavailable warning with recorded peak caveat (FE-03)', async () => {
    const stickyRain: RainHistoryResponse = {
      ...realApiFixtures.rainAprilSlice,
      summary: {
        ...realApiFixtures.rainAprilSlice.summary,
        is_active: true,
        data_available: false,
        data_unavailable_reason: 'RAIN_DATA_OUTDATED',
        peak_17d_in_prior_14d_mm: 142.5,
        rain_age_days: 3,
      },
    };
    vi.spyOn(apiClient, 'getRainHistory').mockResolvedValue(stickyRain);

    render(<HamrinRainChart selectedSceneDate="2026-04-10" defaultPeriodMode="scene" />);

    expect(
      await screen.findByText(
        'تنبيه: بيانات أمطار حمرين غير محدّثة (حالة الترقّب مفعّلة بقراءة سابقة)',
      ),
    ).toBeInTheDocument();
    expect(screen.getAllByText(/142\.5 ملم/).length).toBeGreaterThanOrEqual(1);
  });

  it('shows retryable Arabic error alert when rain history fails to load and recovers on retry', async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, 'getRainHistory')
      .mockRejectedValueOnce(
        new ApiClientError({
          status: 503,
          errorCode: 'HTTP_503',
          detail: 'Rain unavailable',
          messageAr: 'تعذّر جلب بيانات الأمطار مؤقتاً.',
        }),
      )
      .mockResolvedValueOnce(realApiFixtures.rainAprilSlice);

    render(<HamrinRainChart selectedSceneDate="2026-04-10" defaultPeriodMode="scene" />);

    expect(
      await screen.findByRole('heading', { level: 2, name: 'تعذّر تحميل بيانات أمطار حمرين' }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'إعادة المحاولة' }));

    expect((await screen.findAllByText(/204\.3 ملم/)).length).toBeGreaterThanOrEqual(1);
  });
});
