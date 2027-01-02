import { apiClient } from '../api/client';
import { Icon } from '../components/Icon';
import { useApiResource } from '../hooks/useApiResource';
import { formatBaghdadDateTime, formatIsoDate } from '../utils/format';

/**
 * About screen (`F3.4`, `C-11`, `FRONTEND_PRD.md` §4 & §6, `ADR-015`/`ADR-016`):
 * - Every metric and claim is traced verbatim to `reports/final_evaluation_ar.md`,
 *   `reports/labels_summary.md`, `docs/decisions.md`, or optional non-blocking `/api/v1/health`.
 * - Explicitly discloses: AI consensus labels (not ground truth), single documented event
 *   (April 2026), April 2026 view is a historical replay, v1 website ships without alerts,
 *   and clear scientific boundaries (no fish-death prediction, no toxicity/oxygen measurement,
 *   no replacement for lab testing).
 */
export function AboutPage() {
  const healthResource = useApiResource((signal) => apiClient.getHealth(signal), []);
  const liveHealth = healthResource.status === 'success' ? healthResource.data : null;

  return (
    <div className="reading-page">
      <div className="reading-container">
        <header className="page-header">
          <h1 className="page-title">عن المشروع</h1>
          <p className="page-subtitle">
            آلية عمل مرصد بقعة دجلة، ومصادر بياناته، والأرقام الموثّقة من تقارير التقييم، وحدوده
            التشغيلية والعلمية.
          </p>
        </header>

        <section className="evidence-section" aria-labelledby="about-method-heading">
          <h2 id="about-method-heading" className="section-heading">
            كيف يعمل المرصد
          </h2>
          <p className="prose-text">
            يرصد هذا الموقع البقع الداكنة وموجات العكارة الظاهرة أسفل التقاء نهر ديالى بنهر دجلة
            اعتماداً على صور الأقمار الصناعية المجانية وبيانات الأمطار في حوض حمرين، لمساعدة مختصي
            المياه والبيئة على توقيت الفحص الميداني.
          </p>
          <p className="prose-text">
            يجمع النظام بين فحص جودة الصور الفضائية (استبعاد الغيوم بقناع{' '}
            <bdi className="ltr-inline" dir="ltr">
              SCL
            </bdi>{' '}
            وانعكاس الشمس غير المتماثل عبر{' '}
            <bdi className="ltr-inline" dir="ltr">
              Hedley SWIR16
            </bdi>
            ) ونموذج كشف الشذوذ غير الخاضع للإشراف{' '}
            <bdi className="ltr-inline" dir="ltr">
              M1 (IsolationForest)
            </bdi>{' '}
            مع شرط عرض البقعة الداكنة (
            <bdi className="ltr-inline" dir="ltr">
              ≥ 50%
            </bdi>{' '}
            من عرض النهر) وصورة أحدث من{' '}
            <bdi className="ltr-inline" dir="ltr">
              7
            </bdi>{' '}
            أيام لحالة «فحص ميداني فوري»، ومؤشر أمطار حوض حمرين المستقل (
            <bdi className="ltr-inline" dir="ltr">
              ≥ 100
            </bdi>{' '}
            ملم خلال{' '}
            <bdi className="ltr-inline" dir="ltr">
              17
            </bdi>{' '}
            يوماً في آخر{' '}
            <bdi className="ltr-inline" dir="ltr">
              14
            </bdi>{' '}
            يوماً) لحالة «ترقّب».
          </p>
          <p className="muted-text">
            يعمل هذا الموقع حالياً كموقع رصد للمختصين دون إرسال تنبيهات أو إشعارات، مع عرض نص
            الإرشاد الموجه للمربي كما هو دون تعديل تحت عنوان «الإرشاد الموجه للمربي»؛ بينما يُخطَّط
            لتطبيق مخصص للمربين في مرحلة لاحقة بعد اعتماد بشري مسؤول.
          </p>
        </section>

        <hr className="divider" />

        <section className="evidence-section" aria-labelledby="about-sources-heading">
          <h2 id="about-sources-heading" className="section-heading">
            المصادر
          </h2>

          <ul className="meta-list" aria-label="مصادر البيانات">
            <li className="meta-list__item meta-list__item--stack">
              <span className="meta-list__label">صور الأقمار الصناعية</span>
              <span className="meta-list__value">
                <bdi className="ltr-inline" dir="ltr">
                  Copernicus Sentinel-2 L2A (10 m)
                </bdi>
              </span>
            </li>
            <li className="meta-list__item meta-list__item--stack">
              <span className="meta-list__label">بيانات الأمطار (نقطة واحدة في حوض حمرين)</span>
              <span className="meta-list__value">
                <bdi className="ltr-inline" dir="ltr">
                  Open-Meteo (CC BY 4.0) · 34.12°N, 44.97°E
                </bdi>
              </span>
            </li>
            <li className="meta-list__item meta-list__item--stack">
              <span className="meta-list__label">معاينة الخريطة الفضائية</span>
              <span className="meta-list__value">
                صور حقيقية بالألوان الطبيعية عند الطلب فقط دون خرائط خارجية
              </span>
            </li>
          </ul>

          {liveHealth ? (
            <div className="about-live-strip" aria-label="ملخص الأرشيف الحالي من الخادم">
              <span className="about-live-strip__label">ملخص قاعدة البيانات المتصلة حالياً:</span>
              <span className="tabular-nums">
                <bdi className="ltr-inline" dir="ltr">
                  {liveHealth.scene_count}
                </bdi>{' '}
                مشهد (
                <bdi className="ltr-inline" dir="ltr">
                  {liveHealth.valid_scene_count}
                </bdi>{' '}
                صالحاً)
              </span>
              <span className="tabular-nums">
                <bdi className="ltr-inline" dir="ltr">
                  {liveHealth.rain_day_count}
                </bdi>{' '}
                يوماً من قراءات الأمطار
              </span>
              {liveHealth.latest_valid_scene_acquired_at ? (
                <span className="tabular-nums">
                  أحدث صورة صالحة:{' '}
                  <bdi className="ltr-inline" dir="ltr">
                    {formatBaghdadDateTime(liveHealth.latest_valid_scene_acquired_at)}
                  </bdi>{' '}
                  بتوقيت بغداد
                </span>
              ) : null}
              {liveHealth.latest_rain_date ? (
                <span className="tabular-nums">
                  أحدث يوم مطر:{' '}
                  <bdi className="ltr-inline" dir="ltr">
                    {formatIsoDate(liveHealth.latest_rain_date)}
                  </bdi>
                </span>
              ) : null}
            </div>
          ) : null}
        </section>

        <hr className="divider" />

        <section className="evidence-section" aria-labelledby="about-scope-heading">
          <h2 id="about-scope-heading" className="section-heading">
            نطاق البيانات والتقييم
          </h2>

          <ul className="disclosure-list" aria-label="إفصاحات الشفافية الأساسية">
            <li className="disclosure-list__item">
              <Icon name="history" size={20} className="disclosure-list__icon" />
              <span>
                يغطي السجل حدثاً موثقاً واحداً فقط (نيسان{' '}
                <bdi className="ltr-inline" dir="ltr">
                  2026
                </bdi>
                )، وحدث واحد لا يمكنه إثبات القدرة التنبؤية العامة لأي نظام عبر السنوات القادمة.
              </span>
            </li>
            <li className="disclosure-list__item">
              <Icon name="fact_check" size={20} className="disclosure-list__icon" />
              <span>
                أُنتجت تصنيفات التقييم البصري بواسطة الذكاء الاصطناعي (إجماع{' '}
                <bdi className="ltr-inline" dir="ltr">
                  5
                </bdi>{' '}
                جولات:{' '}
                <bdi className="ltr-inline" dir="ltr">
                  ai_consensus_5round
                </bdi>
                ) وليست حقيقة ميدانية أو مختبرية أو تسميات بشرية نهائية؛ بقيت{' '}
                <bdi className="ltr-inline" dir="ltr">
                  57 / 220
                </bdi>{' '}
                بطاقة (<bdi className="ltr-inline" dir="ltr">25.9%</bdi>) مختلفاً عليها (
                <bdi className="ltr-inline" dir="ltr">
                  uncertain
                </bdi>
                )، وبلغ تطابق النسخ المكررة العابرة للجولات دون ذاكرة{' '}
                <bdi className="ltr-inline" dir="ltr">
                  278 / 400 (69.5%)
                </bdi>
                .
              </span>
            </li>
            <li className="disclosure-list__item">
              <Icon name="satellite" size={20} className="disclosure-list__icon" />
              <span>
                صفحة «إعادة نيسان <bdi className="ltr-inline" dir="ltr">2026</bdi>» هي إعادة تشغيل
                تاريخية سببية لبيانات ماضية وليست حالة النهر الحالية.
              </span>
            </li>
          </ul>

          <h3 className="subsection-heading">
            ملخص الأرقام الموثّقة (التقرير النهائي{' '}
            <bdi className="ltr-inline" dir="ltr">
              T5.3
            </bdi>{' '}
            على أرشيف <bdi className="ltr-inline" dir="ltr">2018–2026</bdi>)
          </h3>

          <div className="table-scroll table-scroll--bordered">
            <table className="data-table about-metrics-table">
              <thead>
                <tr>
                  <th scope="col">المؤشر / المقياس</th>
                  <th scope="col">القيمة الموثّقة</th>
                  <th scope="col">مجموعة البيانات والفترة</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td data-label="المؤشر / المقياس">أرشيف مشاهد الأقمار الصناعية</td>
                  <td data-label="القيمة الموثّقة" className="tabular-nums">
                    <bdi className="ltr-inline" dir="ltr">
                      1,001
                    </bdi>{' '}
                    مشهد (<bdi className="ltr-inline" dir="ltr">861</bdi> صالحاً)
                  </td>
                  <td data-label="مجموعة البيانات والفترة">
                    <bdi className="ltr-inline" dir="ltr">
                      Sentinel-2 L2A
                    </bdi>{' '}
                    (<bdi className="ltr-inline" dir="ltr">2018-01-02</bdi> إلى{' '}
                    <bdi className="ltr-inline" dir="ltr">2026-12-23</bdi>)
                  </td>
                </tr>
                <tr>
                  <td data-label="المؤشر / المقياس">أرشيف أمطار حوض حمرين</td>
                  <td data-label="القيمة الموثّقة" className="tabular-nums">
                    <bdi className="ltr-inline" dir="ltr">
                      3,282
                    </bdi>{' '}
                    يوماً (<bdi className="ltr-inline" dir="ltr">0</bdi> فجوات في الأرشيف المرجعي)
                  </td>
                  <td data-label="مجموعة البيانات والفترة">
                    <bdi className="ltr-inline" dir="ltr">
                      Open-Meteo
                    </bdi>{' '}
                    (<bdi className="ltr-inline" dir="ltr">2018-01-01</bdi> إلى{' '}
                    <bdi className="ltr-inline" dir="ltr">2026-12-26</bdi>)
                  </td>
                </tr>
                <tr>
                  <td data-label="المؤشر / المقياس">عينة التسميات البصرية بالذكاء الاصطناعي</td>
                  <td data-label="القيمة الموثّقة" className="tabular-nums">
                    <bdi className="ltr-inline" dir="ltr">
                      200
                    </bdi>{' '}
                    مشهد فريد (<bdi className="ltr-inline" dir="ltr">19 wide</bdi>،{' '}
                    <bdi className="ltr-inline" dir="ltr">21 invalid</bdi>)
                  </td>
                  <td data-label="مجموعة البيانات والفترة">
                    تسميات ذكاء اصطناعي غير محققة بشرياً (
                    <bdi className="ltr-inline" dir="ltr">
                      2018–2026
                    </bdi>
                    ، <bdi className="ltr-inline" dir="ltr">220</bdi> بطاقة)
                  </td>
                </tr>
                <tr>
                  <td data-label="المؤشر / المقياس">
                    النظام المعتمد (الخيار أ:{' '}
                    <bdi className="ltr-inline" dir="ltr">
                      M1 + pw ≥ 0.50
                    </bdi>
                    )
                  </td>
                  <td data-label="القيمة الموثّقة" className="tabular-nums">
                    <bdi className="ltr-inline" dir="ltr">
                      23
                    </bdi>{' '}
                    إنذاراً · <bdi className="ltr-inline" dir="ltr">5</bdi> مشاهد صالحة في نيسان{' '}
                    <bdi className="ltr-inline" dir="ltr">
                      2026
                    </bdi>{' '}
                    · <bdi className="ltr-inline" dir="ltr">7</bdi> فترات خارج نيسان (
                    <bdi className="ltr-inline" dir="ltr">
                      0.78
                    </bdi>{' '}
                    فترة/سنة)
                  </td>
                  <td data-label="مجموعة البيانات والفترة">
                    الأرشيف الكامل <bdi className="ltr-inline" dir="ltr">2018–2026</bdi> (بعض
                    الفترات السبع تُظهر بقعاً داكنة دون توثيق مختبري)
                  </td>
                </tr>
                <tr>
                  <td data-label="المؤشر / المقياس">كشف مشاهد البقع الواسعة وغير الصالحة (الخيار أ)</td>
                  <td data-label="القيمة الموثّقة" className="tabular-nums">
                    <bdi className="ltr-inline" dir="ltr">
                      15 / 19 wide
                    </bdi>{' '}
                    · <bdi className="ltr-inline" dir="ltr">0 / 21 invalid</bdi>
                  </td>
                  <td data-label="مجموعة البيانات والفترة">
                    التقييم على <bdi className="ltr-inline" dir="ltr">200</bdi> مشهد موسوم بالذكاء
                    الاصطناعي (<bdi className="ltr-inline" dir="ltr">2018–2026</bdi>)
                  </td>
                </tr>
                <tr>
                  <td data-label="المؤشر / المقياس">الدقة والاستدعاء (الخيار أ)</td>
                  <td data-label="القيمة الموثّقة" className="tabular-nums">
                    الوضع أ: <bdi className="ltr-inline" dir="ltr">0.682 / 0.789</bdi> · الوضع ب:{' '}
                    <bdi className="ltr-inline" dir="ltr">0.652 / 0.789</bdi>
                  </td>
                  <td data-label="مجموعة البيانات والفترة">
                    تسميات ذكاء اصطناعي (<bdi className="ltr-inline" dir="ltr">2018–2026</bdi>؛
                    الوضع أ <bdi className="ltr-inline" dir="ltr">N=150</bdi>، الوضع ب{' '}
                    <bdi className="ltr-inline" dir="ltr">N=200</bdi>)
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <hr className="divider" />

        <section className="evidence-section" aria-labelledby="about-limits-heading">
          <h2 id="about-limits-heading" className="section-heading">
            حدود المؤشر
          </h2>

          <div className="callout-box" role="note" aria-label="ما لا يفعله هذا المؤشر">
            <div className="callout-box__header">
              <Icon name="info" size={20} />
              <h3 className="callout-box__title">ما لا يفعله هذا المؤشر</h3>
            </div>
            <ul className="callout-list">
              <li>لا يتنبأ بنفوق الأسماك.</li>
              <li>لا يقيس السُمّية أو مستوى الأكسجين المذاب في المياه.</li>
              <li>لا يغني عن الفحص المختبري أو الميداني للمياه.</li>
              <li>لا يعني ظهور حالة «وضع اعتيادي» أو غياب البيانات أن الماء آمن.</li>
              <li>لا يرسل هذا الموقع تنبيهات أو إشعارات آلية في النسخة الحالية المخصصة للمختصين.</li>
            </ul>
          </div>

          <ul className="limits-list" aria-label="القيود التشغيلية الإضافية">
            <li>
              <strong>حدود الرصد الفضائي:</strong> يمر قمر{' '}
              <bdi className="ltr-inline" dir="ltr">
                Sentinel-2
              </bdi>{' '}
              كل <bdi className="ltr-inline" dir="ltr">2–5</bdi> أيام تقريباً، وقد تحجب الغيوم أو
              انعكاس الشمس الرصد لعدة أيام متتالية (فتتحول الحالة إلى «لا توجد صورة حديثة» بعد{' '}
              <bdi className="ltr-inline" dir="ltr">
                7
              </bdi>{' '}
              أيام).
            </li>
            <li>
              <strong>حدود مؤشر الأمطار:</strong> عتبة{' '}
              <bdi className="ltr-inline" dir="ltr">
                100
              </bdi>{' '}
              ملم خلال{' '}
              <bdi className="ltr-inline" dir="ltr">
                17
              </bdi>{' '}
              يوماً محسوبة لنقطة واحدة في حوض حمرين وغير معايرة بتصريف سد حمرين الفعلي.
            </li>
            <li>
              <strong>حدود زمن الوصول:</strong> نطاقات الصويرة (
              <bdi className="ltr-inline" dir="ltr">
                17.5–29.2
              </bdi>{' '}
              ساعة) إلى الكوت (
              <bdi className="ltr-inline" dir="ltr">
                60.7–101.1
              </bdi>{' '}
              ساعة) تقريبية وغير معايرة ميدانياً، وتتغير فعلياً حسب تصريف دجلة ومنسوب المياه.
            </li>
          </ul>
        </section>
      </div>
    </div>
  );
}
