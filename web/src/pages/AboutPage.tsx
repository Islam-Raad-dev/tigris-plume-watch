export function AboutPage() {
  return (
    <div className="reading-page">
      <div className="reading-container">
        <header className="page-header">
          <h1 className="page-title">عن المشروع</h1>
          <p className="page-subtitle">
            آلية عمل مرصد بقعة دجلة ومصادر بياناته وحدوده التشغيلية.
          </p>
        </header>

        <section className="not-found-section">
          <h2 className="section-heading">نطاق المرحلة القادمة</h2>
          <p className="prose-text">
            تُستكمل صفحة المنهجية والمصادر والقيود والأرقام الموثقة من تقارير المشروع في المرحلة{' '}
            <bdi className="ltr-inline">F3</bdi>.
          </p>
        </section>
      </div>
    </div>
  );
}
