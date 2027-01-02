import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent } from 'react';
import { apiClient } from '../api/client';
import type { PreviewMetadataResponse, RiverGeometryResponse } from '../api/types';
import { useApiResource } from '../hooks/useApiResource';
import { formatBaghdadDateTime } from '../utils/format';
import { Icon } from './Icon';

const FALLBACK_BOUNDS: L.LatLngBoundsLiteral = [
  [33.19, 44.475],
  [33.255, 44.54],
];

const DEFAULT_MIN_ZOOM = 11;
const DEFAULT_MAX_ZOOM = 16;
const PAN_STEP_PX = 64;

function toLeafletBounds(
  previewMeta: PreviewMetadataResponse | null,
  riverGeometry: RiverGeometryResponse | null,
): L.LatLngBoundsLiteral {
  const metaBounds = previewMeta?.leaflet_bounds;
  if (
    metaBounds &&
    metaBounds.length === 2 &&
    metaBounds[0]?.length === 2 &&
    metaBounds[1]?.length === 2
  ) {
    return [
      [metaBounds[0][0], metaBounds[0][1]],
      [metaBounds[1][0], metaBounds[1][1]],
    ];
  }
  const bbox = riverGeometry?.bbox;
  if (bbox && bbox.length === 4) {
    return [
      [bbox[1], bbox[0]],
      [bbox[3], bbox[2]],
    ];
  }
  return FALLBACK_BOUNDS;
}

function getCorridorStyle(role: unknown): L.PathOptions {
  if (role === 'aoi_bbox') {
    return {
      color: '#0B4F5C',
      weight: 1.5,
      opacity: 0.75,
      dashArray: '4 4',
      fill: false,
    };
  }
  if (role === 'downstream_monitored') {
    return {
      color: '#0B4F5C',
      weight: 2.5,
      opacity: 0.9,
      fillColor: '#0B4F5C',
      fillOpacity: 0.14,
    };
  }
  return {
    color: '#385B6E',
    weight: 2,
    opacity: 0.85,
    fillColor: '#385B6E',
    fillOpacity: 0.12,
  };
}

export interface RiverMapProps {
  sceneId: string | null;
  sceneAcquiredAt?: string | null;
  statusLoading?: boolean;
  statusError?: boolean;
  isStaleScene?: boolean;
  variant?: 'home' | 'embedded';
  initialPreviewMeta?: PreviewMetadataResponse | null;
}

/**
 * Interactive Leaflet map on backend native 10 m true-color Sentinel-2 previews +
 * static `/api/v1/geometry/river` reference corridor polygons (`FRONTEND_PRD.md` §8, `F2.3`).
 *
 * Guardrails:
 * - ZERO third-party tile layers (`L.tileLayer` is never used).
 * - ZERO plume outline (`plume_outline_included: false`).
 * - ZERO rain map layer toggle (`ADR-015 #4`, `C-01`).
 * - Lazy preview fetch: fetches preview metadata & PNG ONLY for the currently viewed `sceneId`.
 * - Full zoom, pan, reset, keyboard access, scene date display, and failure recovery.
 */
