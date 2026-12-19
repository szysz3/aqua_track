/**
 * AquaTrack Water Meter Cards — Liquid Glass Lovelace Suite
 * Zero-dependency custom Web Components for Home Assistant (Sensus 820).
 * Frosted Liquid Glass styling with automatic dark/light theme support.
 *
 * Provides two cards from a single module:
 *   - custom:aquatrack-water-card      Animated Liquid Glass hero meter card
 *   - custom:aquatrack-ocr-photo-card  Processed OCR meter photo preview + zoom lightbox
 *
 * Installation:
 *   1. Copy this file to /config/www/aquatrack-water-card.js
 *   2. Add Lovelace resource: /local/aquatrack-water-card.js?v=3 (type: JavaScript Module)
 *   3. Add cards to dashboard (see dashboards/aquatrack-water-tab.yaml)
 */

(() => {
const CARD_VERSION = "2.3.0";

const DEFAULT_ENTITIES = {
  meter_total: "sensor.aquatrack_water_meter_total",
  usage_24h: "sensor.aquatrack_water_usage_24h",
  flow_rate: "sensor.aquatrack_water_flow_rate",
  bill_cost: "sensor.aquatrack_water_bill_cost",
  bill_usage: "sensor.aquatrack_water_bill_usage",
  cost_24h: "sensor.aquatrack_water_24h_cost",
  battery_level: "sensor.aquatrack_battery_level",
  battery_voltage: "sensor.aquatrack_battery_voltage",
  power_mode: "sensor.aquatrack_power_mode",
  ocr_status: "sensor.aquatrack_ocr_status",
  leak_detected: "binary_sensor.aquatrack_leak_detected",
  high_usage_alert: "binary_sensor.aquatrack_high_usage_alert",
  sensor_offline: "binary_sensor.aquatrack_sensor_offline",
  ocr_quarantined: "binary_sensor.aquatrack_ocr_quarantined",
  battery_low: "binary_sensor.aquatrack_battery_low",
};

const STYLES = `
  :host {
    display: block;
    --aw-rgb: 14, 165, 233;
    --aw-deep-rgb: 3, 105, 161;
    --aw-bright: #38bdf8;
    --aw-wave-front: 6.5s;
    --aw-wave-back: 10.5s;
    --aw-wave-shimmer: 14s;
    --aw-bg: rgba(16, 22, 33, 0.64);
    --aw-border: rgba(255, 255, 255, 0.13);
    --aw-highlight: rgba(255, 255, 255, 0.24);
    --aw-text: var(--primary-text-color, #f8fafc);
    --aw-muted: var(--secondary-text-color, rgba(226, 232, 240, 0.72));
    --aw-shadow: 0 12px 34px -10px rgba(0, 0, 0, 0.45);
    --aw-pill-bg: rgba(15, 23, 42, 0.36);
    --aw-pill-border: rgba(255, 255, 255, 0.13);
    --aw-pill-hover: rgba(15, 23, 42, 0.52);
    --aw-drum-bg: linear-gradient(180deg, rgba(8, 13, 24, 0.76) 0%, rgba(22, 32, 50, 0.56) 50%, rgba(8, 13, 24, 0.80) 100%);
    --aw-drum-border: rgba(255, 255, 255, 0.15);
    --aw-drum-frac-bg: rgba(15, 23, 42, 0.36);
    --aw-drum-frac-border: rgba(255, 255, 255, 0.09);
    --aw-drum-frac-text: rgba(203, 213, 225, 0.74);
  }

  :host([theme-mode="light"]) {
    --aw-bg: rgba(255, 255, 255, 0.68);
    --aw-border: rgba(15, 23, 42, 0.10);
    --aw-highlight: rgba(255, 255, 255, 0.92);
    --aw-text: var(--primary-text-color, #0f172a);
    --aw-muted: var(--secondary-text-color, rgba(15, 23, 42, 0.62));
    --aw-shadow: 0 10px 28px -10px rgba(15, 23, 42, 0.16);
    --aw-pill-bg: rgba(255, 255, 255, 0.64);
    --aw-pill-border: rgba(15, 23, 42, 0.10);
    --aw-pill-hover: rgba(255, 255, 255, 0.86);
    --aw-drum-bg: linear-gradient(180deg, rgba(241, 245, 249, 0.94) 0%, rgba(255, 255, 255, 0.98) 50%, rgba(226, 232, 240, 0.90) 100%);
    --aw-drum-border: rgba(15, 23, 42, 0.14);
    --aw-drum-frac-bg: rgba(241, 245, 249, 0.62);
    --aw-drum-frac-border: rgba(15, 23, 42, 0.08);
    --aw-drum-frac-text: rgba(51, 65, 85, 0.68);
  }

  ha-card {
    display: block;
    position: relative;
    overflow: hidden;
    width: 100%;
    min-height: var(--aw-min-height, 224px);
    box-sizing: border-box;
    border-radius: var(--ha-card-border-radius, 22px);
    background:
      radial-gradient(
        118% 92% at 50% 108%,
        rgba(var(--aw-rgb), 0.24) 0%,
        rgba(var(--aw-rgb), 0.05) 54%,
        transparent 80%
      ),
      var(--aw-bg);
    backdrop-filter: blur(22px) saturate(150%);
    -webkit-backdrop-filter: blur(22px) saturate(150%);
    border: 1px solid var(--aw-border);
    box-shadow:
      inset 0 1px 0 0 var(--aw-highlight),
      var(--aw-shadow);
    color: var(--aw-text);
    font-family: var(--paper-font-body1_-_font-family, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif);
    user-select: none;
    -webkit-tap-highlight-color: transparent;
    transition: border-color 0.45s ease, box-shadow 0.45s ease;
  }

  ha-card.compact {
    min-height: var(--aw-min-height, 196px);
  }

  ha-card:hover {
    border-color: rgba(var(--aw-rgb), 0.38);
  }

  ha-card.alert {
    border-color: rgba(var(--aw-rgb), 0.56);
    box-shadow:
      inset 0 1px 0 0 rgba(var(--aw-rgb), 0.38),
      0 0 30px -8px rgba(var(--aw-rgb), 0.44),
      var(--aw-shadow);
  }

  ha-card.stale .water-svg {
    filter: saturate(0.18) opacity(0.58);
  }

  /* Full-bleed animated water flow background */
  .water-svg {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    display: block;
    pointer-events: none;
    transition: filter 0.45s ease;
  }

  .wave-layer {
    transition: transform 1.1s cubic-bezier(0.22, 1, 0.36, 1);
    will-change: transform;
  }

  .wave-back {
    animation: flow-back var(--aw-wave-back) linear infinite;
    will-change: transform;
  }

  .wave-front {
    animation: flow-front var(--aw-wave-front) linear infinite;
    will-change: transform;
  }

  .wave-shimmer {
    animation: flow-shimmer var(--aw-wave-shimmer) linear infinite;
    will-change: transform;
  }

  .droplet {
    fill: rgba(255, 255, 255, 0.42);
    transform-box: fill-box;
    transform-origin: center;
    animation: droplet-drift var(--d-dur, 6s) ease-in-out infinite;
    animation-delay: var(--d-delay, 0s);
    will-change: transform, opacity;
  }

  .leak-ripple {
    fill: none;
    stroke: rgba(248, 113, 113, 0.55);
    stroke-width: 1.4;
    opacity: 0;
    transform-origin: 200px 168px;
    pointer-events: none;
  }

  ha-card.leak .leak-ripple {
    animation: ripple-out 2.8s cubic-bezier(0.16, 1, 0.3, 1) infinite;
    animation-delay: var(--r-delay, 0s);
  }

  /* Foreground Glass UI */
  .content {
    position: relative;
    z-index: 2;
    min-height: inherit;
    padding: 16px 18px 14px;
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 12px;
  }

  ha-card.compact .content {
    padding: 13px 15px 11px;
    gap: 9px;
  }

  /* Header */
  .top-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    cursor: pointer;
  }

  .label-group {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
  }

  .dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    flex-shrink: 0;
    background: var(--aw-bright);
    box-shadow: 0 0 10px rgba(var(--aw-rgb), 0.9);
    animation: breathe 3s ease-in-out infinite;
  }

  .dot.flowing {
    animation: flow-pulse 1.5s ease-in-out infinite;
  }

  .dot.alert {
    animation: pulse 1.05s ease-in-out infinite;
  }

  .dot.offline {
    background: #64748b;
    box-shadow: none;
    animation: none;
  }

  .title-text {
    font-size: 13.5px;
    font-weight: 650;
    letter-spacing: -0.01em;
    color: var(--aw-text);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .subtitle-chip {
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 0.02em;
    color: var(--aw-muted);
    opacity: 0.85;
    white-space: nowrap;
  }

  .badge {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 650;
    letter-spacing: 0.01em;
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    background: var(--aw-pill-bg);
    border: 1px solid var(--aw-pill-border);
    color: var(--aw-text);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
    flex-shrink: 0;
    cursor: pointer;
    transition: background 0.2s ease, border-color 0.2s ease;
  }

  .badge:hover {
    background: var(--aw-pill-hover);
    border-color: rgba(var(--aw-rgb), 0.45);
  }

  .badge.flow {
    background: rgba(14, 165, 233, 0.22);
    border-color: rgba(56, 189, 248, 0.48);
    color: #bae6fd;
  }

  :host([theme-mode="light"]) .badge.flow {
    background: rgba(14, 165, 233, 0.14);
    border-color: rgba(2, 132, 199, 0.38);
    color: #0369a1;
  }

  .badge.warn {
    background: rgba(245, 158, 11, 0.24);
    border-color: rgba(245, 158, 11, 0.55);
    color: #fde68a;
  }

  :host([theme-mode="light"]) .badge.warn {
    color: #92400e;
  }

  .badge.danger {
    background: rgba(239, 68, 68, 0.28);
    border-color: rgba(248, 113, 113, 0.68);
    color: #fecaca;
    animation: pulse 1.2s ease-in-out infinite;
  }

  :host([theme-mode="light"]) .badge.danger {
    color: #991b1b;
  }

  .badge.hidden {
    display: none;
  }

  /* Center Sensus 820 Odometer */
  .hero {
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 4px 0;
    cursor: pointer;
  }

  .odometer {
    display: inline-flex;
    align-items: flex-end;
    justify-content: center;
    flex-wrap: nowrap;
    gap: 3px;
    font-variant-numeric: tabular-nums;
  }

  .digit-group {
    display: inline-flex;
    align-items: center;
    gap: 3px;
  }

  .drum {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 30px;
    height: 42px;
    border-radius: 9px;
    background: var(--aw-drum-bg);
    border: 1px solid var(--aw-drum-border);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.16),
      inset 0 -2px 5px rgba(0, 0, 0, 0.22),
      0 4px 12px -4px rgba(0, 0, 0, 0.30);
    font-size: 25px;
    font-weight: 740;
    letter-spacing: -0.02em;
    color: var(--aw-text);
    line-height: 1;
    transition: transform 0.25s ease, border-color 0.3s ease;
  }

  ha-card.compact .drum {
    width: 24px;
    height: 34px;
    font-size: 20px;
    border-radius: 8px;
  }

  .drum.frac {
    width: 24px;
    height: 34px;
    border-radius: 8px;
    font-size: 18px;
    font-weight: 600;
    background: var(--aw-drum-frac-bg);
    border-color: var(--aw-drum-frac-border);
    color: var(--aw-drum-frac-text);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.08);
  }

  ha-card.compact .drum.frac {
    width: 20px;
    height: 28px;
    font-size: 15px;
    border-radius: 7px;
  }

  .drum.leading {
    opacity: 0.42;
  }

  .odo-sep {
    font-size: 20px;
    font-weight: 700;
    color: var(--aw-muted);
    padding: 0 2px 3px;
    line-height: 1;
  }

  .odo-unit {
    font-size: 13.5px;
    font-weight: 650;
    color: var(--aw-muted);
    margin-left: 5px;
    padding-bottom: 3px;
    letter-spacing: -0.01em;
  }

  @media (max-width: 370px) {
    .drum {
      width: 23px;
      height: 34px;
      font-size: 19px;
      border-radius: 7px;
    }
    .drum.frac {
      width: 19px;
      height: 28px;
      font-size: 14.5px;
      border-radius: 6px;
    }
    .odo-unit {
      font-size: 12px;
      margin-left: 3px;
    }
  }

  /* 2-Column Glass KPI Strip */
  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
  }

  .kpi {
    padding: 10px 12px;
    border-radius: 14px;
    background: var(--aw-pill-bg);
    border: 1px solid var(--aw-pill-border);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    display: flex;
    flex-direction: column;
    gap: 2px;
    cursor: pointer;
    transition: background 0.2s ease, border-color 0.2s ease, transform 0.14s ease;
    min-width: 0;
  }

  .kpi:hover {
    background: var(--aw-pill-hover);
    border-color: rgba(var(--aw-rgb), 0.42);
  }

  .kpi:active {
    transform: scale(0.98);
  }

  .kpi-label {
    font-size: 10px;
    font-weight: 650;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--aw-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .kpi-value {
    font-size: 16px;
    font-weight: 720;
    color: var(--aw-text);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    letter-spacing: -0.02em;
  }

  .kpi-value.accent {
    color: var(--aw-bright);
  }

  :host([theme-mode="light"]) .kpi-value.accent {
    color: #0284c7;
  }

  ha-card.alert .kpi-value.accent {
    color: #fca5a5;
  }

  :host([theme-mode="light"]) ha-card.alert .kpi-value.accent {
    color: #dc2626;
  }

  .kpi-sub {
    font-size: 11px;
    font-weight: 550;
    color: var(--aw-muted);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  /* Bottom Telemetry Footer */
  .bottom-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    font-size: 11.5px;
    font-weight: 550;
    color: var(--aw-muted);
    font-variant-numeric: tabular-nums;
    text-shadow: 0 1px 8px rgba(0, 0, 0, 0.22);
    flex-wrap: wrap;
  }

  :host([theme-mode="light"]) .bottom-row {
    text-shadow: 0 1px 8px rgba(255, 255, 255, 0.65);
  }

  .foot-item {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    cursor: pointer;
    white-space: nowrap;
  }

  .foot-item:hover {
    color: var(--aw-text);
  }

  .foot-item strong {
    color: var(--aw-text);
    font-weight: 650;
  }

  .foot-item.warn strong {
    color: #fbbf24;
  }

  :host([theme-mode="light"]) .foot-item.warn strong {
    color: #b45309;
  }

  @keyframes flow-front {
    from { transform: translateX(0px); }
    to   { transform: translateX(-200px); }
  }

  @keyframes flow-back {
    from { transform: translateX(-240px); }
    to   { transform: translateX(0px); }
  }

  @keyframes flow-shimmer {
    from { transform: translateX(0px); }
    to   { transform: translateX(-160px); }
  }

  @keyframes droplet-drift {
    0%   { transform: translate(0px, 96px) scale(0.5); opacity: 0; }
    18%  { opacity: 0.52; }
    80%  { opacity: 0.34; }
    100% { transform: translate(24px, 6px) scale(1.1); opacity: 0; }
  }

  @keyframes ripple-out {
    0%   { transform: scale(0.25); opacity: 0.72; }
    100% { transform: scale(2.6); opacity: 0; }
  }

  @keyframes breathe {
    0%, 100% { opacity: 1; transform: scale(1); }
    50%      { opacity: 0.55; transform: scale(0.88); }
  }

  @keyframes flow-pulse {
    0%, 100% { opacity: 1; transform: scale(1.08); }
    50%      { opacity: 0.65; transform: scale(0.86); }
  }

  @keyframes pulse {
    0%, 100% { opacity: 1; }
    50%      { opacity: 0.48; }
  }

  @media (prefers-reduced-motion: reduce) {
    .wave-front, .wave-back, .wave-shimmer, .droplet, .leak-ripple, .dot, .badge {
      animation: none !important;
    }
    .wave-layer {
      transition: none !important;
    }
  }
`;

const TEMPLATE = `
  <style>${STYLES}</style>
  <ha-card id="card">
    <svg class="water-svg" viewBox="0 0 400 224" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <defs>
        <linearGradient id="aw-front" x1="0" y1="0" x2="0" y2="1">
          <stop id="stop-f1" offset="0%" stop-color="#0ea5e9" stop-opacity="0.56" />
          <stop id="stop-f2" offset="52%" stop-color="#0ea5e9" stop-opacity="0.42" />
          <stop id="stop-f3" offset="100%" stop-color="#0369a1" stop-opacity="0.72" />
        </linearGradient>
        <linearGradient id="aw-back" x1="0" y1="0" x2="0" y2="1">
          <stop id="stop-b1" offset="0%" stop-color="#38bdf8" stop-opacity="0.30" />
          <stop id="stop-b2" offset="100%" stop-color="#0369a1" stop-opacity="0.44" />
        </linearGradient>
        <linearGradient id="aw-shimmer" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0%" stop-color="#2dd4bf" stop-opacity="0.10" />
          <stop offset="50%" stop-color="#7dd3fc" stop-opacity="0.28" />
          <stop offset="100%" stop-color="#2dd4bf" stop-opacity="0.10" />
        </linearGradient>
        <linearGradient id="aw-sheen" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#ffffff" stop-opacity="0.14" />
          <stop offset="36%" stop-color="#ffffff" stop-opacity="0.02" />
          <stop offset="100%" stop-color="#ffffff" stop-opacity="0" />
        </linearGradient>
      </defs>

      <!-- Animated leak sonar ripples (visible only in leak state) -->
      <circle class="leak-ripple" cx="200" cy="168" r="32" style="--r-delay: 0s" />
      <circle class="leak-ripple" cx="200" cy="168" r="32" style="--r-delay: 1.4s" />

      <!-- Multi-layer flowing water current -->
      <g id="wave-layer" class="wave-layer" style="transform: translateY(134px);">
        <path class="wave-back" fill="url(#aw-back)"
          d="M 0 6 Q 60 -10 120 6 T 240 6 T 360 6 T 480 6 T 600 6 T 720 6 L 720 220 L 0 220 Z" />

        <path class="wave-shimmer" fill="url(#aw-shimmer)"
          d="M 0 12 Q 40 -2 80 12 T 160 12 T 240 12 T 320 12 T 400 12 T 480 12 T 560 12 L 560 220 L 0 220 Z" />

        <g class="wave-front">
          <path fill="url(#aw-front)"
            d="M 0 0 Q 50 -9 100 0 T 200 0 T 300 0 T 400 0 T 500 0 T 600 0 T 700 0 T 800 0 L 800 220 L 0 220 Z" />
          <path fill="none" stroke="rgba(255, 255, 255, 0.44)" stroke-width="1.5"
            d="M 0 0 Q 50 -9 100 0 T 200 0 T 300 0 T 400 0 T 500 0 T 600 0 T 700 0 T 800 0" />
        </g>

        <!-- Rising micro-bubbles drifting with the stream -->
        <circle class="droplet" cx="38"  cy="0" r="2.3" style="--d-dur: 5.2s; --d-delay: -0.9s" />
        <circle class="droplet" cx="96"  cy="0" r="3.4" style="--d-dur: 6.7s; --d-delay: -3.1s" />
        <circle class="droplet" cx="158" cy="0" r="2.1" style="--d-dur: 4.9s; --d-delay: -1.7s" />
        <circle class="droplet" cx="218" cy="0" r="3.1" style="--d-dur: 6.2s; --d-delay: -4.2s" />
        <circle class="droplet" cx="278" cy="0" r="3.7" style="--d-dur: 7.3s; --d-delay: -2.3s" />
        <circle class="droplet" cx="332" cy="0" r="2.4" style="--d-dur: 5.6s; --d-delay: -3.6s" />
        <circle class="droplet" cx="374" cy="0" r="2.8" style="--d-dur: 6.0s; --d-delay: -1.2s" />
      </g>

      <!-- Soft glass sheen -->
      <rect x="0" y="0" width="400" height="224" fill="url(#aw-sheen)" />
    </svg>

    <div class="content">
      <div class="top-row" id="top-row" title="Tap for meter history">
        <div class="label-group">
          <span class="dot" id="dot"></span>
          <span class="title-text" id="title">Water Meter</span>
          <span class="subtitle-chip" id="subtitle">Sensus 820</span>
        </div>
        <div class="badge hidden" id="badge" title="Tap for flow rate history"></div>
      </div>

      <div class="hero" id="hero" title="Tap for total water consumption history">
        <div class="odometer" id="odometer" aria-label="Water meter reading">
          <div class="digit-group">
            <span class="drum" id="dig-0">-</span>
            <span class="drum" id="dig-1">-</span>
            <span class="drum" id="dig-2">-</span>
            <span class="drum" id="dig-3">-</span>
            <span class="drum" id="dig-4">-</span>
          </div>
          <span class="odo-sep">.</span>
          <div class="digit-group">
            <span class="drum frac" id="dig-5">-</span>
            <span class="drum frac" id="dig-6">-</span>
            <span class="drum frac" id="dig-7">-</span>
          </div>
          <span class="odo-unit">m³</span>
        </div>
      </div>

      <div class="kpi-grid">
        <div class="kpi" id="kpi-bill" title="Tap for bill cost history">
          <span class="kpi-label">Since Payment</span>
          <span class="kpi-value accent" id="bill-val">-- PLN</span>
          <span class="kpi-sub" id="bill-sub">-- m³</span>
        </div>
        <div class="kpi" id="kpi-24h" title="Tap for 24h usage history">
          <span class="kpi-label">Last 24h</span>
          <span class="kpi-value" id="u24-val">-- L</span>
          <span class="kpi-sub" id="u24-sub">-- PLN</span>
        </div>
      </div>

      <div class="bottom-row">
        <span class="foot-item" id="foot-power" title="Tap for battery / voltage details">--</span>
        <span class="foot-item" id="foot-ocr" title="Tap for OCR status">OCR --</span>
      </div>
    </div>
  </ha-card>
`;

class AquaTrackWaterCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {
      title: "Water Meter",
      subtitle: "Sensus 820",
      currency: "PLN",
      compact: false,
      theme_mode: "auto",
      entities: { ...DEFAULT_ENTITIES },
    };
    this._hass = null;
    this._initialized = false;
    this._lastSig = null;
    this._ageTimer = null;
    this._badgeEntity = DEFAULT_ENTITIES.flow_rate;
  }

  static getStubConfig() {
    return {
      title: "Water Meter",
      subtitle: "Sensus 820",
      currency: "PLN",
    };
  }

  setConfig(config) {
    this._config = {
      title: "Water Meter",
      subtitle: "Sensus 820",
      currency: "PLN",
      compact: false,
      theme_mode: "auto",
      ...config,
      entities: {
        ...DEFAULT_ENTITIES,
        ...(config && config.entities ? config.entities : {}),
      },
    };
    this._badgeEntity = this._config.entities.flow_rate;

    if (this._initialized) {
      this._applyConfig();
      this._lastSig = null;
      this._update();
    }
  }

  connectedCallback() {
    if (!this._initialized) this._build();
    this._applyConfig();
    this._update();
    if (!this._ageTimer) {
      this._ageTimer = window.setInterval(() => this._updateFreshness(), 30000);
    }
  }

  disconnectedCallback() {
    if (this._ageTimer) {
      window.clearInterval(this._ageTimer);
      this._ageTimer = null;
    }
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._initialized) {
      this._build();
      this._applyConfig();
    }
    this._syncTheme();
    const sig = this._signature();
    if (sig !== this._lastSig) {
      this._lastSig = sig;
      this._update();
    }
  }

  getCardSize() {
    return this._config.compact ? 3 : 4;
  }

  getGridOptions() {
    return {
      columns: 12,
      min_columns: 6,
      rows: this._config.compact ? 3 : 4,
      min_rows: 3,
    };
  }

  _fireMoreInfo(entityId) {
    if (!entityId) return;
    this.dispatchEvent(
      new CustomEvent("hass-more-info", {
        bubbles: true,
        composed: true,
        detail: { entityId },
      })
    );
  }

  _build() {
    this.shadowRoot.innerHTML = TEMPLATE;
    const q = (id) => this.shadowRoot.getElementById(id);

    this._el = {
      card: q("card"),
      waveLayer: q("wave-layer"),
      stopF1: q("stop-f1"),
      stopF2: q("stop-f2"),
      stopF3: q("stop-f3"),
      stopB1: q("stop-b1"),
      stopB2: q("stop-b2"),
      topRow: q("top-row"),
      hero: q("hero"),
      dot: q("dot"),
      title: q("title"),
      subtitle: q("subtitle"),
      badge: q("badge"),
      digits: [0, 1, 2, 3, 4, 5, 6, 7].map((i) => q(`dig-${i}`)),
      kpiBill: q("kpi-bill"),
      billVal: q("bill-val"),
      billSub: q("bill-sub"),
      kpi24h: q("kpi-24h"),
      u24Val: q("u24-val"),
      u24Sub: q("u24-sub"),
      footPower: q("foot-power"),
      footOcr: q("foot-ocr"),
    };

    const openMeter = () => this._fireMoreInfo(this._config.entities.meter_total);
    this._el.topRow.addEventListener("click", openMeter);
    this._el.hero.addEventListener("click", openMeter);

    this._el.badge.addEventListener("click", (e) => {
      e.stopPropagation();
      this._fireMoreInfo(this._badgeEntity || this._config.entities.flow_rate);
    });
    this._el.kpiBill.addEventListener("click", () =>
      this._fireMoreInfo(this._config.entities.bill_cost)
    );
    this._el.kpi24h.addEventListener("click", () =>
      this._fireMoreInfo(this._config.entities.usage_24h)
    );
    this._el.footPower.addEventListener("click", () => {
      const bat = this._num("battery_level");
      this._fireMoreInfo(
        bat !== null
          ? this._config.entities.battery_level
          : this._config.entities.battery_voltage
      );
    });
    this._el.footOcr.addEventListener("click", () =>
      this._fireMoreInfo(this._config.entities.ocr_status)
    );

    this._initialized = true;
  }

  _applyConfig() {
    if (!this._el) return;
    this._el.title.textContent = this._config.title || "Water Meter";
    const sub = this._config.subtitle ?? "Sensus 820";
    this._el.subtitle.textContent = sub;
    this._el.subtitle.style.display = sub ? "" : "none";

    const compact = Boolean(this._config.compact);
    this._el.card.classList.toggle("compact", compact);

    if (this._config.min_height) {
      const h = Math.max(170, Math.min(420, Number(this._config.min_height) || 224));
      this.style.setProperty("--aw-min-height", `${h}px`);
    } else {
      this.style.removeProperty("--aw-min-height");
    }

    this._syncTheme();
  }

  _syncTheme() {
    const mode = this._config.theme_mode || "auto";
    if (mode === "light" || mode === "dark") {
      this.setAttribute("theme-mode", mode);
      return;
    }
    const isDark =
      this._hass?.themes && typeof this._hass.themes.darkMode === "boolean"
        ? this._hass.themes.darkMode
        : window.matchMedia?.("(prefers-color-scheme: dark)").matches;
    this.setAttribute("theme-mode", isDark ? "dark" : "light");
  }

  _state(key) {
    const id = this._config.entities[key];
    return id && this._hass?.states ? this._hass.states[id] || null : null;
  }

  _num(key) {
    const s = this._state(key);
    if (!s || s.state === "unknown" || s.state === "unavailable") return null;
    const n = Number(s.state);
    return Number.isFinite(n) ? n : null;
  }

  _isOn(key) {
    return this._state(key)?.state === "on";
  }

  _signature() {
    if (!this._hass?.states) return "";
    const meter = this._state("meter_total");
    const meterAttrs = meter?.attributes || {};
    const ocr = this._state("ocr_status");
    const ocrAttrs = ocr?.attributes || {};
    const base = Object.keys(this._config.entities)
      .map((k) => `${k}:${this._state(k)?.state ?? ""}`)
      .join("|");
    return [
      base,
      meterAttrs.confidence ?? "",
      meterAttrs.last_seen ?? "",
      meterAttrs.last_updated ?? "",
      ocrAttrs.confidence ?? "",
      ocrAttrs.last_ocr_status ?? "",
    ].join("#");
  }

  _palette({ isStale, isLeak, isHighUsage }) {
    if (isStale) {
      return { rgb: "100, 116, 139", color: "#64748b", deep: "#334155", bright: "#94a3b8" };
    }
    if (isLeak) {
      return { rgb: "239, 68, 68", color: "#ef4444", deep: "#991b1b", bright: "#f87171" };
    }
    if (isHighUsage) {
      return { rgb: "245, 158, 11", color: "#f59e0b", deep: "#92400e", bright: "#fbbf24" };
    }
    return { rgb: "14, 165, 233", color: "#0ea5e9", deep: "#0369a1", bright: "#38bdf8" };
  }

  _formatRelativeTime(iso) {
    if (!iso) return "";
    const t = Date.parse(iso);
    if (!Number.isFinite(t)) return "";
    const diffSec = Math.max(0, Math.floor((Date.now() - t) / 1000));
    if (diffSec < 60) return "just now";
    const diffMin = Math.floor(diffSec / 60);
    if (diffMin < 60) return `${diffMin}m ago`;
    const diffHr = Math.floor(diffMin / 60);
    if (diffHr < 48) return `${diffHr}h ago`;
    return `${Math.floor(diffHr / 24)}d ago`;
  }

  _formatLiters(liters) {
    if (liters === null) return "-- L";
    if (liters >= 1000) return `${(liters / 1000).toFixed(2)} m³`;
    return `${Math.round(liters).toLocaleString()} L`;
  }

  _updateFreshness() {
    if (!this._el || !this._hass) return;
    const meterObj = this._state("meter_total");
    const ocrObj = this._state("ocr_status");
    const conf =
      ocrObj?.attributes?.confidence ||
      meterObj?.attributes?.confidence ||
      "";
    const lastTs =
      meterObj?.attributes?.last_seen ||
      meterObj?.attributes?.last_updated ||
      ocrObj?.attributes?.last_seen ||
      meterObj?.last_updated ||
      null;
    const rel = this._formatRelativeTime(lastTs);
    const isQuar = this._isOn("ocr_quarantined");

    if (isQuar) {
      this._el.footOcr.textContent = "";
      const strong = document.createElement("strong");
      strong.textContent = "OCR quarantined";
      this._el.footOcr.appendChild(strong);
      if (rel) this._el.footOcr.appendChild(document.createTextNode(` · ${rel}`));
      this._el.footOcr.className = "foot-item warn";
    } else {
      this._el.footOcr.textContent = "";
      if (conf) {
        this._el.footOcr.appendChild(document.createTextNode("OCR "));
        const strong = document.createElement("strong");
        strong.textContent = String(conf);
        this._el.footOcr.appendChild(strong);
      } else {
        this._el.footOcr.appendChild(document.createTextNode("OCR"));
      }
      if (rel) this._el.footOcr.appendChild(document.createTextNode(` · ${rel}`));
      this._el.footOcr.className = "foot-item";
    }
  }

  _update() {
    if (!this._el || !this._hass) return;

    const cur = this._config.currency || "PLN";
    const meterObj = this._state("meter_total");
    const readingM3 = this._num("meter_total");
    const usage24hL = this._num("usage_24h");
    const flowLph = this._num("flow_rate");
    const billCost = this._num("bill_cost");
    const billUsage = this._num("bill_usage");
    const cost24h = this._num("cost_24h");

    const battPct = this._num("battery_level");
    const battV =
      this._num("battery_voltage") ??
      (this._state("battery_level")?.attributes?.battery_voltage != null
        ? Number(this._state("battery_level").attributes.battery_voltage)
        : null);
    const powerMode = (
      this._state("power_mode")?.state ||
      this._state("battery_voltage")?.attributes?.power_mode ||
      this._state("battery_level")?.attributes?.power_mode ||
      "unknown"
    ).toLowerCase();

    const isLeak = this._isOn("leak_detected");
    const isHighUsage = this._isOn("high_usage_alert");
    const isOffline =
      this._isOn("sensor_offline") ||
      !meterObj ||
      meterObj.state === "unavailable";
    const isQuar = this._isOn("ocr_quarantined");
    const isBatLow = this._isOn("battery_low");
    const isFlowing = !isOffline && flowLph !== null && flowLph >= 1.0;

    // Color & wave speed physics
    const p = this._palette({
      isStale: isOffline,
      isLeak,
      isHighUsage,
    });
    this.style.setProperty("--aw-rgb", p.rgb);
    this.style.setProperty("--aw-bright", p.bright);
    this._el.stopF1.setAttribute("stop-color", p.color);
    this._el.stopF2.setAttribute("stop-color", p.color);
    this._el.stopF3.setAttribute("stop-color", p.deep);
    this._el.stopB1.setAttribute("stop-color", p.bright);
    this._el.stopB2.setAttribute("stop-color", p.deep);

    let frontSec = 9.5;
    let backSec = 14.5;
    let waveY = 136;
    if (isOffline) {
      frontSec = 18;
      backSec = 24;
      waveY = 152;
    } else if (isLeak) {
      frontSec = 2.1;
      backSec = 3.3;
      waveY = 104;
    } else if (isFlowing) {
      const intensity = Math.min(1, Math.log10(1 + flowLph) / 2.2);
      frontSec = Number((7.2 - intensity * 4.4).toFixed(2));
      backSec = Number((11.0 - intensity * 6.2).toFixed(2));
      waveY = Math.round(132 - intensity * 22);
    } else if (isHighUsage) {
      frontSec = 4.8;
      backSec = 7.4;
      waveY = 120;
    }

    this.style.setProperty("--aw-wave-front", `${frontSec}s`);
    this.style.setProperty("--aw-wave-back", `${backSec}s`);
    this.style.setProperty("--aw-wave-shimmer", `${(backSec * 1.35).toFixed(1)}s`);
    this._el.waveLayer.style.transform = `translateY(${waveY}px)`;

    this._el.card.classList.toggle("alert", !isOffline && (isLeak || isHighUsage));
    this._el.card.classList.toggle("leak", !isOffline && isLeak);
    this._el.card.classList.toggle("stale", isOffline);

    const dotState = isOffline
      ? "offline"
      : isLeak || isHighUsage
      ? "alert"
      : isFlowing
      ? "flowing"
      : "";
    this._el.dot.className = `dot ${dotState}`.trim();

    // Top-right dynamic status / flow pill (single source of truth for flow rate)
    let badgeText = "";
    let badgeTone = "";
    this._badgeEntity = this._config.entities.flow_rate;
    if (isOffline) {
      badgeText = "Offline";
      this._badgeEntity = this._config.entities.sensor_offline;
    } else if (isLeak) {
      badgeText =
        flowLph !== null ? `Leak · ${flowLph.toFixed(1)} L/h` : "Leak detected";
      badgeTone = "danger";
      this._badgeEntity = this._config.entities.leak_detected;
    } else if (isHighUsage) {
      badgeText = "High 24h usage";
      badgeTone = "warn";
      this._badgeEntity = this._config.entities.high_usage_alert;
    } else if (isQuar) {
      badgeText = "OCR check";
      badgeTone = "warn";
      this._badgeEntity = this._config.entities.ocr_status;
    } else if (isBatLow) {
      badgeText = "Low battery";
      badgeTone = "warn";
      this._badgeEntity = this._config.entities.battery_level;
    } else if (isFlowing) {
      badgeText = `${flowLph.toFixed(1)} L/h`;
      badgeTone = "flow";
    } else {
      badgeText = "Idle";
    }
    this._el.badge.textContent = badgeText;
    this._el.badge.className = `badge ${badgeTone} ${badgeText ? "" : "hidden"}`.trim();

    // Sensus 820 mechanical odometer
    if (readingM3 !== null && readingM3 >= 0) {
      const totalLiters = Math.max(0, Math.round(readingM3 * 1000));
      const intM3 = Math.floor(totalLiters / 1000);
      const fracL = totalLiters % 1000;
      const intStr = String(intM3).padStart(5, "0").slice(-5);
      const fracStr = String(fracL).padStart(3, "0");

      let nonZeroSeen = false;
      for (let i = 0; i < 5; i++) {
        const ch = intStr[i];
        if (ch !== "0" || i === 4) nonZeroSeen = true;
        this._el.digits[i].textContent = ch;
        this._el.digits[i].classList.toggle("leading", !nonZeroSeen);
      }
      for (let i = 0; i < 3; i++) {
        this._el.digits[5 + i].textContent = fracStr[i];
      }
    } else {
      this._el.digits.forEach((d) => {
        d.textContent = "-";
        d.classList.remove("leading");
      });
    }

    // KPI 1: Bill Since Last Payment
    this._el.billVal.textContent =
      billCost !== null ? `${billCost.toFixed(2)} ${cur}` : `-- ${cur}`;
    this._el.billSub.textContent =
      billUsage !== null ? `${billUsage.toFixed(2)} m³` : "-- m³";

    // KPI 2: Last 24h Usage & Cost
    this._el.u24Val.textContent = this._formatLiters(usage24hL);
    this._el.u24Sub.textContent =
      cost24h !== null ? `${cost24h.toFixed(2)} ${cur}` : `0.00 ${cur}`;

    // Footer: Power / Battery + OCR freshness
    if (powerMode.includes("usb") || (battPct === null && battV !== null)) {
      const vStr = battV !== null ? `${battV.toFixed(2)} V` : "";
      this._el.footPower.innerHTML = `<strong>USB 5V</strong>${vStr ? ` · ${vStr}` : ""}`;
      this._el.footPower.className = "foot-item";
    } else if (battPct !== null) {
      const vStr = battV !== null ? ` · ${battV.toFixed(2)} V` : "";
      this._el.footPower.innerHTML = `Battery <strong>${Math.round(battPct)}%</strong>${vStr}`;
      this._el.footPower.className = `foot-item ${isBatLow ? "warn" : ""}`.trim();
    } else {
      this._el.footPower.textContent = "Power --";
      this._el.footPower.className = "foot-item";
    }

    this._updateFreshness();
  }
}

