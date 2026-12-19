SETUP_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>AquaTrack — Meter Setup & Live Status</title>
  <style>
    :root {
      --bg: #0f172a;
      --panel: #1e293b;
      --border: #334155;
      --text: #f8fafc;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --ok: #4ade80;
      --err: #f87171;
    }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      margin: 0;
      padding: 24px;
    }
    h1, h2, h3 { margin-top: 0; }
    .grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 20px;
      max-width: 1280px;
      margin: 0 auto;
    }
    @media (max-width: 960px) {
      .grid { grid-template-columns: 1fr; }
    }
    .card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 20px;
    }
    .stat-row {
      display: flex;
      justify-content: space-between;
      gap: 12px;
      padding: 8px 0;
      border-bottom: 1px solid var(--border);
    }
    label {
      display: block;
      font-size: 13px;
      color: var(--muted);
      margin-top: 10px;
    }
    input[type="number"], input[type="text"], input[type="password"] {
      width: 100%;
      box-sizing: border-box;
      padding: 8px 10px;
      margin-top: 4px;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: #0b1120;
      color: var(--text);
    }
    .inline-check {
      display: flex;
      align-items: center;
      gap: 8px;
      margin-top: 10px;
      font-size: 13px;
      color: var(--muted);
      cursor: pointer;
    }
    .toolbar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 10px;
      margin-bottom: 8px;
    }
    .param-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 10px;
    }
    @media (max-width: 640px) {
      .param-grid { grid-template-columns: 1fr; }
    }
    button {
      margin-top: 14px;
      background: var(--accent);
      color: #0f172a;
      border: none;
      padding: 9px 15px;
      border-radius: 8px;
      font-weight: 600;
      cursor: pointer;
    }
    button.secondary {
      margin-top: 0;
      background: #334155;
      color: var(--text);
      padding: 6px 12px;
      font-size: 13px;
    }
    img {
      max-width: 100%;
      border-radius: 8px;
      border: 1px solid var(--border);
      margin-top: 10px;
    }
    .msg { margin-top: 10px; font-size: 14px; color: var(--ok); }
    .msg.err { color: var(--err); }
  </style>
