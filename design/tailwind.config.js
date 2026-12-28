/** @type {import('tailwindcss').Config} */
globalThis.tailwind = globalThis.tailwind || {};
globalThis.tailwind.config = {
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        'primary': '#0B4F5C',
        'on-primary': '#FFFFFF',
        'surface': '#FFFFFF',
        'on-surface': '#141B20',
        'on-surface-muted': '#40484B',
        'surface-tint': '#EAF2F4',
        'on-surface-tint': '#141B20',
        'outline': '#8F9699',
        'outline-subtle': '#DCE4E7',
        'status-check-now': '#B5261E',
        'on-status-check-now': '#FFFFFF',
        'status-check-now-bg': '#FFEDEA',
        'status-check-now-fg': '#920608',
        'status-watch': '#8F5B08',
        'on-status-watch': '#FFFFFF',
        'status-watch-bg': '#FFEEDE',
        'status-watch-fg': '#653E00',
        'status-normal': '#385B6E',
        'on-status-normal': '#FFFFFF',
        'status-normal-bg': '#E2F3FF',
        'status-normal-fg': '#0C3446',
        'status-no-recent': '#63696E',
        'on-status-no-recent': '#FFFFFF',
        'status-no-recent-bg': '#ECF1F7',
        'status-no-recent-fg': '#2B3136',
      },
      borderRadius: {
        'sm': '4px',
        'DEFAULT': '6px',
        'md': '8px',
        'full': '9999px',
      },
      spacing: {
        'xs': '8px',
        'sm': '16px',
        'md': '24px',
        'lg': '32px',
        'xl': '40px',
        '2xl': '48px',
      },
      fontFamily: {
        'display': ['"IBM Plex Sans Arabic"', 'sans-serif'],
        'headline': ['"IBM Plex Sans Arabic"', 'sans-serif'],
        'title': ['"IBM Plex Sans Arabic"', 'sans-serif'],
        'body': ['"IBM Plex Sans Arabic"', 'sans-serif'],
        'label': ['"IBM Plex Sans Arabic"', 'sans-serif'],
      },
      fontSize: {
        'display-lg': ['36px', { lineHeight: '44px', fontWeight: '700' }],
        'display-lg-mobile': ['28px', { lineHeight: '36px', fontWeight: '700' }],
        'headline-lg': ['26px', { lineHeight: '34px', fontWeight: '700' }],
        'headline-md': ['22px', { lineHeight: '30px', fontWeight: '700' }],
        'title-md': ['18px', { lineHeight: '26px', fontWeight: '600' }],
        'title-sm': ['16px', { lineHeight: '24px', fontWeight: '600' }],
        'body-lg': ['17px', { lineHeight: '28px', fontWeight: '400' }],
        'body-md': ['15px', { lineHeight: '24px', fontWeight: '400' }],
        'label-md': ['14px', { lineHeight: '20px', fontWeight: '600' }],
        'label-sm': ['12px', { lineHeight: '16px', fontWeight: '500' }],
      },
      transitionDuration: {
        'state-change': '120ms',
      },
      transitionDelay: {
        'state-change': '0ms',
      },
      transitionTimingFunction: {
        'state-change': 'ease-out',
      },
    },
  },
};
if (typeof module !== 'undefined') module.exports = globalThis.tailwind.config;