/* ============================================================================
 * AquaTrack Last OCR Photo Card — Processed Meter Dial Preview + Lightbox
 * ============================================================================ */

const PHOTO_DEFAULT_ENTITIES = {
  photo: "image.aquatrack_last_ocr_photo",
  meter_total: "sensor.aquatrack_water_meter_total",
  last_cycle_usage: "sensor.aquatrack_last_cycle_usage",
  ocr_status: "sensor.aquatrack_ocr_status",
  ocr_quarantined: "binary_sensor.aquatrack_ocr_quarantined",
};

const PHOTO_STYLES = `
  :host {
    display: block;
    --awp-bg: rgba(16, 22, 33, 0.64);
    --awp-border: rgba(255, 255, 255, 0.13);
    --awp-highlight: rgba(255, 255, 255, 0.24);
    --awp-text: var(--primary-text-color, #f8fafc);
    --awp-muted: var(--secondary-text-color, rgba(226, 232, 240, 0.72));
    --awp-shadow: 0 12px 34px -10px rgba(0, 0, 0, 0.45);
    --awp-chip-bg: rgba(15, 23, 42, 0.42);
    --awp-chip-border: rgba(255, 255, 255, 0.12);
    --awp-chip-hover: rgba(15, 23, 42, 0.58);
    --awp-frame-bg: rgba(6, 10, 18, 0.88);
    --awp-accent: #38bdf8;
    --awp-accent-rgb: 14, 165, 233;
  }

  :host([theme-mode="light"]) {
    --awp-bg: rgba(255, 255, 255, 0.68);
    --awp-border: rgba(15, 23, 42, 0.10);
    --awp-highlight: rgba(255, 255, 255, 0.92);
    --awp-text: var(--primary-text-color, #0f172a);
    --awp-muted: var(--secondary-text-color, rgba(15, 23, 42, 0.62));
    --awp-shadow: 0 10px 28px -10px rgba(15, 23, 42, 0.16);
    --awp-chip-bg: rgba(241, 245, 249, 0.76);
    --awp-chip-border: rgba(15, 23, 42, 0.10);
    --awp-chip-hover: rgba(226, 232, 240, 0.92);
    --awp-frame-bg: rgba(15, 23, 42, 0.90);
    --awp-accent: #0284c7;
  }

  ha-card {
    display: block;
    position: relative;
    overflow: hidden;
    width: 100%;
    box-sizing: border-box;
    border-radius: var(--ha-card-border-radius, 22px);
    background:
      radial-gradient(
        110% 90% at 12% 50%,
        rgba(var(--awp-accent-rgb), 0.14) 0%,
        transparent 62%
      ),
      var(--awp-bg);
    backdrop-filter: blur(22px) saturate(150%);
    -webkit-backdrop-filter: blur(22px) saturate(150%);
    border: 1px solid var(--awp-border);
    box-shadow:
      inset 0 1px 0 0 var(--awp-highlight),
      var(--awp-shadow);
    color: var(--awp-text);
    font-family: var(--paper-font-body1_-_font-family, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif);
    user-select: none;
    -webkit-tap-highlight-color: transparent;
    transition: border-color 0.3s ease, box-shadow 0.3s ease;
  }

  ha-card:hover {
    border-color: rgba(var(--awp-accent-rgb), 0.36);
  }

  ha-card.quarantined {
    --awp-accent-rgb: 245, 158, 11;
    border-color: rgba(245, 158, 11, 0.52);
  }

  .wrap {
    padding: 14px;
    display: flex;
    align-items: stretch;
    gap: 14px;
    box-sizing: border-box;
  }

  .thumb-btn {
    position: relative;
    flex: 0 0 132px;
    width: 132px;
    height: 132px;
    padding: 0;
    margin: 0;
    border-radius: 16px;
    overflow: hidden;
    border: 1px solid var(--awp-chip-border);
    background: var(--awp-frame-bg);
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.12),
      0 6px 18px -6px rgba(0, 0, 0, 0.45);
    transition: border-color 0.2s ease, transform 0.18s ease;
  }

  ha-card.quarantined .thumb-btn {
    border-color: rgba(245, 158, 11, 0.65);
  }

  .thumb-btn:hover {
    border-color: rgba(var(--awp-accent-rgb), 0.58);
  }

  .thumb-btn:active {
    transform: scale(0.98);
  }

  .thumb-img {
    width: 100%;
    height: 100%;
    object-fit: contain;
    display: block;
    transition: transform 0.28s ease;
  }

  .thumb-btn:hover .thumb-img {
    transform: scale(1.03);
  }

  .thumb-img.hidden {
    display: none;
  }

  .thumb-placeholder {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 6px;
    padding: 10px;
    text-align: center;
    color: rgba(226, 232, 240, 0.62);
    font-size: 11px;
    font-weight: 550;
    line-height: 1.25;
  }

  .thumb-placeholder.hidden {
    display: none;
  }

  .thumb-placeholder svg {
    width: 24px;
    height: 24px;
    opacity: 0.72;
  }

  .zoom-pill {
    position: absolute;
    right: 7px;
    bottom: 7px;
    width: 26px;
    height: 26px;
    border-radius: 999px;
    background: rgba(15, 23, 42, 0.72);
    border: 1px solid rgba(255, 255, 255, 0.22);
    backdrop-filter: blur(8px);
    -webkit-backdrop-filter: blur(8px);
    color: #f8fafc;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    pointer-events: none;
    transition: background 0.2s ease;
  }

  .thumb-btn:hover .zoom-pill {
    background: rgba(14, 165, 233, 0.84);
  }

  .zoom-pill.hidden {
    display: none;
  }

  .details {
    flex: 1 1 auto;
    min-width: 0;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 8px;
  }

  .meta-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
  }

  .meta-box {
    padding: 7px 10px;
    border-radius: 12px;
    background: var(--awp-chip-bg);
    border: 1px solid var(--awp-chip-border);
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 0;
    cursor: pointer;
    transition: background 0.2s ease, border-color 0.2s ease;
  }

  .meta-box:hover {
    background: var(--awp-chip-hover);
    border-color: rgba(var(--awp-accent-rgb), 0.38);
  }

  .meta-label {
    font-size: 9.5px;
    font-weight: 650;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--awp-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .meta-value {
    font-size: 13px;
    font-weight: 680;
    color: var(--awp-text);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .dial-row {
    padding: 7px 10px;
    border-radius: 12px;
    background: var(--awp-chip-bg);
    border: 1px solid var(--awp-chip-border);
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    min-width: 0;
    cursor: pointer;
    transition: background 0.2s ease, border-color 0.2s ease;
  }

  .dial-row:hover {
    background: var(--awp-chip-hover);
    border-color: rgba(var(--awp-accent-rgb), 0.38);
  }

  .dial-chips {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 12px;
    font-weight: 680;
    font-variant-numeric: tabular-nums;
    color: var(--awp-text);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .dial-sep {
    color: var(--awp-muted);
    opacity: 0.6;
  }

  .dial-sub {
    color: var(--awp-muted);
    font-weight: 600;
  }

  .hint-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    font-size: 11px;
    font-weight: 550;
    color: var(--awp-muted);
    min-width: 0;
  }

  .hint-text {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .hint-row.warn {
    color: #fbbf24;
  }

  :host([theme-mode="light"]) .hint-row.warn {
    color: #b45309;
  }

  @media (max-width: 350px) {
    .wrap {
      flex-direction: column;
      align-items: center;
    }
    .thumb-btn {
      width: 100%;
      max-width: 210px;
      height: auto;
      aspect-ratio: 1 / 1;
      flex: none;
    }
    .details {
      width: 100%;
    }
  }
`;

