import { Icon } from '../components/Icon';

export function HomePage() {
  return (
    <div className="home-layout">
      <section aria-label="حالة النهر والقياسات" className="home-status-col">
        <div className="home-status-stack">
          <header className="page-header">
            <h1 className="page-title">الحالة الحالية للنهر</h1>
            <p className="page-subtitle">
              التقاء نهر ديالى بنهر دجلة — جارٍ استكمال ربط القراءات الحية في المرحلة التأسيسية.
            </p>
          </header>
        </div>
      </section>

      <section aria-label="الخريطة الفضائية" className="home-map-col">
        <div className="map-placeholder-box">
          <span className="map-placeholder-icon" aria-hidden="true">
            <Icon name="satellite" size={24} />
          </span>
          <h2 className="section-heading">منطقة الخريطة الفضائية</h2>
          <p className="muted-text">
            التقاء نهر ديالى بنهر دجلة — تُضاف الخريطة التفاعلية لصور Sentinel-2 بدقة{' '}
            <bdi className="ltr-inline">10 m</bdi> في المرحلة <bdi className="ltr-inline">F2</bdi>.
          </p>
        </div>
      </section>
    </div>
  );
}
