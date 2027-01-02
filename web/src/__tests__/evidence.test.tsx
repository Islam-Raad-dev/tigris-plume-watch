import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiClientError, apiClient } from '../api/client';
import type {
  ObservationDetailResponse,
  ObservationsListResponse,
  ObservationSummaryResponse,
} from '../api/types';
import { EvidencePage } from '../pages/EvidencePage';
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

function buildDetailFromSummary(summary: ObservationSummaryResponse): ObservationDetailResponse {
  return {
    ...realApiFixtures.observationDetailApr05,
    ...summary,
    features: summary.valid ? realApiFixtures.observationDetailApr05.features : null,
    preview: {
      ...realApiFixtures.previewMetaApr05,
      scene_id: summary.scene_id,
      acquired_at: summary.acquired_at,
      preview_available: summary.preview_available,
      image_url: summary.preview_url,
    },
  };
}

function renderEvidence(path = '/evidence') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/" element={<h1>الرئيسية</h1>} />
        <Route path="/evidence" element={<EvidencePage />} />
        <Route path="/evidence/:sceneId" element={<EvidencePage />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('Evidence screen (F3.1): latest scene, date list, quality reasons, and view-only preview', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(apiClient, 'getRiverGeometry').mockResolvedValue(realApiFixtures.riverGeometry);
    vi.spyOn(apiClient, 'getPreviewMetadata').mockResolvedValue(realApiFixtures.previewMetaApr05);
    vi.spyOn(apiClient, 'getRainHistory').mockResolvedValue(realApiFixtures.rainLiveDefault);
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('loads the latest scene by default, renders date list & rejected table, and fetches preview ONLY for the viewed scene', async () => {
    const latestSummary = realApiFixtures.observationsRecent.items[0];
    const latestDetail = buildDetailFromSummary(latestSummary);

    vi.spyOn(apiClient, 'getObservations').mockImplementation(async (params) => {
      if (params?.valid === false) {
        return realApiFixtures.observationsRejected;
      }
      return realApiFixtures.observationsRecent;
    });
    const detailSpy = vi
      .spyOn(apiClient, 'getObservationDetail')
      .mockResolvedValue(latestDetail);

    renderEvidence('/evidence');

    expect(await screen.findByText(latestSummary.scene_id)).toBeInTheDocument();
    expect(screen.getByText('مشهد صالح للرصد')).toBeInTheDocument();
    expect(detailSpy).toHaveBeenCalledTimes(1);
    expect(detailSpy).toHaveBeenCalledWith(latestSummary.scene_id, expect.any(AbortSignal));

    // Only ONE preview image overlay is mounted — for the currently viewed scene only (no list prefetching)
    await waitFor(() => {
      expect(imageOverlayFactory).toHaveBeenCalledTimes(1);
    });
    expect(imageOverlayFactory.mock.calls[0]?.[0]).toBe(
      `/api/v1/observations/${latestSummary.scene_id}/preview`,
    );

    // Date list and rejected images section both display real dates and Arabic rejection reasons
    const archiveList = screen.getByRole('list', { name: 'قائمة المشاهد الفضائية' });
    expect(within(archiveList).getByText('2026-12-23')).toBeInTheDocument();

    const rejectedList = screen.getByRole('list', { name: 'أحدث الصور المرفوضة' });
    expect(within(rejectedList).getByText('2026-11-26')).toBeInTheDocument();
    expect(
      within(rejectedList).getAllByText('غيوم تغطي ممر النهر').length,
    ).toBeGreaterThanOrEqual(1);
  });

  it('shows honest optical width on wide scene (2026-04-05) without fabricating a CHECK_NOW state badge (Q-02)', async () => {
    vi.spyOn(apiClient, 'getObservations').mockResolvedValue(realApiFixtures.observationsRecent);
    vi.spyOn(apiClient, 'getObservationDetail').mockResolvedValue(
      realApiFixtures.observationDetailApr05,
    );

    renderEvidence('/evidence/S2C_38SMB_20260405_0_L2A');

    expect(await screen.findByText('S2C_38SMB_20260405_0_L2A')).toBeInTheDocument();
    expect(screen.getAllByText('93%').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('0.550')).toBeInTheDocument();
    expect(screen.getByText('45.0%')).toBeInTheDocument();
    expect(screen.getByText('-0.0162')).toBeInTheDocument();
    expect(screen.getByText('فوق العتبة (≥ 100 ملم)')).toBeInTheDocument();
    expect(screen.getByText(/هذا مؤشر بصري فقط/)).toBeInTheDocument();
    // Never fabricate a CHECK_NOW operational state badge on Evidence detail
    expect(screen.queryByText('فحص ميداني فوري')).not.toBeInTheDocument();
  });

  it('navigates to a rejected scene from the rejected list, shows quality reason, and never formats null width as 0%', async () => {
    const user = userEvent.setup();
    const latestSummary = realApiFixtures.observationsRecent.items[0];
    const rejectedSummary = realApiFixtures.observationsRejected.items[0];

    vi.spyOn(apiClient, 'getObservations').mockImplementation(async (params) => {
      if (params?.valid === false) {
        return realApiFixtures.observationsRejected;
      }
      return realApiFixtures.observationsRecent;
    });

    vi.spyOn(apiClient, 'getObservationDetail').mockImplementation(async (sceneId) => {
      if (sceneId === rejectedSummary.scene_id) {
        return buildDetailFromSummary(rejectedSummary);
      }
      return buildDetailFromSummary(latestSummary);
    });

    renderEvidence('/evidence');
    expect(await screen.findByText(latestSummary.scene_id)).toBeInTheDocument();

    const rejectedList = screen.getByRole('list', { name: 'أحدث الصور المرفوضة' });
    const rejectedButtons = within(rejectedList).getAllByRole('button');
    await user.click(rejectedButtons[0]);

    expect(await screen.findByText(rejectedSummary.scene_id)).toBeInTheDocument();
    expect(screen.getByText('مشهد مرفوض بصرياً')).toBeInTheDocument();
    expect(screen.getByText('سبب رفض جودة الصورة')).toBeInTheDocument();
    expect(screen.getByText('SKIP_CLOUD_SCL')).toBeInTheDocument();

    const widthHeading = screen.getByRole('heading', {
      level: 2,
      name: 'عرض البقعة الداكنة والمؤشرات البصرية',
    });
    const widthSection = widthHeading.closest('section');
    expect(widthSection).not.toBeNull();
    expect(within(widthSection as HTMLElement).queryByText('0%')).not.toBeInTheDocument();
    expect(within(widthSection as HTMLElement).getAllByText('غير متوفرة').length).toBeGreaterThanOrEqual(4);

    await waitFor(() => {
      expect(imageOverlayFactory).toHaveBeenCalledTimes(2);
    });
    expect(imageOverlayFactory.mock.calls[1]?.[0]).toBe(
      `/api/v1/observations/${rejectedSummary.scene_id}/preview`,
    );
  });

  it('paginates older scenes using inclusive `to` date and deduplicates by scene_id (ADR-023 Q-03)', async () => {
    const user = userEvent.setup();
    const firstPage: ObservationsListResponse = {
      total: 1001,
      limit: 50,
      items: realApiFixtures.observationsRecent.items,
    };
    const overlapItem = realApiFixtures.observationsRecent.items[
      realApiFixtures.observationsRecent.items.length - 1
    ];
    const olderItem: ObservationSummaryResponse = {
      ...overlapItem,
      scene_id: 'S2C_38SMB_20260405_0_L2A',
      acquired_date: '2026-04-05',
      acquired_at: '2026-04-05T08:00:41.310000Z',
    };

    const obsSpy = vi.spyOn(apiClient, 'getObservations').mockImplementation(async (params) => {
      if (params?.valid === false) {
        return realApiFixtures.observationsRejected;
      }
      if (params?.to === overlapItem.acquired_date) {
        return {
          total: 2,
          limit: 50,
          items: [overlapItem, olderItem],
        };
      }
      return firstPage;
    });

    vi.spyOn(apiClient, 'getObservationDetail').mockResolvedValue(
      buildDetailFromSummary(firstPage.items[0]),
    );

    renderEvidence('/evidence');
    expect(await screen.findByText(firstPage.items[0].scene_id)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'تحميل مشاهد أقدم' }));

    const archiveList = screen.getByRole('list', { name: 'قائمة المشاهد الفضائية' });
    expect(await within(archiveList).findByText('2026-04-05')).toBeInTheDocument();
    // 5 initial + 1 unique older (overlapping scene deduplicated) = 6 rows
    expect(within(archiveList).getAllByRole('listitem')).toHaveLength(6);

    expect(obsSpy).toHaveBeenCalledWith(
      expect.objectContaining({
        to: overlapItem.acquired_date,
        limit: 50,
      }),
    );
  });

  it('validates inverted date ranges locally and supports validity filter tabs', async () => {
    const user = userEvent.setup();
    const obsSpy = vi
      .spyOn(apiClient, 'getObservations')
      .mockResolvedValue(realApiFixtures.observationsRecent);
    vi.spyOn(apiClient, 'getObservationDetail').mockResolvedValue(
      buildDetailFromSummary(realApiFixtures.observationsRecent.items[0]),
    );

    renderEvidence('/evidence');
    expect(
      await screen.findByText(realApiFixtures.observationsRecent.items[0].scene_id),
    ).toBeInTheDocument();

    await user.type(screen.getByLabelText('من تاريخ'), '2026-04-30');
    await user.type(screen.getByLabelText('إلى تاريخ'), '2026-04-01');
    await user.click(screen.getByRole('button', { name: 'تطبيق' }));

    expect(screen.getByRole('alert')).toHaveTextContent(
      'يجب أن يكون تاريخ البداية أقدم من أو مساوياً لتاريخ النهاية.',
    );

    await user.click(screen.getByRole('button', { name: 'الصالحة فقط' }));
    await waitFor(() => {
      expect(obsSpy).toHaveBeenCalledWith(
        expect.objectContaining({ valid: true, limit: 50 }),
        expect.any(AbortSignal),
      );
    });
  });

  it('renders the calm empty archive state with a link back to Home when no observations exist', async () => {
    vi.spyOn(apiClient, 'getObservations').mockResolvedValue({
      total: 0,
      limit: 50,
      items: [],
    });

    renderEvidence('/evidence');

    expect(
      await screen.findByRole('heading', { level: 2, name: 'لا تتوفر أدلة مسجلة حالياً' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'العودة إلى الرئيسية' })).toHaveAttribute('href', '/');
    expect(imageOverlayFactory).not.toHaveBeenCalled();
  });

  it('renders an Arabic 404 panel for an unknown scene_id (FE-12)', async () => {
    vi.spyOn(apiClient, 'getObservations').mockResolvedValue(realApiFixtures.observationsRecent);
    vi.spyOn(apiClient, 'getObservationDetail').mockRejectedValue(
      new ApiClientError({
        status: 404,
        errorCode: realApiFixtures.error404NotFound.error_code,
        detail: realApiFixtures.error404NotFound.detail,
        messageAr: realApiFixtures.error404NotFound.message_ar,
      }),
    );

    renderEvidence('/evidence/DOES_NOT_EXIST');

    expect(
      await screen.findByRole('heading', { level: 2, name: 'المشهد المطلوب غير موجود' }),
    ).toBeInTheDocument();
    expect(screen.getByText(realApiFixtures.error404NotFound.message_ar)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'عرض أحدث مشهد متاح' })).toHaveAttribute(
      'href',
      '/evidence',
    );
  });

  it('shows a retryable Arabic error panel (never NORMAL) when observations fail to load', async () => {
    const user = userEvent.setup();
    const obsSpy = vi
      .spyOn(apiClient, 'getObservations')
      .mockRejectedValueOnce(
        new ApiClientError({
          status: 503,
          errorCode: 'HTTP_503',
          detail: 'Unavailable',
          messageAr: 'تعذّر الاتصال بالخادم حالياً.',
        }),
      )
      .mockResolvedValue(realApiFixtures.observationsRecent);

    vi.spyOn(apiClient, 'getObservationDetail').mockResolvedValue(
      buildDetailFromSummary(realApiFixtures.observationsRecent.items[0]),
    );

    renderEvidence('/evidence');

    expect(
      await screen.findByRole('heading', { level: 2, name: 'تعذّر تحميل قائمة المشاهد الفضائية' }),
    ).toBeInTheDocument();
    expect(screen.queryByText('الوضع اعتيادي')).not.toBeInTheDocument();

    const retryButtons = screen.getAllByRole('button', { name: 'إعادة المحاولة' });
    await user.click(retryButtons[0]);

    expect(
      await screen.findByText(realApiFixtures.observationsRecent.items[0].scene_id),
    ).toBeInTheDocument();
    expect(obsSpy.mock.calls.length).toBeGreaterThanOrEqual(2);
  });
});
