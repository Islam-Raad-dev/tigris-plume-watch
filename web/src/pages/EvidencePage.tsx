import { useParams } from 'react-router-dom';

export function EvidencePage() {
  const { sceneId } = useParams<{ sceneId?: string }>();

  return (
    <div className="reading-page">
      <div className="reading-container">
        <header className="page-header">
          <h1 className="page-title">الأدلة</h1>
          <p className="page-subtitle">
            الأدلة المرصودة لالتقاء نهر ديالى بنهر دجلة: أحدث مشهد فضائي، قائمة التواريخ السابقة،
            وأمطار حوض حمرين.
          </p>
        </header>

        <section className="not-found-section">
          <h2 className="section-heading">نطاق المرحلة القادمة</h2>
          <p className="prose-text">
            تُستكمل شاشة الأدلة الكاملة وسجل المشاهد المرفوضة ومخطط أمطار حمرين في المرحلة{' '}
            <bdi className="ltr-inline">F3</bdi>.
          </p>
          {sceneId ? (
            <p className="muted-text">
              معرّف المشهد المحدد في الرابط: <bdi className="ltr-inline">{sceneId}</bdi>
            </p>
          ) : null}
        </section>
      </div>
    </div>
  );
}