const PHOTO_TEMPLATE = `
  <style>${PHOTO_STYLES}</style>
  <ha-card id="card">
    <div class="wrap">
      <button type="button" class="thumb-btn" id="thumb-btn" aria-label="Inspect processed OCR meter photo">
        <img class="thumb-img hidden" id="thumb-img" alt="Processed water meter photo used for last OCR reading" />
        <div class="thumb-placeholder" id="thumb-placeholder">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"></path>
            <circle cx="12" cy="13" r="4"></circle>
          </svg>
          <span id="placeholder-text">Waiting for photo</span>
        </div>
        <span class="zoom-pill hidden" id="zoom-pill" aria-hidden="true">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
            <polyline points="15 3 21 3 21 9"></polyline>
            <polyline points="9 21 3 21 3 15"></polyline>
            <line x1="21" y1="3" x2="14" y2="10"></line>
            <line x1="3" y1="21" x2="10" y2="14"></line>
          </svg>
        </span>
      </button>

      <div class="details">
        <div class="meta-grid">
          <div class="meta-box" id="box-captured" title="Tap for image details">
            <span class="meta-label">Captured</span>
            <span class="meta-value" id="val-captured">--</span>
          </div>
          <div class="meta-box" id="box-delta" title="Tap for last wake delta history">
            <span class="meta-label">Last Wake</span>
            <span class="meta-value" id="val-delta">-- L</span>
          </div>
        </div>

        <div class="dial-row" id="box-dials" title="Tap to inspect processed photo">
          <span class="meta-label" id="label-dials">Decoded Dials</span>
          <span class="dial-chips" id="val-dials">--</span>
        </div>

        <div class="hint-row" id="hint-row">
          <span class="hint-text" id="hint-text">Tap photo to inspect full size</span>
        </div>
      </div>
    </div>
  </ha-card>
`;

