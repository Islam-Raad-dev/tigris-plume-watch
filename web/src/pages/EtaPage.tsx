export function EtaPage() {
  return (
    <div className="reading-page">
      <div className="reading-container">
        <header className="page-header">
          <h1 className="page-title">زمن الوصول</h1>
          <p className="page-subtitle">
            نطاق الساعات التقديري غير المعاير ميدانياً من نقطة التقاء ديالى بدجلة بين الصويرة والكوت.
          </p>
        </header>

        <section className="not-found-section">
          <h2 className="section-heading">نطاق المرحلة القادمة</h2>
          <p className="prose-text">
            يُعرض جدول الساعات التقديرية (بالساعات فقط) من واجهة البرمجة في المرحلة{' '}
            <bdi className="ltr-inline">F3</bdi>.
          </p>
        </section>
      </div>
    </div>
  );
}