export function RiverMap({
  sceneId,
  sceneAcquiredAt = null,
  statusLoading = false,
  statusError = false,
  isStaleScene = false,
  variant = 'home',
  initialPreviewMeta = null,
}: RiverMapProps) {
  const mapCanvasRef = useRef<HTMLDivElement>(null);
  const mapInstanceRef = useRef<L.Map | null>(null);
  const riverLayerRef = useRef<L.GeoJSON | null>(null);
  const imageLayerRef = useRef<L.ImageOverlay | null>(null);

  const [showCorridor, setShowCorridor] = useState(true);
  const [imageState, setImageState] = useState<'idle' | 'loading' | 'loaded' | 'error'>('idle');
  const [imageRetry, setImageRetry] = useState<{ sceneId: string | null; count: number }>({
    sceneId: null,
    count: 0,
  });
  const [zoomLevel, setZoomLevel] = useState<number>(13);
  const [announcement, setAnnouncement] = useState<string>('');
  const effectiveImageRetryCount = imageRetry.sceneId === sceneId ? imageRetry.count : 0;

  const riverResource = useApiResource(
    (signal) => apiClient.getRiverGeometry(signal),
    [],
  );

  const matchingInitialMeta =
    sceneId && initialPreviewMeta && initialPreviewMeta.scene_id === sceneId
      ? initialPreviewMeta
      : null;

  const previewResource = useApiResource(
    (signal) => {
      if (!sceneId) {
        return Promise.reject(new Error('No sceneId provided'));
      }
      return apiClient.getPreviewMetadata(sceneId, signal);
    },
    [sceneId],
    { enabled: Boolean(sceneId) && matchingInitialMeta === null },
  );

  const previewMeta =
    matchingInitialMeta ??
    (sceneId && previewResource.status === 'success' ? previewResource.data : null);
  const riverGeometry = riverResource.status === 'success' ? riverResource.data : null;

  const activeBounds = useMemo(
    () => toLeafletBounds(previewMeta, riverGeometry),
    [previewMeta, riverGeometry],
  );

  const minZoom = previewMeta?.min_zoom ?? DEFAULT_MIN_ZOOM;
  const maxZoom = Math.max(previewMeta?.max_zoom ?? DEFAULT_MAX_ZOOM, DEFAULT_MAX_ZOOM);

  // Initialize Leaflet map once (zero third-party tile layers)
  useEffect(() => {
    const container = mapCanvasRef.current;
    if (!container) {
      return;
    }

    const paddedBounds = L.latLngBounds(FALLBACK_BOUNDS).pad(0.6);
    const map = L.map(container, {
      zoomControl: false,
      attributionControl: false,
      keyboard: false,
      zoomAnimation: false,
      fadeAnimation: false,
      markerZoomAnimation: false,
      minZoom: DEFAULT_MIN_ZOOM,
      maxZoom: DEFAULT_MAX_ZOOM,
      maxBounds: paddedBounds,
      maxBoundsViscosity: 0.85,
      zoomSnap: 0.25,
      zoomDelta: 0.5,
    });

    map.fitBounds(FALLBACK_BOUNDS, { padding: [16, 16], animate: false });
    setZoomLevel(map.getZoom());

    const handleZoomEnd = () => {
      setZoomLevel(map.getZoom());
    };
    map.on('zoomend', handleZoomEnd);

    const handleWindowResize = () => {
      if (mapInstanceRef.current === map) {
        map.invalidateSize({ animate: false });
      }
    };
    window.addEventListener('resize', handleWindowResize);

    mapInstanceRef.current = map;

    return () => {
      window.removeEventListener('resize', handleWindowResize);
      map.off('zoomend', handleZoomEnd);
      if (typeof map.stop === 'function') {
        map.stop();
      }
      map.remove();
      mapInstanceRef.current = null;
      riverLayerRef.current = null;
      imageLayerRef.current = null;
    };
  }, []);

  // Keep map zoom bounds synchronized with preview metadata
  useEffect(() => {
    const map = mapInstanceRef.current;
    if (!map) {
      return;
    }
    map.setMinZoom(minZoom);
    map.setMaxZoom(maxZoom);
    map.setMaxBounds(L.latLngBounds(activeBounds).pad(0.6));
    map.fitBounds(activeBounds, { padding: [16, 16], animate: false });
    setZoomLevel(map.getZoom());
  }, [activeBounds, minZoom, maxZoom]);

  // Mount static pre-2026 river corridor polygons (zero plume outline)
  useEffect(() => {
    const map = mapInstanceRef.current;
    if (!map) {
      return;
    }

    if (riverLayerRef.current) {
      riverLayerRef.current.remove();
      riverLayerRef.current = null;
    }

    if (!riverGeometry || !showCorridor) {
      return;
    }

    const layer = L.geoJSON(riverGeometry as unknown as GeoJSON.GeoJsonObject, {
      style: (feature) => getCorridorStyle(feature?.properties?.role),
    });
    layer.addTo(map);
    riverLayerRef.current = layer;

    return () => {
      layer.remove();
      if (riverLayerRef.current === layer) {
        riverLayerRef.current = null;
      }
    };
  }, [riverGeometry, showCorridor]);

  // Lazily mount native 10 m true-color preview PNG ONLY for the currently viewed scene
  useEffect(() => {
    const map = mapInstanceRef.current;
    if (!map) {
      return;
    }

    if (imageLayerRef.current) {
      imageLayerRef.current.remove();
      imageLayerRef.current = null;
    }

    if (!sceneId || !previewMeta || !previewMeta.preview_available) {
      setImageState('idle');
      return;
    }

    setImageState('loading');
    const imageUrl = apiClient.getPreviewImageUrl(sceneId, effectiveImageRetryCount);
    const bounds = toLeafletBounds(previewMeta, null);
    const overlay = L.imageOverlay(imageUrl, bounds, {
      alt: `معاينة فضائية بالألوان الحقيقية بدقة 10 أمتار للمشهد ${sceneId}`,
      interactive: false,
    });

    const handleLoad = () => {
      setImageState('loaded');
    };
    const handleError = () => {
      overlay.remove();
      if (imageLayerRef.current === overlay) {
        imageLayerRef.current = null;
      }
      setImageState('error');
    };

    overlay.on('load', handleLoad);
    overlay.on('error', handleError);
    overlay.addTo(map);

    if (riverLayerRef.current) {
      riverLayerRef.current.bringToFront();
    }

    imageLayerRef.current = overlay;

    return () => {
      overlay.off('load', handleLoad);
      overlay.off('error', handleError);
      overlay.remove();
      if (imageLayerRef.current === overlay) {
        imageLayerRef.current = null;
      }
    };
  }, [sceneId, previewMeta, effectiveImageRetryCount]);

  const handleZoomIn = useCallback(() => {
    const map = mapInstanceRef.current;
    if (!map) {
      return;
    }
    map.zoomIn();
    const nextZoom = map.getZoom();
    setZoomLevel(nextZoom);
    setAnnouncement(`تم تكبير الخريطة إلى المستوى ${nextZoom}`);
  }, []);

  const handleZoomOut = useCallback(() => {
    const map = mapInstanceRef.current;
    if (!map) {
      return;
    }
    map.zoomOut();
    const nextZoom = map.getZoom();
    setZoomLevel(nextZoom);
    setAnnouncement(`تم تصغير الخريطة إلى المستوى ${nextZoom}`);
  }, []);

  const handleReset = useCallback(() => {
    const map = mapInstanceRef.current;
    if (!map) {
      return;
    }
    map.fitBounds(activeBounds, { padding: [16, 16] });
    const nextZoom = map.getZoom();
    setZoomLevel(nextZoom);
    setAnnouncement('تمت إعادة ضبط عرض الخريطة إلى منطقة التقاء ديالى بدجلة');
  }, [activeBounds]);

  const handleRetryMap = useCallback(() => {
    if (riverResource.status === 'error') {
      riverResource.retry();
    }
    if (sceneId && previewResource.status === 'error') {
      previewResource.retry();
    }
    if (imageState === 'error') {
      setImageRetry((prev) => ({
        sceneId,
        count: (prev.sceneId === sceneId ? prev.count : 0) + 1,
      }));
    }
  }, [riverResource, previewResource, sceneId, imageState]);

  const handleMapKeyDown = useCallback(
    (event: KeyboardEvent<HTMLDivElement>) => {
      const map = mapInstanceRef.current;
      if (!map) {
        return;
      }

      switch (event.key) {
        case 'ArrowUp':
          event.preventDefault();
          map.panBy([0, -PAN_STEP_PX]);
          setAnnouncement('تم تحريك الخريطة شمالاً');
          break;
        case 'ArrowDown':
          event.preventDefault();
          map.panBy([0, PAN_STEP_PX]);
          setAnnouncement('تم تحريك الخريطة جنوباً');
          break;
        case 'ArrowLeft':
          event.preventDefault();
          map.panBy([-PAN_STEP_PX, 0]);
          setAnnouncement('تم تحريك الخريطة غرباً');
          break;
        case 'ArrowRight':
          event.preventDefault();
          map.panBy([PAN_STEP_PX, 0]);
          setAnnouncement('تم تحريك الخريطة شرقاً');
          break;
        case '+':
        case '=':
          event.preventDefault();
          handleZoomIn();
          break;
        case '-':
        case '_':
          event.preventDefault();
          handleZoomOut();
          break;
        case '0':
        case 'Home':
        case 'r':
        case 'R':
          event.preventDefault();
          handleReset();
          break;
        default:
          break;
      }
    },
    [handleZoomIn, handleZoomOut, handleReset],
  );

  const formattedSceneDate = formatBaghdadDateTime(
    previewMeta?.acquired_at ?? sceneAcquiredAt,
  );

  const hasPreviewMetaError =
    Boolean(sceneId) && matchingInitialMeta === null && previewResource.status === 'error';
  const hasImageLoadError = imageState === 'error';
  const isPreviewUnavailable =
    Boolean(sceneId) && previewMeta !== null && !previewMeta.preview_available;
  const isPreviewLoading =
    statusLoading ||
    (Boolean(sceneId) && matchingInitialMeta === null && previewResource.status === 'loading') ||
    imageState === 'loading';

  const failureMessageAr = hasPreviewMetaError
    ? previewResource.error?.messageAr ??
      'تعذّر جلب بيانات المعاينة الفضائية لهذا المشهد.'
    : hasImageLoadError
      ? 'تعذّر تحميل صورة المعاينة الفضائية لهذا المشهد. يمكنك إعادة المحاولة مع بقاء حدود ممر النهر المرجعية معروضة.'
      : null;

  return (
    <section
      aria-label="الخريطة الفضائية"
      className={variant === 'embedded' ? 'river-map-embedded' : 'home-map-col'}
    >
      <div className="river-map-topbar">
        <div className="river-map-scene-pill" aria-label="تاريخ الصورة المعروضة على الخريطة">
          <Icon name="satellite" size={18} />
          {formattedSceneDate ? (
            <span>
              تاريخ الصورة:{' '}
              <bdi className="ltr-inline" dir="ltr">
                {formattedSceneDate}
              </bdi>{' '}
              بتوقيت بغداد
              {isStaleScene ? ' (قديمة)' : ''}
            </span>
          ) : statusLoading ? (
            <span>جارٍ تحميل بيانات المشهد الفضائي...</span>
          ) : statusError ? (
            <span>تعذّر تحديد أحدث مشهد فضائي</span>
          ) : (
            <span>لا توجد صورة فضائية صالحة مسجّلة</span>
          )}
        </div>

        <div className="river-map-toolbar" role="toolbar" aria-label="أدوات التحكم بالخريطة">
          <button
            type="button"
            className="map-tool-btn"
            aria-label="تكبير الخريطة"
            title="تكبير الخريطة (+)"
            onClick={handleZoomIn}
            disabled={zoomLevel >= maxZoom}
          >
            <Icon name="plus" size={18} />
          </button>

          <button
            type="button"
            className="map-tool-btn"
            aria-label="تصغير الخريطة"
            title="تصغير الخريطة (-)"
            onClick={handleZoomOut}
            disabled={zoomLevel <= minZoom}
          >
            <Icon name="minus" size={18} />
          </button>

          <button
            type="button"
            className="map-tool-btn map-tool-btn--labeled"
            aria-label="إعادة ضبط عرض الخريطة"
            title="إعادة الضبط (0)"
            onClick={handleReset}
          >
            <Icon name="reset" size={16} />
            <span>إعادة الضبط</span>
          </button>

          <button
            type="button"
            className={
              showCorridor
                ? 'map-tool-btn map-tool-btn--labeled map-tool-btn--active'
                : 'map-tool-btn map-tool-btn--labeled'
            }
            aria-pressed={showCorridor}
            aria-label="إظهار أو إخفاء ممر النهر المرجعي"
            onClick={() => setShowCorridor((visible) => !visible)}
          >
            <Icon name="layers" size={16} />
            <span>ممر النهر</span>
          </button>
        </div>
      </div>

      {failureMessageAr ? (
        <div className="river-map-alert" role="alert">
          <div className="river-map-alert__content">
            <Icon name="error" size={18} />
            <span>{failureMessageAr}</span>
          </div>
          <button type="button" className="btn-action" onClick={handleRetryMap}>
            <Icon name="refresh" size={16} />
            <span>إعادة المحاولة</span>
          </button>
        </div>
      ) : null}

      {isPreviewUnavailable ? (
        <div className="river-map-notice" role="status">
          <Icon name="info" size={18} />
          <span>
            لا تتوفر صورة معاينة بالألوان الحقيقية لهذا المشهد؛ تُعرض مضلعات ممر النهر المرجعية فقط.
          </span>
        </div>
      ) : null}

      {!statusLoading && !statusError && !sceneId ? (
        <div className="river-map-notice" role="status">
          <Icon name="cloud_off" size={18} />
          <span>
            لا توجد صورة فضائية صالحة متاحة للعرض حالياً؛ تُعرض مضلعات ممر النهر المرجعية فقط.
          </span>
        </div>
      ) : null}

      {riverResource.status === 'error' ? (
        <div className="river-map-notice" role="status">
          <Icon name="info" size={18} />
          <span>تعذّر تحميل مضلعات ممر النهر المرجعية.</span>
        </div>
      ) : null}

      <div className="river-map-stage">
        <div
          ref={mapCanvasRef}
          className="river-map-canvas"
          tabIndex={0}
          role="application"
          aria-label="خريطة تفاعلية لالتقاء نهر ديالى بنهر دجلة؛ استخدم مفاتيح الأسهم للتحريك و+ للتكبير و- للتصغير و0 لإعادة الضبط"
          onKeyDown={handleMapKeyDown}
        />

        {isPreviewLoading && !failureMessageAr ? (
          <div className="river-map-loading-chip" role="status" aria-live="polite">
            <Icon name="hourglass" size={16} />
            <span>جارٍ تحميل الصورة الفضائية...</span>
          </div>
        ) : null}
      </div>

      <footer className="river-map-footer">
        <div className="river-map-legend" aria-label="دليل الخريطة">
          <span className="river-map-legend__item">
            <span className="river-map-swatch river-map-swatch--downstream" aria-hidden="true" />
            <span>ممر دجلة المرصود أسفل مصب ديالى</span>
          </span>
          <span className="river-map-legend__item">
            <span className="river-map-swatch river-map-swatch--upstream" aria-hidden="true" />
            <span>الممر المرجعي أعلى المصب</span>
          </span>
        </div>

        <p className="river-map-caption">
          صورة <bdi className="ltr-inline" dir="ltr">Sentinel-2</bdi> حقيقية بدقة{' '}
          <bdi className="ltr-inline" dir="ltr">10 m</bdi> دون خرائط خارجية ودون رسم حدود البقعة.
          استخدم الأسهم للتحريك و<bdi className="ltr-inline" dir="ltr">+</bdi>/
          <bdi className="ltr-inline" dir="ltr">-</bdi> للتكبير و
          <bdi className="ltr-inline" dir="ltr">0</bdi> لإعادة الضبط.
        </p>
      </footer>

      <span className="sr-only" aria-live="polite">
        {announcement}
      </span>
    </section>
  );
}
