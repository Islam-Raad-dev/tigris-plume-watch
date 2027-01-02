import { Link } from 'react-router-dom';
import { Icon } from '../components/Icon';

export function NotFoundPage() {
  return (
    <div className="reading-page">
      <div className="reading-container">
        <header className="page-header">
          <span className="not-found-code">
            <Icon name="info" size={16} />
            <span>
              خطأ <bdi className="ltr-inline">404</bdi>
            </span>
          </span>
          <h1 className="page-title">الصفحة غير موجودة</h1>
          <p className="page-subtitle">
            تعذّر العثور على الرابط المطلوب في مرصد بقعة دجلة.
          </p>
        </header>

        <section aria-labelledby="not-found-help" className="not-found-section">
          <h2 id="not-found-help" className="section-heading">
            ماذا يمكنك فعله؟
          </h2>
          <p className="prose-text">
            قد يكون عنوان الصفحة مكتوباً بشكل غير صحيح أو غير متاح. يمكنك العودة إلى الصفحة الرئيسية
            لمراجعة الحالة الحالية للنهر أو استخدام قائمة التنقل للانتقال إلى الأدلة وإعادة نيسان{' '}
            <bdi className="ltr-inline">2026</bdi>.
          </p>
          <Link to="/" className="btn-action btn-action--tinted">
            <Icon name="arrow_home" size={18} />
            <span>العودة إلى الرئيسية</span>
          </Link>
        </section>
      </div>
    </div>
  );
}
