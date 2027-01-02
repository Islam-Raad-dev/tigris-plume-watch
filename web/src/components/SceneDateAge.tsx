import { formatAgeDaysAr, formatBaghdadDateTime } from '../utils/format';

interface SceneDateAgeProps {
  label?: string;
  acquiredAt: string | null | undefined;
  ageDays: number | null | undefined;
  isStale?: boolean;
}

/**
 * Displays the latest usable satellite scene acquisition timestamp in Asia/Baghdad
 * (`<bdi dir="ltr">` with Western digits) alongside its Arabic age label, handling
 * missing scenes (`NO_VALID_IMAGE_EVER`) explicitly.
 */
export function SceneDateAge({
  label = 'آخر صورة فضائية صالحة',
  acquiredAt,
  ageDays,
  isStale = false,
}: SceneDateAgeProps) {
  const formattedTimestamp = formatBaghdadDateTime(acquiredAt);
  const formattedAge = formatAgeDaysAr(ageDays);

  if (!formattedTimestamp) {
    return (
      <div className="scene-date-age">
        {label ? <span className="muted-text">{label}</span> : null}
        <span className="scene-date-age__row">لا توجد صورة فضائية صالحة مسجّلة حتى الآن.</span>
      </div>
    );
  }

  return (
    <div className="scene-date-age">
      {label ? <span className="muted-text">{label}</span> : null}
      <div className="scene-date-age__row">
        <span>
          <bdi className="ltr-inline" dir="ltr">
            {formattedTimestamp}
          </bdi>{' '}
          بتوقيت بغداد
        </span>
        {formattedAge ? (
          <span
            className={
              isStale
                ? 'scene-date-age__age scene-date-age__age--stale'
                : 'scene-date-age__age'
            }
          >
            {formattedAge}
          </span>
        ) : null}
      </div>
    </div>
  );
}
