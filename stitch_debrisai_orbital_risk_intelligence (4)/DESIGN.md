---
name: Orbital Telemetry & Situational Awareness
colors:
  surface: '#061423'
  surface-dim: '#061423'
  surface-bright: '#2d3a4b'
  surface-container-lowest: '#020f1e'
  surface-container-low: '#0e1c2c'
  surface-container: '#132030'
  surface-container-high: '#1d2b3b'
  surface-container-highest: '#283646'
  on-surface: '#d5e4f9'
  on-surface-variant: '#bbc9ce'
  inverse-surface: '#d5e4f9'
  inverse-on-surface: '#243142'
  outline: '#859398'
  outline-variant: '#3c494e'
  surface-tint: '#37d7ff'
  primary: '#a8e9ff'
  on-primary: '#003642'
  primary-container: '#21d4fd'
  on-primary-container: '#00586b'
  inverse-primary: '#00677d'
  secondary: '#b4c5ff'
  on-secondary: '#002a77'
  secondary-container: '#0051d5'
  on-secondary-container: '#c8d3ff'
  tertiary: '#66f7c5'
  on-tertiary: '#003828'
  tertiary-container: '#43daaa'
  on-tertiary-container: '#005c43'
  error: '#ffb4ab'
  on-error: '#690005'
  error-container: '#93000a'
  on-error-container: '#ffdad6'
  primary-fixed: '#b3ebff'
  primary-fixed-dim: '#37d7ff'
  on-primary-fixed: '#001f27'
  on-primary-fixed-variant: '#004e5f'
  secondary-fixed: '#dbe1ff'
  secondary-fixed-dim: '#b4c5ff'
  on-secondary-fixed: '#00174b'
  on-secondary-fixed-variant: '#003ea7'
  tertiary-fixed: '#6afbc9'
  tertiary-fixed-dim: '#48dead'
  on-tertiary-fixed: '#002116'
  on-tertiary-fixed-variant: '#00513b'
  background: '#061423'
  on-background: '#d5e4f9'
  surface-variant: '#283646'
typography:
  headline-xl:
    fontFamily: Space Grotesk
    fontSize: 36px
    fontWeight: '600'
    lineHeight: 44px
    letterSpacing: -0.02em
  headline-xl-mobile:
    fontFamily: Space Grotesk
    fontSize: 28px
    fontWeight: '600'
    lineHeight: 34px
    letterSpacing: -0.01em
  headline-lg:
    fontFamily: Space Grotesk
    fontSize: 26px
    fontWeight: '600'
    lineHeight: 32px
    letterSpacing: -0.01em
  headline-md:
    fontFamily: Space Grotesk
    fontSize: 20px
    fontWeight: '500'
    lineHeight: 26px
  headline-sm:
    fontFamily: Space Grotesk
    fontSize: 16px
    fontWeight: '500'
    lineHeight: 22px
  body-lg:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
  body-md:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
  body-sm:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '400'
    lineHeight: 16px
  label-md:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '500'
    lineHeight: 16px
    letterSpacing: 0.04em
  label-sm:
    fontFamily: Inter
    fontSize: 10px
    fontWeight: '600'
    lineHeight: 14px
    letterSpacing: 0.06em
  telemetry-lg:
    fontFamily: monospace
    fontSize: 16px
    fontWeight: '600'
    lineHeight: 22px
    letterSpacing: 0.02em
  telemetry-md:
    fontFamily: monospace
    fontSize: 13px
    fontWeight: '500'
    lineHeight: 18px
    letterSpacing: 0.01em
  telemetry-sm:
    fontFamily: monospace
    fontSize: 11px
    fontWeight: '400'
    lineHeight: 14px
    letterSpacing: 0.01em
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  gutter: 1rem
  gutter-desktop: 1.5rem
  margin: 1rem
  margin-desktop: 2rem
  space-xs: 0.25rem
  space-sm: 0.5rem
  space-md: 1rem
  space-lg: 1.5rem
  space-xl: 2rem
---

## Brand & Style

This design system establishes an aerospace-grade interface standard for Space Situational Awareness (SSA), orbital tracking, and automated collision-avoidance intelligence. Designed for satellite fleet operators, orbital safety analysts, and space defense command stations, the system prioritizes instantaneous comprehension under high cognitive load, mission-critical certitude, and mathematical clarity.