</head>
<body>
  <div class="grid">
    <div class="card">
      <h2>Home Assistant Live Telemetry</h2>
      <div id="telemetry">Loading...</div>
      <div id="auth_box" style="display:none; margin-top:14px;">
        <label>Backend API Key (required for saving changes)</label>
        <input type="password" id="api_key" placeholder="AQUATRACK_API_KEY" />
      </div>
      <h3 style="margin-top:20px;">Set Manual Baseline Reading</h3>
      <label>Verified Meter Reading (m³)</label>
      <input type="number" step="0.001" min="0" id="manual_reading" placeholder="e.g. 1334.138" />
      <label class="inline-check">
        <input type="checkbox" id="force_baseline" />
        Allow lowering baseline / 0.0 m³ override (use with caution in HA Energy Dashboard)
      </label>
      <button onclick="saveManualReading()">Save Manual Baseline</button>
      <div id="manual_msg" class="msg"></div>
    </div>

    <div class="card">
      <div class="toolbar">
        <h2 style="margin:0;">Latest Camera Previews</h2>
        <div style="display:flex; align-items:center; gap:10px;">
          <label class="inline-check" style="margin:0;">
            <input type="checkbox" id="auto_refresh" checked onchange="toggleAutoRefresh()" />
            Live Focus Refresh (3s)
          </label>
          <button class="secondary" onclick="refreshImages()">Refresh Now</button>
        </div>
      </div>
      <h3 style="margin:10px 0 0;">Pre-Processed Image Sent to Hybrid CV + Vision LLM</h3>
      <img id="processed_img" src="" alt="No pre-processed image generated yet" />
      <h3 style="margin-top:16px;">Raw Camera Photo</h3>
      <img id="raw_img" src="" alt="No raw photo captured yet" />
    </div>

    <div class="card" style="grid-column: 1 / -1;">
      <h2>Single-Photo Pre-Processing, Thresholds & Anti-Glare NeoPixels</h2>
      <p style="color:var(--muted);font-size:13px;">
        Adjust orientation (0–359° in 1° steps so the m³ roller reads horizontally left-to-right), outer margin trim (0.0 to 0.35), thresholds, and which of the 16 NeoPixels (0-15) illuminate during capture.
      </p>
      <div id="calib_form"></div>
      <button onclick="saveCalibration()">Save Settings & Refresh Preview</button>
      <div id="calib_msg" class="msg"></div>
    </div>
  </div>

  <script>
    let refreshTimer = null;

    function escapeHtml(val) {
      return String(val ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
    }

    function setMessage(id, text, isError = false) {
      const el = document.getElementById(id);
      el.textContent = text;
      el.className = isError ? 'msg err' : 'msg';
    }

    function authHeaders() {
      const headers = {'Content-Type': 'application/json'};
      const keyEl = document.getElementById('api_key');
      if (keyEl && keyEl.value.trim()) {
        headers['X-API-Key'] = keyEl.value.trim();
      }
      return headers;
    }

    function refreshImages() {
      const bust = Date.now();
      document.getElementById('processed_img').src = '/api/meter/latest-processed?t=' + bust;
      document.getElementById('raw_img').src = '/api/meter/latest-photo?t=' + bust;
    }

    async function refreshTelemetry() {
      const [statusRes, healthRes, quarRes] = await Promise.all([
        fetch('/api/ha/status', {cache: 'no-store'}),
        fetch('/health', {cache: 'no-store'}),
        fetch('/api/meter/quarantined', {cache: 'no-store'})
      ]);
      if (!statusRes.ok || !healthRes.ok || !quarRes.ok) {
        throw new Error(`HTTP ${statusRes.status}/${healthRes.status}/${quarRes.status}`);
      }
      const status = await statusRes.json();
      const health = await healthRes.json();
      const quar = await quarRes.json();

      document.getElementById('auth_box').style.display = health.auth_enabled ? 'block' : 'none';

      const readingText = status.reading_m3 !== null && status.reading_m3 !== undefined
        ? `${escapeHtml(status.reading_m3)} m³ (${escapeHtml(status.reading_liters)} L)`
        : 'Uninitialized (waiting for first reading)';
      const tempText = status.temperature_c !== null && status.temperature_c !== undefined
        ? `${escapeHtml(status.temperature_c)} °C${status.freeze_warning ? ' ⚠️ FREEZE RISK' : ''}`
        : 'N/A';
      const llmText = `${escapeHtml(health.llm_model ?? '-')} @ ${escapeHtml(health.llm_endpoint_host || 'n/a')} (${health.has_api_key ? 'key set' : 'MISSING KEY'})`;
      let quarLink = '0';
      if (quar.count > 0) {
        const previewLinks = (quar.files || []).slice(0, 2).map(name =>
          `<a href="/api/meter/quarantined/${encodeURIComponent(name)}" style="color:var(--accent);margin-left:8px;" target="_blank">${escapeHtml(name)}</a>`
        ).join('');
        quarLink = `<a href="/api/meter/quarantined" style="color:var(--accent);" target="_blank">${escapeHtml(quar.count)} file(s)</a>${previewLinks}`;
      }

      document.getElementById('telemetry').innerHTML = `
        <div class="stat-row"><span>Reading (m³)</span><strong>${readingText}</strong></div>
        <div class="stat-row"><span>Components</span><span>Digital: ${escapeHtml(status.digital_m3 ?? '-')} | x0.1: ${escapeHtml(status.pointer_01 ?? '-')} | x0.01: ${escapeHtml(status.pointer_001 ?? '-')} | x0.001: ${escapeHtml(status.pointer_0001 ?? '-')}</span></div>
        <div class="stat-row"><span>24h Usage</span><span>${escapeHtml(status.delta_24h_m3)} m³ (${escapeHtml(status.delta_24h_liters)} L)</span></div>
        <div class="stat-row"><span>Est. Flow Rate</span><span>${escapeHtml(status.flow_rate_lph)} L/h</span></div>
        <div class="stat-row"><span>Battery (${escapeHtml(status.power_mode ?? 'unknown')})</span><span>${escapeHtml(status.battery_percent ?? 'N/A')}% (${escapeHtml(status.battery_voltage ?? 'N/A')} V)</span></div>
        <div class="stat-row"><span>Garage Pipe Temp</span><span>${tempText}</span></div>
        <div class="stat-row"><span>OCR / Sensor Health</span><span>OCR: ${escapeHtml(status.last_ocr_status ?? 'ok')} | Confidence: ${escapeHtml(status.confidence ?? 'n/a')} | Stale: ${escapeHtml(status.sensor_stale)}</span></div>
        <div class="stat-row"><span>Vision LLM</span><span>${llmText}</span></div>
        <div class="stat-row"><span>Quarantined Snapshots</span><span>${quarLink}</span></div>
        <div class="stat-row"><span>Leak / Alert</span><span>Leak: ${escapeHtml(status.leak_detected)} | Daily Alert: ${escapeHtml(status.alert_threshold_exceeded)}</span></div>
        <div class="stat-row"><span>Last Reading / Seen</span><span>${escapeHtml(status.last_updated ?? 'Never')} (seen: ${escapeHtml(status.last_seen ?? 'Never')})</span></div>
      `;
    }

    async function loadCalibrationForm() {
      const calibRes = await fetch('/api/meter/calibration', {cache: 'no-store'});
      const c = await calibRes.json();
      document.getElementById('calib_form').innerHTML = `
        <div class="param-grid">
          <div><label>Rotate Clockwise (0–359°)</label><input type="number" step="1" min="-360" max="360" id="rotate_deg" value="${escapeHtml(c.rotate_deg)}" /></div>
          <div><label>Outer Margin Trim (0.0-0.35)</label><input type="number" step="0.02" id="center_crop_margin" value="${escapeHtml(c.center_crop_margin)}" /></div>
          <div><label>Max Image Size (px)</label><input type="number" step="128" id="target_max_dim" value="${escapeHtml(c.target_max_dim)}" /></div>
          <div><label>Daily Alert (m³)</label><input type="number" step="0.1" id="daily_threshold_m3" value="${escapeHtml(c.daily_threshold_m3)}" /></div>
          <div><label>Continuous Leak (L/h)</label><input type="number" step="0.5" id="continuous_leak_lph" value="${escapeHtml(c.continuous_leak_lph)}" /></div>
          <div><label>Max Plausible Flow (m³/h)</label><input type="number" step="0.5" id="max_flow_m3h" value="${escapeHtml(c.max_flow_m3h ?? 2.0)}" /></div>
          <div><label>Wake Interval (min)</label><input type="number" step="15" id="wake_interval_minutes" value="${escapeHtml(c.wake_interval_minutes)}" /></div>
          <div><label>Active NeoPixels (0-15)</label><input type="text" id="active_led_indices" value="${escapeHtml((c.active_led_indices || []).join(','))}" /></div>
          <div><label>LED Brightness (0-1)</label><input type="number" step="0.02" id="led_brightness" value="${escapeHtml(c.led_brightness)}" /></div>
          <div><label>LED Color RGB (r,g,b)</label><input type="text" id="led_color_rgb" value="${escapeHtml((c.led_color_rgb || [255, 200, 160]).join(','))}" /></div>
          <div><label>Camera EV Bias (-2.5..2.0)</label><input type="number" step="0.1" id="exposure_ev" value="${escapeHtml(c.exposure_ev ?? -0.4)}" /></div>
        </div>
      `;
    }

    async function extractError(res) {
      try {
        const body = await res.json();
        if (typeof body.detail === 'string') return body.detail;
        if (Array.isArray(body.detail)) {
          return body.detail.map(e => `${(e.loc || []).join('.')}: ${e.msg}`).join('; ');
        }
        return JSON.stringify(body);
      } catch (_) {
        return `HTTP ${res.status}`;
      }
    }

    async function saveCalibration() {
      const leds = document.getElementById('active_led_indices').value
        .split(',')
        .map(s => parseInt(s.trim(), 10))
        .filter(n => !isNaN(n));
      const ledColor = document.getElementById('led_color_rgb').value
        .split(',')
        .map(s => parseInt(s.trim(), 10))
        .filter(n => !isNaN(n));

      const payload = {
        rotate_deg: parseInt(document.getElementById('rotate_deg').value, 10),
        center_crop_margin: parseFloat(document.getElementById('center_crop_margin').value),
        target_max_dim: parseInt(document.getElementById('target_max_dim').value, 10),
        daily_threshold_m3: parseFloat(document.getElementById('daily_threshold_m3').value),
        continuous_leak_lph: parseFloat(document.getElementById('continuous_leak_lph').value),
        max_flow_m3h: parseFloat(document.getElementById('max_flow_m3h').value),
        active_led_indices: leds,
        led_brightness: parseFloat(document.getElementById('led_brightness').value),
        led_color_rgb: ledColor,
        exposure_ev: parseFloat(document.getElementById('exposure_ev').value),
        wake_interval_minutes: parseInt(document.getElementById('wake_interval_minutes').value, 10)
      };

      try {
        const res = await fetch('/api/meter/calibration', {
          method: 'POST',
          headers: authHeaders(),
          body: JSON.stringify(payload)
        });
        if (res.ok) {
          setMessage('calib_msg', 'Saved! Refreshing pre-processed preview...');
          refreshImages();
          await Promise.all([refreshTelemetry(), loadCalibrationForm()]);
        } else {
          setMessage('calib_msg', 'Save failed: ' + await extractError(res), true);
        }
      } catch (err) {
        setMessage('calib_msg', 'Network error saving calibration: ' + (err.message || err), true);
      }
    }

    async function saveManualReading() {
      const val = parseFloat(document.getElementById('manual_reading').value);
      if (isNaN(val)) {
        setMessage('manual_msg', 'Enter a valid numeric reading (m³).', true);
        return;
      }
      const force = document.getElementById('force_baseline').checked;
      try {
        const res = await fetch('/api/meter/calibration', {
          method: 'POST',
          headers: authHeaders(),
          body: JSON.stringify({ baseline_m3: val, force_baseline: force })
        });
        if (res.ok) {
          setMessage('manual_msg', 'Baseline reading recorded!');
          document.getElementById('force_baseline').checked = false;
          await refreshTelemetry();
        } else {
          setMessage('manual_msg', 'Save failed: ' + await extractError(res), true);
        }
      } catch (err) {
        setMessage('manual_msg', 'Network error saving baseline: ' + (err.message || err), true);
      }
    }

    function toggleAutoRefresh() {
      if (refreshTimer) {
        clearInterval(refreshTimer);
        refreshTimer = null;
      }
      if (document.getElementById('auto_refresh').checked) {
        refreshTimer = setInterval(() => {
          if (document.hidden) return;
          refreshImages();
          refreshTelemetry().catch(() => {});
        }, 3000);
      }
    }

    refreshImages();
    Promise.all([refreshTelemetry(), loadCalibrationForm()]).catch(err => {
      document.getElementById('telemetry').innerHTML =
        `<div class="msg err">Failed to load backend telemetry: ${escapeHtml(err.message || err)}</div>`;
    });
    toggleAutoRefresh();
  </script>
</body>
</html>
"""
