import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { apiClient, ApiClientError } from '../api/client';
import { HomeStatusColumn } from '../components/HomeStatusColumn';
import { HomePage } from '../pages/HomePage';
import { realApiFixtures } from '../test/fixtures/apiFixtures';
import {
  statusCheckNowActive,
  statusCheckNowExpired,
  statusLiveStale,
  statusNormal,
  statusNormalRainUnavailable,
  statusStaleNoValidImageEver,
  statusWatch,
  statusWatchStickyRainUnavailable,
  statusWatchWithOldImage,
} from '../test/fixtures/statusFixtures';

describe('Home status column across all four states, old image, and rain unavailable (F2.1)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders CHECK_NOW with plume width, Hamrin rain, Baghdad timestamp, and unchanged advisory', () => {
    render(<HomeStatusColumn status={statusCheckNowActive} />);

    expect(screen.getByRole('heading', { level: 1, name: 'فحص ميداني فوري' })).toBeInTheDocument();
    expect(screen.getByText('93%')).toBeInTheDocument();
    expect(screen.getByText('204.3 ملم')).toBeInTheDocument();
    expect(screen.getAllByText('2026-04-05 11:00').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('اليوم')).toBeInTheDocument();
    expect(
      screen.getByRole('heading', { level: 2, name: 'الإرشاد الموجه للمربي' }),
    ).toBeInTheDocument();
    expect(screen.getByText(statusCheckNowActive.advisory.field_check_ar)).toBeInTheDocument();
    expect(screen.getByText(statusCheckNowActive.advisory.disclaimer_ar)).toBeInTheDocument();
  });

  it('renders WATCH cleanly and shows latest rejected pass reason when present', () => {
    const { rerender } = render(<HomeStatusColumn status={statusWatch} />);

    expect(screen.getByRole('heading', { level: 1, name: 'حالة ترقّب' })).toBeInTheDocument();
    expect(screen.getByText('46%')).toBeInTheDocument();
    expect(screen.getByText('190.3 ملم')).toBeInTheDocument();

    rerender(<HomeStatusColumn status={statusCheckNowExpired} />);
    expect(screen.getByText('تم رفض أحدث مرور فضائي')).toBeInTheDocument();
    expect(screen.getByText(/غيوم تغطي ممر النهر/)).toBeInTheDocument();
  });

  it('renders NORMAL and always keeps the mandatory "water is not necessarily safe" line', () => {
    render(<HomeStatusColumn status={statusNormal} />);

    expect(screen.getByRole('heading', { level: 1, name: 'وضع اعتيادي' })).toBeInTheDocument();
    expect(screen.getByText('هذا لا يعني أن الماء آمن.')).toBeInTheDocument();
    expect(screen.getByText(statusNormal.advisory.disclaimer_ar)).toBeInTheDocument();
  });

  it('renders STALE with last usable date and handles NO_VALID_IMAGE_EVER explicitly', () => {
    const { rerender } = render(<HomeStatusColumn status={statusLiveStale} />);

    expect(
      screen.getByRole('heading', { level: 1, name: 'لا توجد صورة حديثة' }),
    ).toBeInTheDocument();
    expect(screen.getAllByText('2026-12-23 11:00').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(`قبل ${statusLiveStale.image_age_days} أيام`)).toBeInTheDocument();

    rerender(<HomeStatusColumn status={statusStaleNoValidImageEver} />);
    expect(
      screen.getByText('لا توجد صورة فضائية صالحة مسجّلة حتى الآن.'),
    ).toBeInTheDocument();
    expect(screen.getByText(/غيوم تغطي ممر النهر/)).toBeInTheDocument();
  });

  it('renders WATCH combined with an old satellite image (WATCH + STALE, FE-04)', () => {
    render(<HomeStatusColumn status={statusWatchWithOldImage} />);

    expect(screen.getByRole('heading', { level: 1, name: 'حالة ترقّب' })).toBeInTheDocument();
    const staleNotice = screen.getByRole('note', { name: 'تنبيه صورة فضائية قديمة' });
    expect(staleNotice).toHaveTextContent('لا توجد صورة فضائية حديثة');
    expect(staleNotice).toHaveTextContent('2026-04-04 11:00');
    expect(staleNotice).toHaveTextContent('قبل 10 أيام');
    // Plume width is null on stale imagery -> shown as unavailable, never 0%
    expect(screen.getByText('غير متوفرة')).toBeInTheDocument();
  });

  it('renders rain data unavailable honestly (non-active never shows 0.0 mm; sticky-active keeps peak with caveat, FE-03)', () => {
    const { rerender } = render(<HomeStatusColumn status={statusNormalRainUnavailable} />);

    const rainNotice = screen.getByRole('note', { name: 'تنبيه بيانات أمطار حمرين' });
    expect(rainNotice).toHaveTextContent('أحدث قراءة أمطار لحوض حمرين قديمة');
    expect(rainNotice).toHaveTextContent('غياب قراءات الأمطار لا يعني أنها دون العتبة');
    expect(rainNotice).toHaveTextContent('2026-04-16');
    expect(screen.queryByText('0.0 ملم')).not.toBeInTheDocument();
    expect(screen.getByText('غير متوفرة')).toBeInTheDocument();

    rerender(<HomeStatusColumn status={statusWatchStickyRainUnavailable} />);
    expect(screen.getByText('190.3 ملم')).toBeInTheDocument();
    expect(screen.getByText('أحدث القراءات غير مكتملة')).toBeInTheDocument();
    expect(
      screen.getByText(/تبقى حالة الترقّب مفعّلة بناءً على الأمطار المرتفعة المسجّلة سابقاً/),
    ).toBeInTheDocument();
  });

  it('shows non-live cached-timestamp warning when offline with in-memory data (FE-11)', () => {
    render(
      <HomeStatusColumn
        status={statusNormal}
        isOnline={false}
        fetchedAt={new Date('2027-01-02T01:05:00Z')}
      />,
    );

    expect(screen.getByText('قراءة غير حية (دون اتصال بالإنترنت)')).toBeInTheDocument();
    expect(screen.getByText('2027-01-02 04:05')).toBeInTheDocument();
    expect(screen.getByText(/لا تعتمد على هذه القراءة كحالة حية للنهر/)).toBeInTheDocument();
  });

  it('handles Home loading, error, and retry recovery without ever looking like NORMAL', async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, 'getRiverGeometry').mockResolvedValue(realApiFixtures.riverGeometry);
    vi.spyOn(apiClient, 'getPreviewMetadata').mockResolvedValue(realApiFixtures.previewMetaApr05);
    const spy = vi
      .spyOn(apiClient, 'getStatus')
      .mockRejectedValueOnce(
        new ApiClientError({
          status: 503,
          errorCode: 'SERVICE_UNAVAILABLE',
          detail: 'Temporarily unavailable',
          messageAr: 'الخادم غير متاح حالياً.',
        }),
      )
      .mockResolvedValueOnce(statusLiveStale);

    render(<HomePage />);

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('الخادم غير متاح حالياً.');
    expect(screen.queryByText(/وضع اعتيادي/)).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'إعادة المحاولة' }));

    await waitFor(() => {
      expect(
        screen.getByRole('heading', { level: 1, name: 'لا توجد صورة حديثة' }),
      ).toBeInTheDocument();
    });
    expect(spy).toHaveBeenCalledTimes(2);
  });
});
