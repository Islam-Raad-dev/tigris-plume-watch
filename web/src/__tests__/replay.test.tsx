import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiClientError, apiClient } from '../api/client';
import type { AprilReplayResponse } from '../api/types';
import { ReplayPage } from '../pages/ReplayPage';
import { realApiFixtures } from '../test/fixtures/apiFixtures';

const { imageOverlayFactory } = vi.hoisted(() => {
  const overlayLayer = {
    on: vi.fn(),
    off: vi.fn(),
    addTo: vi.fn().mockReturnThis(),
    remove: vi.fn(),
  };
  return {
    imageOverlayFactory: vi.fn<
      (url: string, bounds: unknown, options?: unknown) => typeof overlayLayer
    >(() => overlayLayer),
  };
});

vi.mock('leaflet', () => {
  const mapObj = {
    fitBounds: vi.fn().mockReturnThis(),
    setMinZoom: vi.fn().mockReturnThis(),
    setMaxZoom: vi.fn().mockReturnThis(),
    setMaxBounds: vi.fn().mockReturnThis(),
    getZoom: vi.fn(() => 13),
    zoomIn: vi.fn(),
    zoomOut: vi.fn(),
    panBy: vi.fn(),
    on: vi.fn(),
    off: vi.fn(),
    invalidateSize: vi.fn(),
    remove: vi.fn(),
  };
  const geoLayer = {
    addTo: vi.fn().mockReturnThis(),
    bringToFront: vi.fn(),
    remove: vi.fn(),
  };
  const boundsObj = {
    pad: vi.fn().mockReturnThis(),
  };
  return {
    default: {
      map: vi.fn(() => mapObj),
      latLngBounds: vi.fn(() => boundsObj),
      geoJSON: vi.fn(() => geoLayer),
      imageOverlay: imageOverlayFactory,
    },
  };
});

