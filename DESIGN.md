---
name: "Tigris Plume Watch — Design System"
description: "Right-to-left Arabic spatial monitoring design system in deep petrol teal on white for Iraqi water specialists."
---

## Overview

**Tigris Plume Watch (مرصد بقعة دجلة)** is an operational Arabic right-to-left (`dir="rtl"`, `lang="ar"`) monitoring system for water specialists tracking dark water plumes at the Diyala–Tigris confluence from satellite imagery and rainfall data. The chosen "River map" visual identity pairs a split-screen spatial workspace with calm, high-contrast clinical clarity: deep petrol teal (`#0B4F5C`) on pure white (`#FFFFFF`) and soft river tint (`#EAF2F4`).

## Colors

Brand identity uses deep petrol teal (`#0B4F5C`) against a white (`#FFFFFF`) canvas, soft `#EAF2F4` tint surfaces, and deep slate `#141B20` text. All four operational status hues are strictly functional—never decorative—and every status indicator must pair color with both an icon and Arabic text:

- **Check now (`#B5261E`)**: Immediate field inspection required (`فحص ميداني فوري`).
- **Watch (`#8F5B08`)**: Elevated monitoring state.
- **Normal (`#385B6E`)**: Baseline river conditions.
- **No recent image (`#63696E`)**: Stale or unavailable satellite pass.

Every interactive element must show a visible keyboard focus ring (`focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary`) meeting WCAG 2.2 AA.

```yaml
colors:
  primary: "#0B4F5C"
  on-primary: "#FFFFFF"
  surface: "#FFFFFF"
  on-surface: "#141B20"
  on-surface-muted: "#40484B"
  surface-tint: "#EAF2F4"
  on-surface-tint: "#141B20"
  outline: "#8F9699"
  outline-subtle: "#DCE4E7"
  status-check-now: "#B5261E"
  on-status-check-now: "#FFFFFF"
  status-check-now-bg: "#FFEDEA"
  status-check-now-fg: "#920608"
  status-watch: "#8F5B08"
  on-status-watch: "#FFFFFF"
  status-watch-bg: "#FFEEDE"
  status-watch-fg: "#653E00"
  status-normal: "#385B6E"
  on-status-normal: "#FFFFFF"
  status-normal-bg: "#E2F3FF"
  status-normal-fg: "#0C3446"
  status-no-recent: "#63696E"
  on-status-no-recent: "#FFFFFF"
  status-no-recent-bg: "#ECF1F7"
  status-no-recent-fg: "#2B3136"
```

## Typography

All screens use **IBM Plex Sans Arabic**, an Arabic-friendly geometric-humanist sans-serif with clear counters and crisp legibility. Numbers, timestamps, percentages, and measurements always use Western digits (`0–9`) with `tabular-nums`, and embedded ISO dates/times inside Arabic sentences use left-to-right isolation (`dir="ltr"`).

```yaml
typography:
  display-lg:
    fontFamily: "IBM Plex Sans Arabic"
    fontSize: 36px
    fontWeight: 700
    lineHeight: 44px
  display-lg-mobile:
    fontFamily: "IBM Plex Sans Arabic"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 36px
  headline-lg:
    fontFamily: "IBM Plex Sans Arabic"
    fontSize: 26px
    fontWeight: 700
    lineHeight: 34px
  headline-md:
    fontFamily: "IBM Plex Sans Arabic"
    fontSize: 22px
    fontWeight: 700
    lineHeight: 30px
  title-md:
    fontFamily: "IBM Plex Sans Arabic"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 26px
  title-sm:
    fontFamily: "IBM Plex Sans Arabic"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 24px
  body-lg:
    fontFamily: "IBM Plex Sans Arabic"
    fontSize: 17px
    fontWeight: 400
    lineHeight: 28px
  body-md:
    fontFamily: "IBM Plex Sans Arabic"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 24px
  label-md:
    fontFamily: "IBM Plex Sans Arabic"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
  label-sm:
    fontFamily: "IBM Plex Sans Arabic"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
```

## Layout & Spacing

Full right-to-left (`dir="rtl"`) 12-column desktop grid anchored by a slim right-side navigation rail, a focused status and evidence column, and a two-thirds spatial map or primary content area. All spacing follows a strict `8px` base grid.

```yaml
spacing:
  xs: 8px
  sm: 16px
  md: 24px
  lg: 32px
  xl: 40px
  2xl: 48px
```

## Elevation & Depth

Flat, border-separated hierarchy using `1px` crisp dividers (`outline-subtle`) and subtle tonal shifts (`surface` vs `surface-tint`). No drop shadows, no gradients, and no decorative cards.

## Shapes

Restrained technical corners (`4px` to `8px`) suited to field monitoring instruments.

```yaml
rounded:
  sm: 4px
  DEFAULT: 6px
  md: 8px
  full: 9999px
```

## Motion & Micro-interaction

Fast, understated transitions (`120ms`) on hover and focus states. Zero decorative or looping animations.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
```

## Voice & Content Strategy

Clinical, verifiable Arabic technical prose for water specialists. Strict negative constraints across every screen:
- No gradients, no emojis, no decorative cards.
- No invented data, areas, or claims.
- Every status indicator pairs color with an icon and text.
- Full RTL layout with Western digits (`0–9`) and `<bdi dir="ltr">` around ISO dates/times.
