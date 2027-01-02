export type IconName =
  | 'water_drop'
  | 'map'
  | 'fact_check'
  | 'history'
  | 'schedule'
  | 'info'
  | 'menu'
  | 'close'
  | 'warning'
  | 'visibility'
  | 'check_circle'
  | 'cloud_off'
  | 'error'
  | 'refresh'
  | 'hourglass'
  | 'wifi_off'
  | 'satellite'
  | 'arrow_home'
  | 'rain'
  | 'plus'
  | 'minus'
  | 'reset'
  | 'layers'
  | 'chevron_right'
  | 'chevron_left'
  | 'image_off'
  | 'help_circle';

interface IconProps {
  name: IconName;
  size?: number;
  className?: string;
}

export function Icon({ name, size = 20, className }: IconProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
      className={className}
    >
      {renderPaths(name)}
    </svg>
  );
}

function renderPaths(name: IconName) {
  switch (name) {
    case 'water_drop':
      return <path d="M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z" fill="currentColor" stroke="none" />;
    case 'map':
      return (
        <>
          <polygon points="3 6 9 3 15 6 21 3 21 18 15 21 9 18 3 21" />
          <line x1="9" y1="3" x2="9" y2="18" />
          <line x1="15" y1="6" x2="15" y2="21" />
        </>
      );
    case 'fact_check':
      return (
        <>
          <rect x="3" y="4" width="18" height="16" rx="2" />
          <line x1="7" y1="9" x2="11" y2="9" />
          <line x1="7" y1="13" x2="11" y2="13" />
          <polyline points="14 11 16 13 19 9" />
        </>
      );
    case 'history':
      return (
        <>
          <path d="M3 12a9 9 0 1 0 3-6.7L3 8" />
          <polyline points="3 3 3 8 8 8" />
          <polyline points="12 7 12 12 15 14" />
        </>
      );
    case 'schedule':
      return (
        <>
          <circle cx="12" cy="12" r="9" />
          <polyline points="12 7 12 12 15.5 14" />
        </>
      );
    case 'info':
      return (
        <>
          <circle cx="12" cy="12" r="9" />
          <line x1="12" y1="11" x2="12" y2="16" />
          <circle cx="12" cy="8" r="0.75" fill="currentColor" />
        </>
      );
    case 'menu':
      return (
        <>
          <line x1="4" y1="7" x2="20" y2="7" />
          <line x1="4" y1="12" x2="20" y2="12" />
          <line x1="4" y1="17" x2="20" y2="17" />
        </>
      );
    case 'close':
      return (
        <>
          <line x1="6" y1="6" x2="18" y2="18" />
          <line x1="18" y1="6" x2="6" y2="18" />
        </>
      );
    case 'warning':
      return (
        <>
          <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
          <line x1="12" y1="9" x2="12" y2="13" />
          <circle cx="12" cy="17" r="0.75" fill="currentColor" />
        </>
      );
    case 'visibility':
      return (
        <>
          <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7z" />
          <circle cx="12" cy="12" r="3" />
        </>
      );
    case 'check_circle':
      return (
        <>
          <circle cx="12" cy="12" r="9" />
          <polyline points="8.5 12.5 11 15 15.5 9.5" />
        </>
      );
    case 'cloud_off':
      return (
        <>
          <path d="M2 2l20 20" />
          <path d="M17.5 19H9a5 5 0 0 1-.87-9.92" />
          <path d="M12.5 7.2A5.5 5.5 0 0 1 19 12.5a3.5 3.5 0 0 1 1.66 4.74" />
        </>
      );
    case 'error':
      return (
        <>
          <circle cx="12" cy="12" r="9" />
          <line x1="12" y1="8" x2="12" y2="12.5" />
          <circle cx="12" cy="16" r="0.75" fill="currentColor" />
        </>
      );
    case 'refresh':
      return (
        <>
          <path d="M21 12a9 9 0 1 1-2.64-6.36L21 8" />
          <polyline points="21 3 21 8 16 8" />
        </>
      );
    case 'hourglass':
      return (
        <>
          <path d="M6 2h12" />
          <path d="M6 22h12" />
          <path d="M7 2v4.5a5 5 0 0 0 2.5 4.33L12 12l2.5-1.17A5 5 0 0 0 17 6.5V2" />
          <path d="M7 22v-4.5a5 5 0 0 1 2.5-4.33L12 12l2.5 1.17A5 5 0 0 1 17 17.5V22" />
        </>
      );
    case 'wifi_off':
      return (
        <>
          <line x1="2" y1="2" x2="22" y2="22" />
          <path d="M8.5 16.5a5 5 0 0 1 7 0" />
          <path d="M5 12.5a10 10 0 0 1 5.17-2.39" />
          <path d="M14.66 10.42a10 10 0 0 1 4.34 2.08" />
          <circle cx="12" cy="19.5" r="0.75" fill="currentColor" />
        </>
      );
    case 'satellite':
      return (
        <>
          <path d="m13 7 4 4" />
          <path d="m15 5 4 4-3 3-4-4z" />
          <path d="m8 12 4 4-3 3-4-4z" />
          <path d="m11 10 3 3" />
          <path d="M4 17a3 3 0 0 0 3 3" />
          <path d="M2 15a7 7 0 0 0 7 7" />
        </>
      );
    case 'arrow_home':
      return (
        <>
          <line x1="5" y1="12" x2="19" y2="12" />
          <polyline points="13 6 19 12 13 18" />
        </>
      );
    case 'rain':
      return (
        <>
          <path d="M17.5 15H7a4 4 0 0 1-.4-7.98A5.5 5.5 0 0 1 17.3 8.2 3.5 3.5 0 0 1 17.5 15Z" />
          <line x1="8" y1="18" x2="7" y2="21" />
          <line x1="12" y1="18" x2="11" y2="21" />
          <line x1="16" y1="18" x2="15" y2="21" />
        </>
      );
    case 'plus':
      return (
        <>
          <line x1="12" y1="5" x2="12" y2="19" />
          <line x1="5" y1="12" x2="19" y2="12" />
        </>
      );
    case 'minus':
      return <line x1="5" y1="12" x2="19" y2="12" />;
    case 'reset':
      return (
        <>
          <polyline points="15 3 21 3 21 9" />
          <polyline points="9 21 3 21 3 15" />
          <line x1="21" y1="3" x2="14" y2="10" />
          <line x1="3" y1="21" x2="10" y2="14" />
        </>
      );
    case 'layers':
      return (
        <>
          <polygon points="12 2 2 7 12 12 22 7 12 2" />
          <polyline points="2 12 12 17 22 12" />
          <polyline points="2 17 12 22 22 17" />
        </>
      );
    case 'chevron_right':
      return <polyline points="9 18 15 12 9 6" />;
    case 'chevron_left':
      return <polyline points="15 18 9 12 15 6" />;
    case 'image_off':
      return (
        <>
          <line x1="2" y1="2" x2="22" y2="22" />
          <path d="M10.41 10.41a2 2 0 1 1-2.83-2.83" />
          <path d="M21 15V5a2 2 0 0 0-2-2H9" />
          <path d="M3 8.7V19a2 2 0 0 0 2 2h10.3" />
          <path d="m21 15-3.09-3.09a2 2 0 0 0-2.82 0L14 13" />
          <path d="m3 16 4-4a2 2 0 0 1 2.83 0L15 17" />
        </>
      );
    case 'help_circle':
      return (
        <>
          <circle cx="12" cy="12" r="9" />
          <path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3" />
          <circle cx="12" cy="17" r="0.75" fill="currentColor" />
        </>
      );
  }
}