const LIGHTBOX_STYLES = `
  :host {
    all: initial;
  }

  .backdrop {
    position: fixed;
    inset: 0;
    z-index: 9999;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 16px;
    box-sizing: border-box;
    background: rgba(2, 6, 23, 0.84);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    color: #f8fafc;
    animation: lb-fade 0.16s ease-out;
  }

  @keyframes lb-fade {
    from { opacity: 0; }
    to   { opacity: 1; }
  }

  .dialog {
    width: 100%;
    max-width: 680px;
    max-height: 92vh;
    display: flex;
    flex-direction: column;
    border-radius: 22px;
    overflow: hidden;
    background: rgba(15, 23, 42, 0.92);
    border: 1px solid rgba(255, 255, 255, 0.16);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.20),
      0 24px 64px -16px rgba(0, 0, 0, 0.72);
  }

  .bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 12px 16px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.10);
  }

  .bar-title {
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 1px;
  }

  .bar-title strong {
    font-size: 14px;
    font-weight: 680;
    color: #f8fafc;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .bar-title span {
    font-size: 11.5px;
    color: rgba(203, 213, 225, 0.76);
    font-variant-numeric: tabular-nums;
  }

  .bar-actions {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    flex-shrink: 0;
  }

  .btn {
    appearance: none;
    border: 1px solid rgba(255, 255, 255, 0.16);
    background: rgba(30, 41, 59, 0.85);
    color: #f8fafc;
    border-radius: 999px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 620;
    cursor: pointer;
    font-family: inherit;
    transition: background 0.18s ease, border-color 0.18s ease;
  }

  .btn:hover {
    background: rgba(51, 65, 85, 0.95);
    border-color: rgba(56, 189, 248, 0.55);
  }

  .btn.active {
    background: rgba(14, 165, 233, 0.28);
    border-color: rgba(56, 189, 248, 0.65);
    color: #bae6fd;
  }

  .btn.close {
    width: 30px;
    height: 30px;
    padding: 0;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-size: 17px;
    line-height: 1;
  }

  .stage {
    position: relative;
    flex: 1 1 auto;
    overflow: auto;
    background: #060a12;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 12px;
    min-height: 240px;
  }

  .stage.zoomed {
    align-items: flex-start;
    justify-content: flex-start;
  }

  .stage img {
    display: block;
    max-width: 100%;
    max-height: min(64vh, 560px);
    width: auto;
    height: auto;
    object-fit: contain;
    border-radius: 12px;
    cursor: zoom-in;
    transition: max-width 0.18s ease, max-height 0.18s ease;
  }

  .stage.zoomed img {
    max-width: none;
    max-height: none;
    width: 175%;
    cursor: zoom-out;
    margin: auto;
  }

  .foot {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px 12px;
    padding: 11px 16px;
    border-top: 1px solid rgba(255, 255, 255, 0.10);
    font-size: 12px;
    color: rgba(203, 213, 225, 0.85);
    font-variant-numeric: tabular-nums;
  }

  .foot strong {
    color: #f8fafc;
    font-weight: 680;
  }

  .foot-pills {
    display: inline-flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
  }

  .foot-pill {
    padding: 3px 9px;
    border-radius: 999px;
    background: rgba(30, 41, 59, 0.72);
    border: 1px solid rgba(255, 255, 255, 0.11);
  }
`;

class AquaTrackOcrPhotoCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {
      title: "Processed OCR Photo",
      theme_mode: "auto",
      image_url: null,
      entities: { ...PHOTO_DEFAULT_ENTITIES },
    };
    this._hass = null;
    this._initialized = false;
    this._lastSig = null;
    this._currentSrc = "";
    this._imgLoaded = false;
    this._lightboxHost = null;
    this._onKeyDown = null;
  }

  static getStubConfig() {
    return {
      title: "Processed OCR Photo",
    };
  }

  setConfig(config) {
    this._config = {
      title: "Processed OCR Photo",
      theme_mode: "auto",
      image_url: null,
      ...config,
      entities: {
        ...PHOTO_DEFAULT_ENTITIES,
        ...(config && config.entities ? config.entities : {}),
      },
    };
    if (this._initialized) {
      this._syncTheme();
      this._lastSig = null;
      this._update();
    }
  }

  connectedCallback() {
    if (!this._initialized) this._build();
    this._syncTheme();
    this._update();
  }

  disconnectedCallback() {
    this._closeLightbox();
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._initialized) {
      this._build();
    }
    this._syncTheme();
    const sig = this._signature();
    if (sig !== this._lastSig) {
      this._lastSig = sig;
      this._update();
    }
  }

  getCardSize() {
    return 3;
  }

  getGridOptions() {
    return {
      columns: 12,
      min_columns: 6,
      rows: 3,
      min_rows: 2,
    };
  }

  _fireMoreInfo(entityId) {
    if (!entityId) return;
    this.dispatchEvent(
      new CustomEvent("hass-more-info", {
        bubbles: true,
        composed: true,
        detail: { entityId },
      })
    );
  }

  _syncTheme() {
    const mode = this._config.theme_mode || "auto";
    if (mode === "light" || mode === "dark") {
      this.setAttribute("theme-mode", mode);
      return;
    }
    const isDark =
      this._hass?.themes && typeof this._hass.themes.darkMode === "boolean"
        ? this._hass.themes.darkMode
        : window.matchMedia?.("(prefers-color-scheme: dark)").matches;
    this.setAttribute("theme-mode", isDark ? "dark" : "light");
  }

  _state(key) {
    const id = this._config.entities[key];
    return id && this._hass?.states ? this._hass.states[id] || null : null;
  }

  _num(key) {
    const s = this._state(key);
    if (!s || s.state === "unknown" || s.state === "unavailable") return null;
    const n = Number(s.state);
    return Number.isFinite(n) ? n : null;
  }

  _isOn(key) {
    return this._state(key)?.state === "on";
  }

  _resolveImageSrc() {
    if (this._config.image_url) {
      return String(this._config.image_url);
    }
    const photoObj = this._state("photo");
    if (!photoObj || photoObj.state === "unavailable" || photoObj.state === "unknown") {
      return "";
    }
    const rawPic = photoObj.attributes?.entity_picture;
    if (!rawPic) return "";
    let url = String(rawPic);
    if (!/^(data:|blob:)/i.test(url)) {
      const bust = encodeURIComponent(photoObj.state || photoObj.last_updated || "");
      if (bust) {
        url += `${url.includes("?") ? "&" : "?"}_v=${bust}`;
      }
      if (url.startsWith("/") && typeof this._hass?.hassUrl === "function") {
        url = this._hass.hassUrl(url);
      }
    }
    return url;
  }

  _signature() {
    if (!this._hass?.states) return "";
    const photo = this._state("photo");
    const meter = this._state("meter_total");
    const mAttrs = meter?.attributes || {};
    const ocr = this._state("ocr_status");
    const oAttrs = ocr?.attributes || {};
    return [
      this._config.image_url ?? "",
      photo?.state ?? "",
      photo?.attributes?.entity_picture ?? "",
      meter?.state ?? "",
      mAttrs.digital_m3 ?? "",
      mAttrs.pointer_01 ?? "",
      mAttrs.pointer_001 ?? "",
      mAttrs.pointer_0001 ?? "",
      mAttrs.last_seen ?? "",
      mAttrs.last_updated ?? "",
      this._state("last_cycle_usage")?.state ?? "",
      ocr?.state ?? "",
      oAttrs.last_ocr_status ?? "",
      oAttrs.last_seen ?? "",
      this._state("ocr_quarantined")?.state ?? "",
    ].join("|");
  }

  _formatTimestamp(iso) {
    if (!iso) return "--";
    const d = new Date(iso);
    if (!Number.isFinite(d.getTime())) return "--";
    try {
      return new Intl.DateTimeFormat(undefined, {
        day: "numeric",
        month: "short",
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
      }).format(d);
    } catch (_) {
      return d.toLocaleString();
    }
  }

  _formatDeltaLiters(liters) {
    if (liters === null) return "-- L";
    const rounded = Math.round(liters);
    const prefix = rounded > 0 ? "+" : "";
    if (rounded >= 1000) return `${prefix}${(liters / 1000).toFixed(2)} m³`;
    return `${prefix}${rounded.toLocaleString()} L`;
  }

  _getCaptureMeta() {
    const meterObj = this._state("meter_total");
    const ocrObj = this._state("ocr_status");
    const mAttrs = meterObj?.attributes || {};
    const lastTs =
      ocrObj?.attributes?.last_seen ||
      mAttrs.last_seen ||
      mAttrs.last_updated ||
      this._state("photo")?.state ||
      null;
    const readingM3 = this._num("meter_total");
    const deltaL = this._num("last_cycle_usage");

    let digital = mAttrs.digital_m3;
    let p01 = mAttrs.pointer_01;
    let p001 = mAttrs.pointer_001;
    let p0001 = mAttrs.pointer_0001;
    if (
      readingM3 !== null &&
      (digital == null || p01 == null || p001 == null)
    ) {
      const totalL = Math.max(0, Math.round(readingM3 * 1000));
      digital = Math.floor(totalL / 1000);
      p01 = Math.floor((totalL % 1000) / 100);
      p001 = Math.floor((totalL % 100) / 10);
      p0001 = totalL % 10;
    }

    return {
      lastTs,
      capturedText: this._formatTimestamp(lastTs),
      readingM3,
      deltaL,
      deltaText: this._formatDeltaLiters(deltaL),
      digital,
      p01,
      p001,
      p0001,
      isQuar: this._isOn("ocr_quarantined"),
      quarReason: ocrObj?.attributes?.last_ocr_status || mAttrs.last_ocr_status || "",
    };
  }

  _build() {
    this.shadowRoot.innerHTML = PHOTO_TEMPLATE;
    const q = (id) => this.shadowRoot.getElementById(id);
    this._el = {
      card: q("card"),
      thumbBtn: q("thumb-btn"),
      thumbImg: q("thumb-img"),
      placeholder: q("thumb-placeholder"),
      placeholderText: q("placeholder-text"),
      zoomPill: q("zoom-pill"),
      boxCaptured: q("box-captured"),
      valCaptured: q("val-captured"),
      boxDelta: q("box-delta"),
      valDelta: q("val-delta"),
      boxDials: q("box-dials"),
      labelDials: q("label-dials"),
      valDials: q("val-dials"),
      hintRow: q("hint-row"),
      hintText: q("hint-text"),
    };

    this._el.thumbImg.addEventListener("load", () => {
      this._imgLoaded = true;
      this._el.thumbImg.classList.remove("hidden");
      this._el.placeholder.classList.add("hidden");
      this._el.zoomPill.classList.remove("hidden");
    });

    this._el.thumbImg.addEventListener("error", () => {
      this._imgLoaded = false;
      this._el.thumbImg.classList.add("hidden");
      this._el.zoomPill.classList.add("hidden");
      this._el.placeholder.classList.remove("hidden");
      this._el.placeholderText.textContent = "Photo unavailable";
    });

    const openPreview = () => {
      if (this._currentSrc && this._imgLoaded) {
        this._openLightbox();
      } else {
        this._fireMoreInfo(this._config.entities.photo);
      }
    };

    this._el.thumbBtn.addEventListener("click", openPreview);
    this._el.boxDials.addEventListener("click", openPreview);
    this._el.boxCaptured.addEventListener("click", () =>
      this._fireMoreInfo(this._config.entities.photo)
    );
    this._el.boxDelta.addEventListener("click", () =>
      this._fireMoreInfo(this._config.entities.last_cycle_usage)
    );

    this._initialized = true;
  }

  _openLightbox() {
    this._closeLightbox();
    if (!this._currentSrc) return;

    const meta = this._getCaptureMeta();
    const host = document.createElement("div");
    host.setAttribute("data-aquatrack-lightbox", "true");
    const root = host.attachShadow({ mode: "open" });

    const style = document.createElement("style");
    style.textContent = LIGHTBOX_STYLES;
    root.appendChild(style);

    const backdrop = document.createElement("div");
    backdrop.className = "backdrop";

    const dialog = document.createElement("div");
    dialog.className = "dialog";
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    dialog.setAttribute("aria-label", this._config.title || "Processed OCR Photo");

    // Top bar
    const bar = document.createElement("div");
    bar.className = "bar";

    const titleWrap = document.createElement("div");
    titleWrap.className = "bar-title";
    const titleStrong = document.createElement("strong");
    titleStrong.textContent = this._config.title || "Processed OCR Photo";
    const titleSub = document.createElement("span");
    titleSub.textContent =
      meta.capturedText !== "--"
        ? `Captured ${meta.capturedText}`
        : "Pre-processed 1024×1024 dial image";
    titleWrap.appendChild(titleStrong);
    titleWrap.appendChild(titleSub);

    const actions = document.createElement("div");
    actions.className = "bar-actions";

    const zoomBtn = document.createElement("button");
    zoomBtn.type = "button";
    zoomBtn.className = "btn";
    zoomBtn.textContent = "Zoom 1.75×";

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "btn close";
    closeBtn.setAttribute("aria-label", "Close preview");
    closeBtn.textContent = "×";

    actions.appendChild(zoomBtn);
    actions.appendChild(closeBtn);
    bar.appendChild(titleWrap);
    bar.appendChild(actions);

    // Image stage
    const stage = document.createElement("div");
    stage.className = "stage";
    const fullImg = document.createElement("img");
    fullImg.src = this._currentSrc;
    fullImg.alt = "Full-size processed Sensus 820 meter photo used for OCR";
    stage.appendChild(fullImg);

    const toggleZoom = () => {
      const zoomed = stage.classList.toggle("zoomed");
      zoomBtn.classList.toggle("active", zoomed);
      zoomBtn.textContent = zoomed ? "Fit" : "Zoom 1.75×";
    };
    zoomBtn.addEventListener("click", toggleZoom);
    fullImg.addEventListener("click", toggleZoom);

    // Footer summary
    const foot = document.createElement("div");
    foot.className = "foot";

    const pills = document.createElement("div");
    pills.className = "foot-pills";

    if (meta.readingM3 !== null) {
      const pRead = document.createElement("span");
      pRead.className = "foot-pill";
      pRead.appendChild(document.createTextNode("Reading "));
      const s = document.createElement("strong");
      s.textContent = `${meta.readingM3.toFixed(3)} m³`;
      pRead.appendChild(s);
      pills.appendChild(pRead);
    }
    if (meta.digital != null && meta.p01 != null && meta.p001 != null) {
      const pDials = document.createElement("span");
      pDials.className = "foot-pill";
      const p0001Str = meta.p0001 != null ? ` · ×0.001: ${meta.p0001}` : "";
      pDials.textContent = `×0.1: ${meta.p01} · ×0.01: ${meta.p001}${p0001Str}`;
      pills.appendChild(pDials);
    }
    if (meta.deltaL !== null) {
      const pDelta = document.createElement("span");
      pDelta.className = "foot-pill";
      pDelta.textContent = `Wake ${meta.deltaText}`;
      pills.appendChild(pDelta);
    }

    foot.appendChild(pills);

    if (this._config.entities.photo) {
      const infoBtn = document.createElement("button");
      infoBtn.type = "button";
      infoBtn.className = "btn";
      infoBtn.textContent = "Entity Info";
      infoBtn.addEventListener("click", () => {
        this._closeLightbox();
        this._fireMoreInfo(this._config.entities.photo);
      });
      foot.appendChild(infoBtn);
    }

    dialog.appendChild(bar);
    dialog.appendChild(stage);
    dialog.appendChild(foot);
    backdrop.appendChild(dialog);
    root.appendChild(backdrop);

    closeBtn.addEventListener("click", () => this._closeLightbox());
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) this._closeLightbox();
    });

    this._onKeyDown = (e) => {
      if (e.key === "Escape") this._closeLightbox();
    };
    window.addEventListener("keydown", this._onKeyDown);

    document.body.appendChild(host);
    this._lightboxHost = host;
  }

  _closeLightbox() {
    if (this._onKeyDown) {
      window.removeEventListener("keydown", this._onKeyDown);
      this._onKeyDown = null;
    }
    if (this._lightboxHost) {
      this._lightboxHost.remove();
      this._lightboxHost = null;
    }
  }

  _update() {
    if (!this._el) return;

    const meta = this._getCaptureMeta();
    this._el.card.classList.toggle("quarantined", meta.isQuar);

    const src = this._resolveImageSrc();
    if (src !== this._currentSrc) {
      this._currentSrc = src;
      if (src) {
        if (!this._imgLoaded) {
          this._el.placeholderText.textContent = "Loading photo...";
        }
        this._el.thumbImg.src = src;
      } else {
        this._imgLoaded = false;
        this._el.thumbImg.removeAttribute("src");
        this._el.thumbImg.classList.add("hidden");
        this._el.zoomPill.classList.add("hidden");
        this._el.placeholder.classList.remove("hidden");
        this._el.placeholderText.textContent = "Waiting for photo";
      }
    }

    this._el.valCaptured.textContent = meta.capturedText;
    this._el.valDelta.textContent = meta.deltaText;

    this._el.valDials.textContent = "";
    if (meta.digital != null && meta.p01 != null && meta.p001 != null) {
      const m3Span = document.createElement("span");
      m3Span.textContent = `${meta.digital}`;
      const sep = document.createElement("span");
      sep.className = "dial-sep";
      sep.textContent = "·";
      const subSpan = document.createElement("span");
      subSpan.className = "dial-sub";
      const d3 = meta.p0001 != null ? ` ${meta.p0001}` : "";
      subSpan.textContent = `${meta.p01} ${meta.p001}${d3}`;
      this._el.valDials.appendChild(m3Span);
      this._el.valDials.appendChild(sep);
      this._el.valDials.appendChild(subSpan);
    } else {
      this._el.valDials.textContent = "--";
    }

    if (meta.isQuar) {
      const detail = String(meta.quarReason || "quarantined").replace(/^quarantined:\s*/i, "");
      if (this._el.labelDials) this._el.labelDials.textContent = "Last Accepted Dials";
      this._el.hintRow.className = "hint-row warn";
      this._el.hintText.textContent = `Check photo: ${detail}`;
    } else {
      if (this._el.labelDials) this._el.labelDials.textContent = "Decoded Dials";
      this._el.hintRow.className = "hint-row";
      this._el.hintText.textContent = src
        ? "Tap photo to inspect full size"
        : "Appears after next meter capture";
    }
  }
}

