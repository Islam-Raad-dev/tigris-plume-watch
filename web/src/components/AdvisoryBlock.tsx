import { Fragment, type ReactNode } from 'react';
import type { ArabicAdvisoryResponse } from '../api/types';
import { Icon } from './Icon';

const DEFAULT_ADVISORY_HEADING_AR = 'الإرشاد الموجه للمربي';
const DEFAULT_NORMAL_NON_SAFETY_AR = 'هذا لا يعني أن الماء آمن.';
const ISO_DATE_TIME_RE = /(\d{4}-\d{2}-\d{2}(?:\s+\d{2}:\d{2})?)/g;

/**
 * Preserves every character of backend Arabic prose verbatim while isolating embedded
 * ISO dates/timestamps (`YYYY-MM-DD` or `YYYY-MM-DD HH:MM`) inside `<bdi dir="ltr">`
 * so RTL BiDi reordering never flips `2026-12-23` into `23-12-2026` (`FRONTEND_PRD.md` §6).
 */
function isolateIsoDates(text: string): ReactNode {
  const parts = text.split(ISO_DATE_TIME_RE);
  if (parts.length === 1) {
    return text;
  }
  return parts.map((part, index) =>
    index % 2 === 1 ? (
      <bdi key={index} className="ltr-inline" dir="ltr">
        {part}
      </bdi>
    ) : (
      <Fragment key={index}>{part}</Fragment>
    ),
  );
}

interface AdvisoryBlockProps {
  headingAr?: string;
  advisory: ArabicAdvisoryResponse;
  nonSafetyNoteAr?: string | null;
}

/**
 * Renders the approved backend farmer advisory UNCHANGED under `advisory_heading_ar`
 * ("الإرشاد الموجه للمربي", `ADR-015 #2`, `FRONTEND_PRD.md` §6), always displaying the
 * mandatory non-safety note on `NORMAL` and the full backend disclaimer.
 */
export function AdvisoryBlock({
  headingAr = DEFAULT_ADVISORY_HEADING_AR,
  advisory,
  nonSafetyNoteAr,
}: AdvisoryBlockProps) {
  const showNonSafetyNote = advisory.state === 'NORMAL' || Boolean(nonSafetyNoteAr);
  const resolvedNonSafetyNote =
    nonSafetyNoteAr ?? (advisory.state === 'NORMAL' ? DEFAULT_NORMAL_NON_SAFETY_AR : null);

  return (
    <section className="advisory-block" aria-label={headingAr}>
      <h2 className="advisory-block__heading">{headingAr}</h2>
      <p className="advisory-block__title">{isolateIsoDates(advisory.title_ar)}</p>
      <p className="advisory-block__text">{isolateIsoDates(advisory.reason_ar)}</p>
      <p className="advisory-block__field-check">{isolateIsoDates(advisory.field_check_ar)}</p>

      {showNonSafetyNote && resolvedNonSafetyNote ? (
        <p className="advisory-block__non-safety">{resolvedNonSafetyNote}</p>
      ) : null}

      <p className="advisory-block__meta">{isolateIsoDates(advisory.last_valid_image_ar)}</p>

      <footer className="advisory-block__disclaimer">
        <span className="advisory-block__disclaimer-icon" aria-hidden="true">
          <Icon name="info" size={16} />
        </span>
        <span>{advisory.disclaimer_ar}</span>
      </footer>
    </section>
  );
}
