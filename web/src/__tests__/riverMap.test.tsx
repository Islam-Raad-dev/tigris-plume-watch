import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { apiClient, ApiClientError } from '../api/client';
import { realApiFixtures } from '../test/fixtures/apiFixtures';

type EventHandler = () => void;

const leafletMockState = vi.hoisted(() => {
  const imageListeners = new Map<string, Set<EventHandler>>();
  let currentZoom = 13;

  const mapMock = {
    fitBounds: vi.fn(() => {
      currentZoom = 13;
      return mapMock;
    }),
    getZoom: vi.fn(() => currentZoom),
    zoomIn: vi.fn(() => {
      currentZoom = Math.min(16, currentZoom + 0.5);
      return mapMock;
    }),
    zoomOut: vi.fn(() => {
      currentZoom = Math.max(11, currentZoom - 0.5);
      return mapMock;
    }),
    panBy: vi.fn(),
    setMinZoom: vi.fn(),
    setMaxZoom: vi.fn(),
    setMaxBounds: vi.fn(),
    invalidateSize: vi.fn(),
    on: vi.fn(),
    off: vi.fn(),
    remove: vi.fn(),
  };

  const geoJsonLayer = {
    addTo: vi.fn(),
    remove: vi.fn(),
    bringToFront: vi.fn(),
  };

  const imageOverlayLayer = {
    addTo: vi.fn(),
    remove: vi.fn(),
    on: vi.fn((event: string, handler: EventHandler) => {
      if (!imageListeners.has(event)) {
        imageListeners.set(event, new Set());
      }
      imageListeners.get(event)!.add(handler);
      return imageOverlayLayer;
    }),
    off: vi.fn((event: string, handler: EventHandler) => {
      imageListeners.get(event)?.delete(handler);
      return imageOverlayLayer;
    }),
  };

  const tileLayerMock = vi.fn();
  const mapFactory = vi.fn(() => mapMock);
  const geoJSONFactory = vi.fn(() => geoJsonLayer);
  const imageOverlayFactory = vi.fn<
    (url: string, bounds: unknown, options?: unknown) => typeof imageOverlayLayer
  >(() => imageOverlayLayer);
  const latLngBoundsFactory = vi.fn(() => ({
    pad: vi.fn(() => 'padded-bounds'),
  }));

  return {
    reset() {
      currentZoom = 13;
      imageListeners.clear();
      vi.clearAllMocks();
    },
    emitImageEvent(event: 'load' | 'error') {
      for (const handler of imageListeners.get(event) ?? []) {
        handler();
      }
    },
    mapMock,
    geoJsonLayer,
    imageOverlayLayer,
    tileLayerMock,
    mapFactory,
    geoJSONFactory,
    imageOverlayFactory,
    latLngBoundsFactory,
  };
});

vi.mock('leaflet', () => ({
  default: {
    map: leafletMockState.mapFactory,
    geoJSON: leafletMockState.geoJSONFactory,
    imageOverlay: leafletMockState.imageOverlayFactory,
    latLngBounds: leafletMockState.latLngBoundsFactory,
    tileLayer: leafletMockState.tileLayerMock,
  },
}));

import { RiverMap } from '../components/RiverMap';

