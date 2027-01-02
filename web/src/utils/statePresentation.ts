import type { RiskState } from '../api/types';
import type { IconName } from '../components/Icon';

export interface StatePresentation {
  readonly labelAr: string;
  readonly icon: IconName;
  readonly className: string;
}

const STATE_PRESENTATION: Record<RiskState, StatePresentation> = {
  CHECK_NOW: {
    labelAr: 'فحص ميداني فوري',
    icon: 'warning',
    className: 'state-badge--check-now',
  },
  WATCH: {
    labelAr: 'حالة ترقّب',
    icon: 'visibility',
    className: 'state-badge--watch',
  },
  NORMAL: {
    labelAr: 'وضع اعتيادي',
    icon: 'check_circle',
    className: 'state-badge--normal',
  },
  STALE: {
    labelAr: 'لا توجد صورة حديثة',
    icon: 'cloud_off',
    className: 'state-badge--stale',
  },
};

export function getStatePresentation(state: RiskState): StatePresentation {
  return STATE_PRESENTATION[state];
}