if (!customElements.get("aquatrack-water-card")) {
  customElements.define("aquatrack-water-card", AquaTrackWaterCard);
}

if (!customElements.get("aquatrack-ocr-photo-card")) {
  customElements.define("aquatrack-ocr-photo-card", AquaTrackOcrPhotoCard);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "aquatrack-water-card")) {
  window.customCards.push({
    type: "aquatrack-water-card",
    name: "AquaTrack Water Meter Card",
    description:
      "Minimal Liquid Glass animated Sensus 820 water meter card with flowing waves, mechanical odometer, and billing KPIs.",
    preview: true,
  });
}
if (!window.customCards.some((c) => c.type === "aquatrack-ocr-photo-card")) {
  window.customCards.push({
    type: "aquatrack-ocr-photo-card",
    name: "AquaTrack Last OCR Photo Card",
    description:
      "Liquid Glass preview of the processed Sensus 820 meter photo used for the latest OCR reading with full-size zoom lightbox.",
    preview: true,
  });
}

console.info(
  `%c AQUATRACK-WATER-CARD %c v${CARD_VERSION} `,
  "color: #0f172a; background: #38bdf8; font-weight: 700; border-radius: 4px 0 0 4px;",
  "color: #f1f5f9; background: #1e293b; font-weight: 600; border-radius: 0 4px 4px 0;"
);
})();