describe('Interactive RiverMap over backend 10 m previews (F2.3, FE-07, PRD §8)', () => {
  beforeEach(() => {
    leafletMockState.reset();
    vi.spyOn(apiClient, 'getRiverGeometry').mockResolvedValue(realApiFixtures.riverGeometry);
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('mounts preview PNG lazily with zero third-party tiles, zero plume outline, and displays scene date', async () => {
    const previewSpy = vi
      .spyOn(apiClient, 'getPreviewMetadata')
      .mockResolvedValue(realApiFixtures.previewMetaApr05);

    render(
      <RiverMap
        sceneId="S2C_38SMB_20260405_0_L2A"
        sceneAcquiredAt={realApiFixtures.previewMetaApr05.acquired_at}
      />,
    );

    await waitFor(() => {
      expect(leafletMockState.imageOverlayFactory).toHaveBeenCalledTimes(1);
    });

    expect(previewSpy).toHaveBeenCalledWith('S2C_38SMB_20260405_0_L2A', expect.any(AbortSignal));
    expect(leafletMockState.tileLayerMock).not.toHaveBeenCalled();
    expect(leafletMockState.imageOverlayFactory).toHaveBeenCalledWith(
      '/api/v1/observations/S2C_38SMB_20260405_0_L2A/preview',
      realApiFixtures.previewMetaApr05.leaflet_bounds,
      expect.objectContaining({ interactive: false }),
    );
    expect(leafletMockState.geoJSONFactory).toHaveBeenCalledTimes(1);

    // Scene date shown on map in LTR isolation + no rain layer toggle + no plume outline note
    const dateNode = screen.getByText('2026-04-05 11:00');
    expect(dateNode.tagName).toBe('BDI');
    expect(dateNode).toHaveAttribute('dir', 'ltr');
    expect(screen.getByText(/دون خرائط خارجية ودون رسم حدود البقعة/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /الأمطار/ })).not.toBeInTheDocument();
  });

  it('does NOT fetch preview metadata when sceneId is null and keeps static river polygons', async () => {
    const previewSpy = vi.spyOn(apiClient, 'getPreviewMetadata');

    render(<RiverMap sceneId={null} />);

    await waitFor(() => {
      expect(leafletMockState.geoJSONFactory).toHaveBeenCalledTimes(1);
    });

    expect(previewSpy).not.toHaveBeenCalled();
    expect(leafletMockState.imageOverlayFactory).not.toHaveBeenCalled();
    expect(
      screen.getByText(/لا توجد صورة فضائية صالحة متاحة للعرض حالياً/),
    ).toBeInTheDocument();
  });

  it('supports zoom in, zoom out, reset, corridor toggle, and full keyboard navigation', async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, 'getPreviewMetadata').mockResolvedValue(realApiFixtures.previewMetaApr05);

    render(
      <RiverMap
        sceneId="S2C_38SMB_20260405_0_L2A"
        sceneAcquiredAt={realApiFixtures.previewMetaApr05.acquired_at}
      />,
    );

    await waitFor(() => {
      expect(leafletMockState.imageOverlayFactory).toHaveBeenCalledTimes(1);
    });

    // Toolbar buttons
    await user.click(screen.getByRole('button', { name: 'تكبير الخريطة' }));
    expect(leafletMockState.mapMock.zoomIn).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole('button', { name: 'تصغير الخريطة' }));
    expect(leafletMockState.mapMock.zoomOut).toHaveBeenCalledTimes(1);

    const fitCallsBeforeReset = leafletMockState.mapMock.fitBounds.mock.calls.length;
    await user.click(screen.getByRole('button', { name: 'إعادة ضبط عرض الخريطة' }));
    expect(leafletMockState.mapMock.fitBounds.mock.calls.length).toBeGreaterThan(
      fitCallsBeforeReset,
    );

    // Corridor overlay toggle
    const corridorBtn = screen.getByRole('button', { name: 'إظهار أو إخفاء ممر النهر المرجعي' });
    expect(corridorBtn).toHaveAttribute('aria-pressed', 'true');
    await user.click(corridorBtn);
    expect(corridorBtn).toHaveAttribute('aria-pressed', 'false');
    expect(leafletMockState.geoJsonLayer.remove).toHaveBeenCalled();

    // Keyboard pan, zoom, and reset on focusable map viewport
    const mapApp = screen.getByRole('application');
    mapApp.focus();
    expect(mapApp).toHaveFocus();

    fireEvent.keyDown(mapApp, { key: 'ArrowUp' });
    fireEvent.keyDown(mapApp, { key: 'ArrowDown' });
    fireEvent.keyDown(mapApp, { key: 'ArrowLeft' });
    fireEvent.keyDown(mapApp, { key: 'ArrowRight' });
    expect(leafletMockState.mapMock.panBy).toHaveBeenCalledWith([0, -64]);
    expect(leafletMockState.mapMock.panBy).toHaveBeenCalledWith([0, 64]);
    expect(leafletMockState.mapMock.panBy).toHaveBeenCalledWith([-64, 0]);
    expect(leafletMockState.mapMock.panBy).toHaveBeenCalledWith([64, 0]);

    fireEvent.keyDown(mapApp, { key: '+' });
    expect(leafletMockState.mapMock.zoomIn).toHaveBeenCalledTimes(2);

    fireEvent.keyDown(mapApp, { key: '-' });
    expect(leafletMockState.mapMock.zoomOut).toHaveBeenCalledTimes(2);

    const fitCallsBeforeKeyReset = leafletMockState.mapMock.fitBounds.mock.calls.length;
    fireEvent.keyDown(mapApp, { key: '0' });
    expect(leafletMockState.mapMock.fitBounds.mock.calls.length).toBeGreaterThan(
      fitCallsBeforeKeyReset,
    );
  });

  it('shows accessible failure state with working retry on image overlay error and metadata error', async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, 'getPreviewMetadata').mockResolvedValue(realApiFixtures.previewMetaApr05);

    const { unmount } = render(
      <RiverMap
        sceneId="S2C_38SMB_20260405_0_L2A"
        sceneAcquiredAt={realApiFixtures.previewMetaApr05.acquired_at}
      />,
    );

    await waitFor(() => {
      expect(leafletMockState.imageOverlayFactory).toHaveBeenCalledTimes(1);
    });

    // Trigger PNG image load failure
    act(() => {
      leafletMockState.emitImageEvent('error');
    });

    const alert = screen.getByRole('alert');
    expect(alert).toHaveTextContent('تعذّر تحميل صورة المعاينة الفضائية لهذا المشهد');

    await user.click(screen.getByRole('button', { name: 'إعادة المحاولة' }));
    await waitFor(() => {
      expect(leafletMockState.imageOverlayFactory).toHaveBeenCalledTimes(2);
    });

    act(() => {
      leafletMockState.emitImageEvent('load');
    });
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    unmount();

    // Preview metadata API failure + retry recovery
    vi.restoreAllMocks();
    leafletMockState.reset();
    vi.spyOn(apiClient, 'getRiverGeometry').mockResolvedValue(realApiFixtures.riverGeometry);
    const metaSpy = vi
      .spyOn(apiClient, 'getPreviewMetadata')
      .mockRejectedValueOnce(
        new ApiClientError({
          status: 503,
          errorCode: 'PREVIEW_FETCH_FAILED',
          detail: 'Transient S3 error',
          messageAr: 'تعذّر تحميل صورة المعاينة الفضائية من المصدر الخارجي مؤقتاً؛ يُرجى المحاولة لاحقاً.',
        }),
      )
      .mockResolvedValueOnce(realApiFixtures.previewMetaApr05);

    render(<RiverMap sceneId="S2C_38SMB_20260405_0_L2A" />);

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'تعذّر تحميل صورة المعاينة الفضائية من المصدر الخارجي مؤقتاً',
    );
    await user.click(screen.getByRole('button', { name: 'إعادة المحاولة' }));

    await waitFor(() => {
      expect(metaSpy).toHaveBeenCalledTimes(2);
      expect(leafletMockState.imageOverlayFactory).toHaveBeenCalledTimes(1);
    });
  });

  it('uses a distinct retry query parameter on each image retry so the browser sends a fresh request', async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, 'getPreviewMetadata').mockResolvedValue(realApiFixtures.previewMetaApr05);

    const { rerender } = render(
      <RiverMap
        sceneId="S2C_38SMB_20260405_0_L2A"
        sceneAcquiredAt={realApiFixtures.previewMetaApr05.acquired_at}
      />,
    );

    await waitFor(() => {
      expect(leafletMockState.imageOverlayFactory).toHaveBeenCalledTimes(1);
    });
    const firstUrl = leafletMockState.imageOverlayFactory.mock.calls[0]?.[0];
    expect(firstUrl).toBe('/api/v1/observations/S2C_38SMB_20260405_0_L2A/preview');

    // First failure -> click Retry -> must request a new URL with retry=1
    act(() => {
      leafletMockState.emitImageEvent('error');
    });
    await user.click(screen.getByRole('button', { name: 'إعادة المحاولة' }));
    await waitFor(() => {
      expect(leafletMockState.imageOverlayFactory).toHaveBeenCalledTimes(2);
    });
    const secondUrl = leafletMockState.imageOverlayFactory.mock.calls[1]?.[0];
    expect(secondUrl).toBe('/api/v1/observations/S2C_38SMB_20260405_0_L2A/preview?retry=1');
    expect(secondUrl).not.toBe(firstUrl);

    // Second failure -> click Retry -> must request another distinct URL with retry=2
    act(() => {
      leafletMockState.emitImageEvent('error');
    });
    await user.click(screen.getByRole('button', { name: 'إعادة المحاولة' }));
    await waitFor(() => {
      expect(leafletMockState.imageOverlayFactory).toHaveBeenCalledTimes(3);
    });
    const thirdUrl = leafletMockState.imageOverlayFactory.mock.calls[2]?.[0];
    expect(thirdUrl).toBe('/api/v1/observations/S2C_38SMB_20260405_0_L2A/preview?retry=2');
    expect(thirdUrl).not.toBe(secondUrl);

    act(() => {
      leafletMockState.emitImageEvent('load');
    });
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();

    // Switching to another scene resets the retry counter back to clean URL
    vi.spyOn(apiClient, 'getPreviewMetadata').mockResolvedValue({
      ...realApiFixtures.previewMetaApr05,
      scene_id: 'S2A_38SMB_20260414_0_L2A',
    });
    rerender(
      <RiverMap
        sceneId="S2A_38SMB_20260414_0_L2A"
        sceneAcquiredAt="2026-04-14T07:51:00Z"
      />,
    );
    await waitFor(() => {
      expect(leafletMockState.imageOverlayFactory).toHaveBeenLastCalledWith(
        '/api/v1/observations/S2A_38SMB_20260414_0_L2A/preview',
        expect.anything(),
        expect.anything(),
      );
    });
  });

  it('handles preview_available=false cleanly without mounting imageOverlay', async () => {
    vi.spyOn(apiClient, 'getPreviewMetadata').mockResolvedValue({
      ...realApiFixtures.previewMetaApr05,
      preview_available: false,
      cached: false,
      size_bytes: null,
    });

    render(<RiverMap sceneId="S2B_38SMB_20180320_1_L2A" />);

    expect(
      await screen.findByText(/لا تتوفر صورة معاينة بالألوان الحقيقية لهذا المشهد/),
    ).toBeInTheDocument();
    expect(leafletMockState.imageOverlayFactory).not.toHaveBeenCalled();
  });
});