The visual style blends precision aerospace instrumentation with technical minimalism. Crisp 1px structural framing, high-contrast tactical cyan accents, and disciplined deep-void surface tiers eliminate visual noise. Physical metaphors are replaced with functional telemetry layouts: high-density numeric feeds, orbital path indicators, sensor validation flags, and direct spatial visualization viewports. Every visual element communicates operational status, certainty level, or actionable vector adjustments.

## Colors

The palette operates in a calibrated deep-void space environment optimized for multi-screen operations centers and prolonged low-light surveillance shifts.

### Background and Structural Hierarchy
- **Canvas Base (`#080D18`)**: Deep orbital void foundation for full-screen dashboards, canvas viewports, and primary frame containers.
- **Surface Layer 1 (`#101827`)**: Intermediate workspace panels, sidebars, navigation docks, and orbital track shelves.
- **Surface Layer 2 / Card Background (`#151F30`)**: Elevated cards, telemetry inspection sheets, table headers, and modal overlays.
- **Structural Border (`#25344A`)**: Universal 1px boundary layer separating analytical zones without relying on visual weight or heavy shadows.

### Accents and Status Telemetry
- **Primary Accent (`#21D4FD`)**: High-luminance cyan reserved for active targets, selected spacecraft, current ephemeris tracks, active trajectory vectors, and primary action controls.
- **Secondary Accent (`#477BFF`)**: Electric blue for systemic operations, auxiliary sensor arrays, secondary orbits, and passive tracking data.
- **Status Red / Conjunction Alert (`#FF5263`)**: Critical conjunction warnings, high probability of collision (PoC), thruster malfunctions, and immediate trajectory deviations.
- **Status Amber / Degradation Warning (`#FFB547`)**: Moderate drift, solar weather alerts, sensor track loss, or calculated orbital divergence.
- **Status Green / Nominal (`#29C99A`)**: Verified orbit, nominal station keeping, active uplink, and zero-collision safe clearance.

### Data Verification Accents
- **Validated / Live Mode (`#29C99A` glow with `#151F30` surface)**: Verified real-time radar/optical sensor feeds.
- **Simulated / Demo Mode (`#FFB547` dashed frame)**: Synthetic ephemeris, Monte Carlo predictive models, and re-entry simulations.

### Typography & Content
- **Text High-Luminance (`#F3F6FC`)**: Primary values, headings, vectors, active coordinates, and state indicators.
- **Text Muted (`#96A4B8`)**: Labels, secondary attributes, unit types, table column definitions, and inactive timestamps.

## Typography

The typography architecture reinforces mission reliability through strict functional separation across three roles:

1. **Strategic & Section Displays (`Space Grotesk`)**: Technical, clean geometric headlines that balance futuristic aerospace precision with structural weight. Reserved for view titles, object names, status overviews, and major module headers.
2. **Operational Interface & Controls (`Inter`)**: High-legibility neutral sans-serif applied to operational prose, navigation items, analytical forms, button triggers, and state labels.
3. **Data & Instrument Telemetry (`Monospace / JetBrains Mono`)**: Strict tabular alignment is mandated for NORAD catalog numbers, Two-Line Element sets (TLEs), Keplerian orbital elements, UTC timestamps, latitude/longitude/altitude vectors, and miss-distance calculations. Numbers must never shift horizontal alignment during live sensor recalculations.

## Layout & Spacing

The layout model is governed by high-density operational requirements, using a responsive fluid grid system designed to support dual-display telemetry consoles, full-screen 3D orbital space situational displays, and field laptops.

- **Desktop (1440px and above)**: 12-column or full-span split viewport configuration. 24px margins, 24px gutters. Center stage is prioritized for 3D trajectory viewports and orbital maps, flanked by 320px–420px persistent collapsable telemetry sidebars.
- **Tablet / Mid-tier Screens (768px – 1439px)**: 8-column layout. 16px margins, 16px gutters. Analytical shelves collapse into dockable bottom drawers or tabbed side-panels.
- **Mobile (Below 768px)**: 4-column reflow. 16px margins, 12px gutters. Telemetry shifts from horizontal matrices to vertically stacked numerical metric cards with quick swipe gestures for coordinate channels.

Inner element spacing follows a strict 4px/8px modular rhythm (`space-xs` = 4px, `space-sm` = 8px, `space-md` = 16px, `space-lg` = 24px, `space-xl` = 32px), ensuring compact data tables and zero extraneous vertical whitespace that could push critical flight alarms below the viewport fold.

## Elevation & Depth