function renderReplay() {
  return render(
    <MemoryRouter initialEntries={['/replay']}>
      <Routes>
        <Route path="/" element={<h1>الرئيسية</h1>} />
        <Route path="/replay" element={<ReplayPage />} />
        <Route path="/evidence/:sceneId" element={<h1>تفاصيل الدليل</h1>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('April 2026 Replay screen (F3.3, FE-06, C-08..C-10)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(apiClient, 'getRiverGeometry').mockResolvedValue(realApiFixtures.riverGeometry);
    vi.spyOn(apiClient, 'getPreviewMetadata').mockResolvedValue(realApiFixtures.previewMetaApr05);
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('marks data clearly as historical replay, clamps first/last day stepping, and supports keyboard navigation', async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, 'getAprilReplay').mockResolvedValue(realApiFixtures.replayApril2026);

    const { container } = renderReplay();

    expect(await screen.findByText(/سجل تاريخي: نيسان/)).toBeInTheDocument();
    expect(screen.getByText(/بيانات تاريخية ماضية وليست حالة النهر اليوم/)).toBeInTheDocument();

    const prevButton = screen.getByRole('button', { name: 'السابق' });
    const nextButton = screen.getByRole('button', { name: 'التالي' });

    // Starts on 2026-04-01 (first day clamped)
    expect(prevButton).toBeDisabled();
    expect(nextButton).toBeEnabled();
    expect(screen.getByRole('heading', { level: 2, name: /2026-04-01/ })).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 3, name: 'حالة ترقّب' })).toBeInTheDocument();

    // Step forward to 2026-04-02 via Next button
    await user.click(nextButton);
    expect(prevButton).toBeEnabled();
    expect(screen.getByRole('heading', { level: 2, name: /2026-04-02/ })).toBeInTheDocument();

    // Keyboard navigation on grid: End jumps to last day (2026-04-30, clamped)
    const day2Cell = container.querySelector(
      'button[data-replay-date="2026-04-02"]',
    ) as HTMLButtonElement;
    day2Cell.focus();
    await user.keyboard('{End}');

    expect(screen.getByRole('heading', { level: 2, name: /2026-04-30/ })).toBeInTheDocument();
    expect(nextButton).toBeDisabled();
    expect(prevButton).toBeEnabled();

    // ArrowRight in RTL moves backward to 2026-04-29; ArrowLeft moves forward back to 2026-04-30
    await user.keyboard('{ArrowRight}');
    expect(screen.getByRole('heading', { level: 2, name: /2026-04-29/ })).toBeInTheDocument();

    await user.keyboard('{ArrowLeft}');
    expect(screen.getByRole('heading', { level: 2, name: /2026-04-30/ })).toBeInTheDocument();

    // Home returns to first day 2026-04-01
    await user.keyboard('{Home}');
    expect(screen.getByRole('heading', { level: 2, name: /2026-04-01/ })).toBeInTheDocument();
    expect(prevButton).toBeDisabled();

    // Zero preview images fetched while stepping through days!
    expect(imageOverlayFactory).not.toHaveBeenCalled();
  });

  it('keeps carried CHECK_NOW alert visible alongside rejected-image icon on Apr 12 & Apr 30 and preserves unchanged advisory (C-08)', async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, 'getAprilReplay').mockResolvedValue(realApiFixtures.replayApril2026);

    const { container } = renderReplay();
    await screen.findByRole('heading', { level: 2, name: /2026-04-01/ });

    // Apr 12 & Apr 30 cells keep CHECK_NOW state AND expose rejected-pass marker
    const apr12Cell = container.querySelector(
      'button[data-replay-date="2026-04-12"]',
    ) as HTMLButtonElement;
    const apr30Cell = container.querySelector(
      'button[data-replay-date="2026-04-30"]',
    ) as HTMLButtonElement;

    expect(apr12Cell).toHaveAttribute('data-replay-state', 'CHECK_NOW');
    expect(apr12Cell).toHaveAttribute('data-rejected-pass', 'true');
    expect(apr30Cell).toHaveAttribute('data-replay-state', 'CHECK_NOW');
    expect(apr30Cell).toHaveAttribute('data-rejected-pass', 'true');

    // Inspect Apr 12 detail
    await user.click(apr12Cell);
    expect(screen.getByRole('heading', { level: 3, name: 'فحص ميداني فوري' })).toBeInTheDocument();
    expect(
      screen.getByText('صورة هذا اليوم مرفوضة في فحص الجودة — أُبقيت الحالة المرحّلة'),
    ).toBeInTheDocument();
    expect(screen.getByText('غيوم تغطي ممر النهر')).toBeInTheDocument();
    expect(screen.getByText('SKIP_CLOUD_SCL')).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 2, name: 'الإرشاد الموجه للمربي' })).toBeInTheDocument();

    // Inspect Apr 21 (NORMAL) keeps mandatory non-safety note
    const apr21Cell = container.querySelector(
      'button[data-replay-date="2026-04-21"]',
    ) as HTMLButtonElement;
    await user.click(apr21Cell);
    expect(screen.getByRole('heading', { level: 3, name: 'وضع اعتيادي' })).toBeInTheDocument();
    expect(screen.getByText('هذا لا يعني أن الماء آمن.')).toBeInTheDocument();
  });

  it('fetches preview map ONLY when the user explicitly opens it for the currently viewed replay day', async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, 'getAprilReplay').mockResolvedValue(realApiFixtures.replayApril2026);
    const metaSpy = vi
      .spyOn(apiClient, 'getPreviewMetadata')
      .mockResolvedValue(realApiFixtures.previewMetaApr05);

    const { container } = renderReplay();
    await screen.findByRole('heading', { level: 2, name: /2026-04-01/ });

    // Click Apr 5 (new valid CHECK_NOW scene)
    const apr5Cell = container.querySelector(
      'button[data-replay-date="2026-04-05"]',
    ) as HTMLButtonElement;
    await user.click(apr5Cell);

    expect(screen.getByRole('heading', { level: 3, name: 'فحص ميداني فوري' })).toBeInTheDocument();
    expect(screen.getByText('الصويرة')).toBeInTheDocument();
    expect(metaSpy).not.toHaveBeenCalled();
    expect(imageOverlayFactory).not.toHaveBeenCalled();

    // Explicitly expand preview map for Apr 5
    await user.click(
      screen.getByRole('button', { name: 'معاينة الصورة الفضائية المعتمدة لهذا اليوم' }),
    );

    await waitFor(() => {
      expect(metaSpy).toHaveBeenCalledTimes(1);
      expect(metaSpy).toHaveBeenCalledWith('S2C_38SMB_20260405_0_L2A', expect.any(AbortSignal));
      expect(imageOverlayFactory).toHaveBeenCalledTimes(1);
    });
  });

  it('renders STALE distinctly from a missing calendar day in replay fixtures (Q-06, C-09)', async () => {
    const user = userEvent.setup();
    const baseDays = realApiFixtures.replayApril2026.days;
    const staleDay = {
      ...baseDays[0],
      date: '2026-04-16',
      state: 'STALE' as const,
      is_stale: true,
      is_new_valid_image: false,
      is_carried_state: true,
      day_observation_kind: 'stale_no_overpass' as const,
      plume_width_fraction: null,
      eta: null,
      advisory: {
        ...baseDays[0].advisory,
        state: 'STALE' as const,
      },
    };
    // TEST DATA ONLY: synthetic replay with 2026-04-15 omitted (missing) and 2026-04-16 STALE
    const replayWithStaleAndMissing: AprilReplayResponse = {
      ...realApiFixtures.replayApril2026,
      days: baseDays
        .filter((d) => d.date !== '2026-04-15' && d.date !== '2026-04-16')
        .concat(staleDay)
        .sort((a, b) => a.date.localeCompare(b.date)),
    };

    vi.spyOn(apiClient, 'getAprilReplay').mockResolvedValue(replayWithStaleAndMissing);

    const { container } = renderReplay();
    await screen.findByRole('heading', { level: 2, name: /2026-04-01/ });

    const missingCell = container.querySelector(
      'button[data-replay-date="2026-04-15"]',
    ) as HTMLButtonElement;
    const staleCell = container.querySelector(
      'button[data-replay-date="2026-04-16"]',
    ) as HTMLButtonElement;

    expect(missingCell).toHaveAttribute('data-replay-kind', 'missing');
    expect(staleCell).toHaveAttribute('data-replay-state', 'STALE');

    // Click missing day -> neutral missing notice, never STALE or NORMAL
    await user.click(missingCell);
    expect(screen.getByText('لا توجد بيانات مسجّلة لهذا اليوم')).toBeInTheDocument();
    expect(screen.queryByRole('heading', { level: 3, name: 'وضع اعتيادي' })).not.toBeInTheDocument();

    // Click STALE day -> STALE badge ("لا توجد صورة حديثة")
    await user.click(staleCell);
    expect(screen.getByRole('heading', { level: 3, name: 'لا توجد صورة حديثة' })).toBeInTheDocument();
  });

  it('shows retryable Arabic error alert when replay endpoint fails and recovers on retry', async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, 'getAprilReplay')
      .mockRejectedValueOnce(
        new ApiClientError({
          status: 503,
          errorCode: 'HTTP_503',
          detail: 'Unavailable',
          messageAr: 'تعذّر جلب سجل الإعادة مؤقتاً.',
        }),
      )
      .mockResolvedValueOnce(realApiFixtures.replayApril2026);

    renderReplay();

    expect(
      await screen.findByRole('heading', { level: 2, name: 'تعذّر تحميل إعادة نيسان 2026' }),
    ).toBeInTheDocument();
    expect(screen.queryByText('وضع اعتيادي')).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'إعادة المحاولة' }));
    expect(await screen.findByRole('heading', { level: 2, name: /2026-04-01/ })).toBeInTheDocument();
  });
});
