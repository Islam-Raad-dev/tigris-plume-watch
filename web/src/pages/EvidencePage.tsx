import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ApiClientError,
  apiClient,
  getNextInclusiveToDate,
  mergeObservationsDeduped,
} from '../api/client';
import type { ObservationSummaryResponse } from '../api/types';
import { ErrorPanel, LoadingPanel } from '../components/ApiStatePanels';
import { EvidenceSceneDetail } from '../components/EvidenceSceneDetail';
import { HamrinRainChart } from '../components/HamrinRainChart';
import { Icon } from '../components/Icon';
import { useApiResource } from '../hooks/useApiResource';
import { formatPlatformLabel } from '../utils/evidence';
import { formatIsoDate, formatPercent } from '../utils/format';

const OBSERVATIONS_PAGE_SIZE = 50;
const REJECTED_SUMMARY_LIMIT = 10;

type ValidityFilter = 'all' | 'valid' | 'rejected';

interface AppliedObservationFilters {
  validity: ValidityFilter;
  from: string;
  to: string;
}

function validityToQueryParam(validity: ValidityFilter): boolean | undefined {
  if (validity === 'valid') {
    return true;
  }
  if (validity === 'rejected') {
    return false;
  }
  return undefined;
}

export function EvidencePage() {
  const { sceneId: routeSceneId } = useParams<{ sceneId?: string }>();
  const navigate = useNavigate();

  const [draftFrom, setDraftFrom] = useState('');
  const [draftTo, setDraftTo] = useState('');
  const [dateRangeError, setDateRangeError] = useState<string | null>(null);
  const [appliedFilters, setAppliedFilters] = useState<AppliedObservationFilters>({
    validity: 'all',
    from: '',
    to: '',
  });

  const [extraItems, setExtraItems] = useState<ObservationSummaryResponse[]>([]);
  const [loadingMore, setLoadingMore] = useState(false);
  const [loadMoreError, setLoadMoreError] = useState<string | null>(null);
  const [reachedEnd, setReachedEnd] = useState(false);

  const validQueryParam = validityToQueryParam(appliedFilters.validity);
  const hasActiveFilter =
    appliedFilters.validity !== 'all' ||
    appliedFilters.from.length > 0 ||
    appliedFilters.to.length > 0;

  // Primary observations list (newest first, up to 50 per page)
  const observationsResource = useApiResource(
    (signal) =>
      apiClient.getObservations(
        {
          from: appliedFilters.from || undefined,
          to: appliedFilters.to || undefined,
          limit: OBSERVATIONS_PAGE_SIZE,
          valid: validQueryParam,
        },
        signal,
      ),
    [appliedFilters.from, appliedFilters.to, validQueryParam],
  );

  // Recent rejected scenes summary (matching design/screens/evidence/Evidence.png)
  const rejectedResource = useApiResource(
    (signal) =>
      apiClient.getObservations(
        {
          valid: false,
          limit: REJECTED_SUMMARY_LIMIT,
        },
        signal,
      ),
    [],
  );

  // Reset loaded-more pages whenever filters or primary list retry change
  useEffect(() => {
    setExtraItems([]);
    setLoadMoreError(null);
    setReachedEnd(false);
  }, [appliedFilters.from, appliedFilters.to, validQueryParam, observationsResource.fetchedAt]);

  const initialItems =
    observationsResource.status === 'success' && observationsResource.data
      ? observationsResource.data.items
      : [];
  const totalMatching =
    observationsResource.status === 'success' && observationsResource.data
      ? observationsResource.data.total
      : 0;

  const observationsList =
    extraItems.length > 0
      ? mergeObservationsDeduped(initialItems, extraItems)
      : initialItems;

  const selectedSceneId = routeSceneId ?? observationsList[0]?.scene_id ?? null;

  // Fetch full detail ONLY for the currently viewed scene
  const detailResource = useApiResource(
    (signal) => {
      if (!selectedSceneId) {
        return Promise.reject(new Error('No selected scene'));
      }
      return apiClient.getObservationDetail(selectedSceneId, signal);
    },
    [selectedSceneId],
    { enabled: Boolean(selectedSceneId) },
  );

  const canLoadOlder =
    observationsResource.status === 'success' &&
    observationsList.length > 0 &&
    observationsList.length < totalMatching &&
    !reachedEnd;

  const handleLoadOlder = useCallback(async () => {
    const nextTo = getNextInclusiveToDate(observationsList);
    if (!nextTo || loadingMore) {
      return;
    }

    setLoadingMore(true);
    setLoadMoreError(null);

    try {
      const response = await apiClient.getObservations({
        from: appliedFilters.from || undefined,
        to: nextTo,
        limit: OBSERVATIONS_PAGE_SIZE,
        valid: validQueryParam,
      });

      const merged = mergeObservationsDeduped(observationsList, response.items);
      const addedCount = merged.length - observationsList.length;

      if (addedCount > 0) {
        setExtraItems((prev) => mergeObservationsDeduped(prev, response.items));
      }
      if (response.items.length < OBSERVATIONS_PAGE_SIZE || addedCount === 0) {
        setReachedEnd(true);
      }
    } catch (err: unknown) {
      const message =
        err instanceof ApiClientError
          ? err.messageAr
          : 'تعذّر تحميل المشاهد الأقدم حالياً. يرجى المحاولة مرة أخرى.';
      setLoadMoreError(message);
    } finally {
      setLoadingMore(false);
    }
  }, [observationsList, loadingMore, appliedFilters.from, validQueryParam]);

  const handleApplyDateFilter = useCallback(
    (event: FormEvent<HTMLFormElement>) => {
      event.preventDefault();
      if (draftFrom && draftTo && draftFrom > draftTo) {
        setDateRangeError('يجب أن يكون تاريخ البداية أقدم من أو مساوياً لتاريخ النهاية.');
        return;
      }
      setDateRangeError(null);
      setAppliedFilters((prev) => ({
        ...prev,
        from: draftFrom,
        to: draftTo,
      }));
    },
    [draftFrom, draftTo],
  );

  const handleResetFilters = useCallback(() => {
    setDraftFrom('');
    setDraftTo('');
    setDateRangeError(null);
    setAppliedFilters({
      validity: 'all',
      from: '',
      to: '',
    });
  }, []);

  const handleSelectScene = useCallback(
    (sceneId: string) => {
      navigate(`/evidence/${encodeURIComponent(sceneId)}`);
    },
    [navigate],
  );

  const isEmptyArchive =
    !routeSceneId &&
    !hasActiveFilter &&
    observationsResource.status === 'success' &&
    observationsList.length === 0;

  const isDetailNotFound =
    Boolean(selectedSceneId) &&
    detailResource.status === 'error' &&
    detailResource.error?.status === 404;

  return (
    <div className="reading-page">
      <div className="reading-container">
        <header className="page-header">
          <h1 className="page-title">الأدلة</h1>
          <p className="page-subtitle">
            الأدلة المرصودة لالتقاء نهر ديالى بنهر دجلة: أحدث مشهد فضائي، قائمة التواريخ السابقة،
            وأسباب رفض الصور.
          </p>
        </header>

        {isEmptyArchive ? (
          <section className="empty-state-panel" aria-labelledby="evidence-empty-heading">
            <div className="empty-state-panel__header">
              <span className="empty-state-panel__icon" aria-hidden="true">
                <Icon name="satellite" size={24} />
              </span>
              <h2 id="evidence-empty-heading" className="section-heading">
                لا تتوفر أدلة مسجلة حالياً
              </h2>
            </div>
            <p className="prose-text">
              لم تُسجّل صور فضائية صالحة أو مرفوضة في الأرشيف بعد. عند توفر بيانات جديدة ستظهر هنا
              مباشرة. لا يعني غياب الأدلة أن مياه النهر آمنة.
            </p>
            <Link to="/" className="btn-action btn-action--tinted">
              <Icon name="arrow_home" size={18} />
              <span>العودة إلى الرئيسية</span>
            </Link>
          </section>
        ) : (
          <>
            {/* Selected / Latest Scene Detail */}
            <div className="evidence-detail-slot">
            {!selectedSceneId && observationsResource.status === 'loading' ? (
              <LoadingPanel
                label="جارٍ تحميل أحدث مشهد فضائي وقائمة الأدلة..."
                isSlowWake={observationsResource.isSlowWake}
                onRetry={observationsResource.retry}
              />
            ) : !selectedSceneId &&
              observationsResource.status === 'error' &&
              observationsResource.error ? (
              <ErrorPanel
                title="تعذّر تحميل قائمة المشاهد الفضائية"
                error={observationsResource.error}
                onRetry={observationsResource.retry}
              />
            ) : isDetailNotFound && detailResource.error ? (
              <section className="not-found-section" role="alert">
                <span className="not-found-code tabular-nums">404</span>
                <h2 className="section-heading">المشهد المطلوب غير موجود</h2>
                <p className="prose-text">{detailResource.error.messageAr}</p>
                {selectedSceneId ? (
                  <p className="muted-text">
                    معرّف المشهد المطلوب:{' '}
                    <bdi className="ltr-inline" dir="ltr">
                      {selectedSceneId}
                    </bdi>
                  </p>
                ) : null}
                <div className="evidence-actions-row">
                  <Link to="/evidence" className="btn-action btn-action--tinted">
                    <Icon name="fact_check" size={18} />
                    <span>عرض أحدث مشهد متاح</span>
                  </Link>
                  <Link to="/" className="btn-action">
                    <Icon name="arrow_home" size={18} />
                    <span>العودة إلى الرئيسية</span>
                  </Link>
                </div>
              </section>
            ) : selectedSceneId && detailResource.status === 'loading' ? (
              <LoadingPanel
                label="جارٍ تحميل تفاصيل المشهد الفضائي..."
                isSlowWake={detailResource.isSlowWake}
                onRetry={detailResource.retry}
              />
            ) : selectedSceneId && detailResource.status === 'error' && detailResource.error ? (
              <ErrorPanel
                title="تعذّر تحميل تفاصيل المشهد الفضائي"
                error={detailResource.error}
                onRetry={detailResource.retry}
              />
            ) : detailResource.status === 'success' && detailResource.data ? (
              <EvidenceSceneDetail detail={detailResource.data} />
            ) : null}
            </div>

            <hr className="divider" />

            {/* Hamrin Basin Rainfall Chart (F3.2, Q-01: missing days visibly missing, never 0) */}
            <HamrinRainChart
              selectedSceneDate={
                detailResource.status === 'success' && detailResource.data
                  ? detailResource.data.acquired_date
                  : (observationsList.find((item) => item.scene_id === selectedSceneId)
                      ?.acquired_date ?? null)
              }
              defaultPeriodMode={routeSceneId ? 'scene' : 'live'}
            />

            <hr className="divider" />

            {/* Archive Date List (F3.1 + ADR-023 Q-03 inclusive `to` pagination + dedupe) */}
            <section className="evidence-section" aria-labelledby="evidence-archive-heading">
              <div className="evidence-section__header">
                <div>
                  <h2 id="evidence-archive-heading" className="section-heading">
                    سجل التواريخ والمشاهد السابقة
                  </h2>
                  <p className="muted-text">
                    اختر أي تاريخ لمعاينة صورته الفضائية وقراءاته البصرية. تُحمَّل صورة المعاينة فقط
                    للمشهد الذي تفتحه.
                  </p>
                </div>

                {observationsResource.status === 'success' ? (
                  <span className="evidence-count tabular-nums">
                    عرض <bdi className="ltr-inline" dir="ltr">{observationsList.length}</bdi> من أصل{' '}
                    <bdi className="ltr-inline" dir="ltr">{totalMatching}</bdi> مشهد
                  </span>
                ) : null}
              </div>

              <div className="evidence-filters">
                <div
                  className="filter-segmented"
                  role="group"
                  aria-label="تصفية المشاهد حسب الجودة"
                >
                  {(
                    [
                      { key: 'all', label: 'جميع المشاهد' },
                      { key: 'valid', label: 'الصالحة فقط' },
                      { key: 'rejected', label: 'المرفوضة فقط' },
                    ] as const
                  ).map((option) => (
                    <button
                      key={option.key}
                      type="button"
                      className={
                        appliedFilters.validity === option.key
                          ? 'filter-tab filter-tab--active'
                          : 'filter-tab'
                      }
                      aria-pressed={appliedFilters.validity === option.key}
                      onClick={() =>
                        setAppliedFilters((prev) => ({ ...prev, validity: option.key }))
                      }
                    >
                      {option.label}
                    </button>
                  ))}
                </div>

                <form className="date-filter-form" onSubmit={handleApplyDateFilter} noValidate>
                  <label className="date-field">
                    <span className="date-field__label">من تاريخ</span>
                    <input
                      type="date"
                      className="date-field__input ltr-inline"
                      value={draftFrom}
                      onChange={(event) => setDraftFrom(event.target.value)}
                    />
                  </label>

                  <label className="date-field">
                    <span className="date-field__label">إلى تاريخ</span>
                    <input
                      type="date"
                      className="date-field__input ltr-inline"
                      value={draftTo}
                      onChange={(event) => setDraftTo(event.target.value)}
                    />
                  </label>

                  <div className="date-filter-actions">
                    <button type="submit" className="btn-action btn-action--tinted">
                      تطبيق
                    </button>
                    {hasActiveFilter || draftFrom || draftTo ? (
                      <button type="button" className="btn-action" onClick={handleResetFilters}>
                        إعادة التعيين
                      </button>
                    ) : null}
                  </div>
                </form>

                {dateRangeError ? (
                  <p className="field-error" role="alert">
                    {dateRangeError}
                  </p>
                ) : null}
              </div>

              {observationsResource.status === 'loading' ? (
                <LoadingPanel
                  label="جارٍ تحميل سجل المشاهد الفضائية..."
                  isSlowWake={observationsResource.isSlowWake}
                  onRetry={observationsResource.retry}
                />
              ) : observationsResource.status === 'error' && observationsResource.error ? (
                <ErrorPanel
                  title="تعذّر تحميل سجل المشاهد"
                  error={observationsResource.error}
                  onRetry={observationsResource.retry}
                />
              ) : observationsList.length === 0 ? (
                <div className="home-notice home-notice--stale" role="status">
                  <div className="home-notice__header">
                    <Icon name="info" size={18} />
                    <span>لا توجد مشاهد مطابقة لهذا النطاق</span>
                  </div>
                  <p className="home-notice__body">
                    جرّب توسيع نطاق التواريخ أو إعادة تعيين التصفية لعرض أحدث المشاهد المسجّلة.
                  </p>
                  {hasActiveFilter ? (
                    <button type="button" className="btn-action" onClick={handleResetFilters}>
                      مسح التصفية
                    </button>
                  ) : null}
                </div>
              ) : (
                <>
                  <ul className="scene-list" aria-label="قائمة المشاهد الفضائية">
                    {observationsList.map((item) => {
                      const isSelected = item.scene_id === selectedSceneId;
                      return (
                        <li
                          key={item.scene_id}
                          className={
                            isSelected ? 'scene-list__item scene-list__item--active' : 'scene-list__item'
                          }
                        >
                          <button
                            type="button"
                            className="scene-list__button"
                            aria-current={isSelected ? 'true' : undefined}
                            onClick={() => handleSelectScene(item.scene_id)}
                          >
                            <div className="scene-list__primary">
                              <span className="scene-list__date tabular-nums">
                                <bdi className="ltr-inline" dir="ltr">
                                  {formatIsoDate(item.acquired_date) ?? item.acquired_date}
                                </bdi>
                              </span>
                              <span className="scene-list__platform">
                                <bdi className="ltr-inline" dir="ltr">
                                  {formatPlatformLabel(item.platform)}
                                </bdi>
                              </span>
                            </div>

                            <div className="scene-list__secondary">
                              {item.valid ? (
                                <span className="scene-list__status scene-list__status--valid">
                                  <Icon name="check_circle" size={15} />
                                  <span>
                                    صالح · عرض البقعة:{' '}
                                    <bdi className="ltr-inline" dir="ltr">
                                      {formatPercent(item.plume_width_fraction)}
                                    </bdi>
                                  </span>
                                </span>
                              ) : (
                                <span className="scene-list__status scene-list__status--rejected">
                                  <Icon name="image_off" size={15} />
                                  <span>
                                    مرفوض · {item.reject_reason_ar ?? 'فشل فحص الجودة'}
                                  </span>
                                </span>
                              )}
                              <span className="scene-list__action-label">
                                {isSelected ? 'المعروض حالياً' : 'معاينة'}
                              </span>
                            </div>
                          </button>
                        </li>
                      );
                    })}
                  </ul>

                  {loadMoreError ? (
                    <p className="field-error" role="alert">
                      {loadMoreError}
                    </p>
                  ) : null}

                  {canLoadOlder ? (
                    <div className="evidence-actions-row">
                      <button
                        type="button"
                        className="btn-action"
                        disabled={loadingMore}
                        onClick={handleLoadOlder}
                      >
                        <Icon name="history" size={18} />
                        <span>{loadingMore ? 'جارٍ تحميل مشاهد أقدم...' : 'تحميل مشاهد أقدم'}</span>
                      </button>
                    </div>
                  ) : null}
                </>
              )}
            </section>

            <hr className="divider" />

            {/* Rejected Images Section (matching design/screens/evidence/Evidence.png) */}
            <section className="evidence-section" aria-labelledby="evidence-rejected-heading">
              <div className="evidence-section__header">
                <div>
                  <h2 id="evidence-rejected-heading" className="section-heading">
                    الصور المرفوضة
                  </h2>
                  <p className="muted-text">
                    أحدث المشاهد المستبعدة آلياً بسبب الغيوم أو انعكاس الشمس أو نقص التغطية المائية.
                  </p>
                </div>

                {rejectedResource.status === 'success' && rejectedResource.data ? (
                  <span className="evidence-count tabular-nums">
                    إجمالي المرفوضة:{' '}
                    <bdi className="ltr-inline" dir="ltr">
                      {rejectedResource.data.total}
                    </bdi>
                  </span>
                ) : null}
              </div>

              {rejectedResource.status === 'loading' ? (
                <LoadingPanel
                  label="جارٍ تحميل سجل الصور المرفوضة..."
                  isSlowWake={rejectedResource.isSlowWake}
                  onRetry={rejectedResource.retry}
                />
              ) : rejectedResource.status === 'error' && rejectedResource.error ? (
                <ErrorPanel
                  title="تعذّر تحميل سجل الصور المرفوضة"
                  error={rejectedResource.error}
                  onRetry={rejectedResource.retry}
                />
              ) : rejectedResource.data && rejectedResource.data.items.length === 0 ? (
                <p className="muted-text">لا توجد صور مرفوضة مسجّلة حالياً.</p>
              ) : rejectedResource.data ? (
                <ul className="rejected-list" aria-label="أحدث الصور المرفوضة">
                  {rejectedResource.data.items.map((item) => (
                    <li key={item.scene_id} className="rejected-list__item">
                      <button
                        type="button"
                        className="rejected-list__button"
                        onClick={() => handleSelectScene(item.scene_id)}
                      >
                        <span className="rejected-list__date tabular-nums">
                          <bdi className="ltr-inline" dir="ltr">
                            {formatIsoDate(item.acquired_date) ?? item.acquired_date}
                          </bdi>
                        </span>
                        <span className="rejected-list__reason">
                          <Icon name="image_off" size={16} />
                          <span>{item.reject_reason_ar ?? 'فشل فحص الجودة'}</span>
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              ) : null}
            </section>
          </>
        )}
      </div>
    </div>
  );
}
