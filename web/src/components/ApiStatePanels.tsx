import type { ApiClientError } from '../api/client';
import { Icon } from './Icon';

interface LoadingPanelProps {
  label?: string;
  isSlowWake?: boolean;
  onRetry?: () => void;
}

export function LoadingPanel({
  label = 'جارٍ تحميل البيانات من المرصد...',
  isSlowWake = false,
  onRetry,
}: LoadingPanelProps) {
  return (
    <section
      className="loading-panel"
      role="status"
      aria-live="polite"
      aria-busy="true"
      aria-label={label}
    >
      <div className="loading-panel__header">
        <Icon name="hourglass" size={20} />
        <span>{label}</span>
      </div>

      {isSlowWake ? (
        <div className="loading-panel__slow">
          <p className="prose-text">
            يبدو أن الخادم يستغرق وقتاً أطول للاستيقاظ (الاستضافة المجانية تدخل وضع السكون بعد فترة
            عدم نشاط، وقد يستغرق التشغيل الأول نحو <bdi className="ltr-inline">30–60</bdi> ثانية).
            لا يعني تأخر التحميل أن وضع النهر اعتيادي.
          </p>
          {onRetry ? (
            <button type="button" className="btn-action" onClick={onRetry}>
              <Icon name="refresh" size={18} />
              <span>إعادة المحاولة الآن</span>
            </button>
          ) : null}
        </div>
      ) : null}

      <div className="skeleton-group" aria-hidden="true">
        <div className="skeleton-bar skeleton-bar--wide" />
        <div className="skeleton-bar skeleton-bar--medium" />
        <div className="skeleton-bar skeleton-bar--short" />
      </div>
    </section>
  );
}

interface ErrorPanelProps {
  title?: string;
  error: ApiClientError;
  onRetry: () => void;
}

export function ErrorPanel({
  title = 'تعذّر تحميل البيانات',
  error,
  onRetry,
}: ErrorPanelProps) {
  return (
    <section className="error-panel" role="alert" aria-live="assertive">
      <div className="error-panel__header">
        <Icon name="error" size={22} className="error-panel__icon" />
        <h2 className="error-panel__title">{title}</h2>
      </div>

      <p className="error-panel__message">{error.messageAr}</p>
      <p className="error-panel__message">
        لا تعتمد على غياب التحديث كدليل أمان للمياه؛ افحص المياه ميدانياً بنفسك عند الحاجة.
      </p>

      <button type="button" className="btn-action" onClick={onRetry}>
        <Icon name="refresh" size={18} />
        <span>إعادة المحاولة</span>
      </button>
    </section>
  );
}

interface OfflineBannerProps {
  isOnline: boolean;
  lastFetchedBaghdad?: string | null;
}

export function OfflineBanner({ isOnline, lastFetchedBaghdad }: OfflineBannerProps) {
  if (isOnline) {
    return null;
  }

  return (
    <div className="offline-banner" role="status" aria-live="polite">
      <Icon name="wifi_off" size={20} className="offline-banner__icon" />
      <p className="offline-banner__body">
        أنت غير متصل بالإنترنت حالياً؛ قد لا تكون البيانات المعروضة محدّثة ولا تعكس الحالة الحية
        للنهر.
        {lastFetchedBaghdad ? (
          <>
            {' '}
            آخر جلب محلي في هذه الجلسة:{' '}
            <bdi className="ltr-inline">{lastFetchedBaghdad}</bdi> بتوقيت بغداد.
          </>
        ) : null}
      </p>
    </div>
  );
}