Visual hierarchy uses crisp planar layering and chromatic luminance rather than blurred ambient drop shadows. In space situational interfaces, heavy dark shadows create false depth cues and reduce contrast against dark maps.

1. **Base Layer (Level 0 - `#080D18`)**: Deep universe backdrop; hosting three-dimensional celestial globes, vector planes, and satellite tracks.
2. **Sub-surface Layer (Level 1 - `#101827`)**: Structural shells, fixed navigation rails, and docked toolbars. Framed by 1px solid `#25344A`.
3. **Card Layer (Level 2 - `#151F30`)**: Tactical telemetry cards, payload specifications, coordinate groups, and incident tables. Defined with 1px solid `#25344A`.
4. **Focused / Critical Overlays (Level 3 - `#151F30` with Accent Edge)**: Interactive popovers, active trajectory changes, and maneuver calculation windows. Outlined in `rgba(33, 212, 253, 0.4)` with an ultra-subtle directional glow: `0 0 16px rgba(33, 212, 253, 0.15)`.
5. **Emergency Conjunction Horizon**: Elevated alert banners and critical breach notices apply a sharp 1px `#FF5263` outline with a localized emergency pulse: `0 0 18px rgba(255, 82, 99, 0.2)`.

## Shapes

The interface balances military-grade ruggedness with contemporary avionics polish. 

A standard curvature of `roundedness: 2` (8px standard, 12px to 14px for elevated modules and main viewport containers) is enforced. This softens harsh brutalist corners while avoiding toy-like pill shapes that waste dense layout space.

- **Buttons, Inputs, and Badges**: 6px to 8px border radius.
- **Containers, Telemetry Panels, and Cards**: 10px to 12px border radius.
- **3D Viewport Containers and Modal Sheets**: 14px border radius.
- **Coordinate Tags & Status Pills**: Retain an intentional tight curve (4px) or full containment (9999px) strictly for status indicators to visually separate static data from clickable control surfaces.

## Components

### Buttons & Operational Triggers
- **Primary Action (Active Vector / Command)**: Background `#21D4FD`, text `#080D18` (`fontWeight: 600`), 1px solid `#21D4FD`, corner radius 8px. Hover state shifts to `#477BFF` with cyan light bleed.
- **Secondary Action (Maneuver Simulation / Filter)**: Background `#151F30`, text `#F3F6FC`, 1px solid `#25344A`. Hover shifts border to `#21D4FD` and text to `#21D4FD`.
- **Destructive / Abort Action**: Background `rgba(255, 82, 99, 0.12)`, text `#FF5263`, 1px solid `#FF5263`.

### Scientific Data Tables
- Header cells: `#96A4B8`, uppercase `label-sm`, background `#101827`, bottom border 1px solid `#25344A`.
- Data rows: Height 38px, alternating striping using `rgba(255, 255, 255, 0.01)`, bottom border 1px solid `rgba(37, 52, 74, 0.6)`. Monospace typography used for NORAD IDs, inclinations, apogee, perigee, and BSTAR drag terms.
- Row alert state: High-risk conjunctions tint the entire row background to `rgba(255, 82, 99, 0.08)` with a solid 3px `#FF5263` left indicator bar.

### Status Badges & Transparency Flags
- **Validated / Live Sensor Flag**: Background `rgba(41, 201, 154, 0.12)`, text `#29C99A`, border 1px solid `#29C99A`, dot indicator 6px pulsing green.
- **Demo / Simulated Flag**: Background `rgba(255, 181, 71, 0.12)`, text `#FFB547`, border 1px dashed `#FFB547`. Used clearly to label synthetic tracks and projected orbital decay runs.
- **Critical Risk Indicator**: Background `rgba(255, 82, 99, 0.15)`, text `#FF5263`, border 1px solid `#FF5263`.

### 3D Viewport Containers
- Orbital maps and deep-space celestial views must be encapsulated in a container using surface `#080D18`, framed with 1px solid `#25344A` and a top-right corner HUD coordinate tag. HUD overlays inside the viewport must use backdrop-filter blur (`8px`) with semi-transparent surfaces (`rgba(16, 24, 39, 0.75)`).

### Input Fields & Parameter Sliders
- Background `#101827`, border 1px solid `#25344A`, text `#F3F6FC`, placeholder `#96A4B8`.
- Focus state: Border transitions to `#21D4FD` with an immediate 1px glow line. No native browser outline rings.
- Numerical inputs must support direct unit prefixes and suffixes (e.g., `km`, `km/s`, `deg`, `UTC`) rendered in monospace muted text.