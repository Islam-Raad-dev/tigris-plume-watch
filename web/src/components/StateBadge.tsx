import type { RiskState } from '../api/types';
import { getStatePresentation } from '../utils/statePresentation';
import { Icon } from './Icon';

interface StateBadgeProps {
  state: RiskState;
  variant?: 'inline' | 'prominent';
  headingLevel?: 'h1' | 'h2' | 'h3' | 'span';
}

/**
 * Operational state indicator pairing functional color with an icon and Arabic label
 * (`FRONTEND_PRD.md` §5–§6, `design/DESIGN.md`). Never conveys state by color alone.
 */
export function StateBadge({
  state,
  variant = 'inline',
  headingLevel = 'span',
}: StateBadgeProps) {
  const presentation = getStatePresentation(state);
  const isProminent = variant === 'prominent';
  const classes = [
    'state-badge',
    presentation.className,
    isProminent ? 'state-badge--prominent' : '',
  ]
    .filter(Boolean)
    .join(' ');

  const iconSize = isProminent ? 28 : 18;

  return (
    <div
      className={classes}
      data-risk-state={state}
      role={isProminent ? 'status' : undefined}
    >
      <span className="state-badge__icon" aria-hidden="true">
        <Icon name={presentation.icon} size={iconSize} />
      </span>
      {headingLevel === 'h1' ? (
        <h1 className="state-badge__title">{presentation.labelAr}</h1>
      ) : headingLevel === 'h2' ? (
        <h2 className="state-badge__title">{presentation.labelAr}</h2>
      ) : headingLevel === 'h3' ? (
        <h3 className="state-badge__title">{presentation.labelAr}</h3>
      ) : (
        <span className="state-badge__title">{presentation.labelAr}</span>
      )}
    </div>
  );
}
