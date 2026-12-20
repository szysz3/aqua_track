# Home Assistant Integration

Drop-in Home Assistant package, utility meters, alert automations, custom Lovelace cards, and a dedicated Water dashboard tab for AquaTrack.

![AquaTrack Home Assistant Water dashboard](../docs/images/ha-dashboard.jpg)

## Files

| File | Purpose |
| :--- | :--- |
| [configuration.yaml](configuration.yaml) | Home Assistant package (`/config/packages/aquatrack.yaml`): REST sensors, `image.aquatrack_last_ocr_photo`, daily & manual-reset bill utility meters, cost templates, bill-reset script, and alert automations |
| [www/aquatrack-water-card.js](www/aquatrack-water-card.js) | Zero-dependency Web Component bundle (`/config/www/aquatrack-water-card.js`) providing `custom:aquatrack-water-card` and `custom:aquatrack-ocr-photo-card` (with zoom lightbox and dark/light theme support) |
| [dashboards/aquatrack-water-tab.yaml](dashboards/aquatrack-water-tab.yaml) | 2-column **Water** Sections view (meter card, leak/safety badges, processed OCR photo, daily & bill usage/cost tiles, 30-day consumption bar chart) |
| [lovelace_widget.yaml](lovelace_widget.yaml) | Minimal card snippet for embedding on an overview tab |
| [preview/aquatrack-water-card-preview.html](preview/aquatrack-water-card-preview.html) | Standalone browser preview harness for both custom cards with mock `hass` state |

## 1. Install the Package

1. Enable packages in `/config/configuration.yaml`:
   ```yaml
   homeassistant:
     packages: !include_dir_named packages
   ```
2. Copy [configuration.yaml](configuration.yaml) to `/config/packages/aquatrack.yaml`.
3. Add backend URLs to `/config/secrets.yaml`:
   ```yaml
   aquatrack_status_url: "http://<DOCKER_HOST_IP>:<PORT>/api/ha/status"
   aquatrack_calibration_url: "http://<DOCKER_HOST_IP>:<PORT>/api/meter/calibration"
   ```
4. Customize `/config/packages/aquatrack.yaml`:
   - Replace `notify.your_phone` in `aquatrack_water_alerts` with your notify entity (or `action: notify.mobile_app_<device>` without `target:`).
   - Adjust the example currency (`PLN`) and default tariff (`7.18 PLN/m³`, managed under **Settings → Devices & Services → Helpers**) to match your utility.
   - If `AQUATRACK_API_KEY` is enabled on the backend, uncomment the `X-API-Key` header under `rest_command.aquatrack_set_baseline` and add `aquatrack_api_key` to `secrets.yaml`.
5. Run **Developer Tools → YAML → Check configuration** and restart Home Assistant.

### Exposed Entities

- **Meter and flow**: `sensor.aquatrack_water_meter_total` (`m³`, `total_increasing`, availability guarded on `reading_m3 > 0`), `sensor.aquatrack_water_usage_24h` (`L`), `sensor.aquatrack_last_cycle_usage` (`L`), `sensor.aquatrack_water_flow_rate` (`L/h`)
- **Last OCR photo**: `image.aquatrack_last_ocr_photo` (derived from `aquatrack_status_url` → `/api/meter/latest-processed?t=<last_seen>`, proxied by HA; defaults to `verify_ssl: false` for plain LAN HTTP — set `true` behind trusted TLS)
- **Billing**: `sensor.aquatrack_water_bill_usage` (`m³`), `sensor.aquatrack_water_bill_cost`, `sensor.aquatrack_water_daily_usage` / `_cost`, `sensor.aquatrack_water_24h_cost`, `input_number.aquatrack_water_tariff` (seeded once via `input_boolean.aquatrack_defaults_initialized` so edits persist across restarts), `script.aquatrack_mark_bill_paid`
- **Manual baseline**: `input_number.aquatrack_manual_baseline` + `rest_command.aquatrack_set_baseline`
- **Hardware and OCR**: `sensor.aquatrack_battery_level` (`%`), `sensor.aquatrack_battery_voltage` (`V`), `sensor.aquatrack_power_mode`, `sensor.aquatrack_ocr_status` *(Note: `/api/ha/status` also returns `temperature_c` and `freeze_warning` if you want to add optional garage temperature sensors.)*
- **Alerts**: `binary_sensor.aquatrack_leak_detected`, `binary_sensor.aquatrack_high_usage_alert`, `binary_sensor.aquatrack_sensor_offline`, `binary_sensor.aquatrack_ocr_quarantined`, `binary_sensor.aquatrack_battery_low`, `binary_sensor.aquatrack_reader_health`

## 2. Install Custom Cards and Water Tab

1. Copy [www/aquatrack-water-card.js](www/aquatrack-water-card.js) to `/config/www/aquatrack-water-card.js`.
2. In **Settings → Dashboards → (⋮) Resources**, add `/local/aquatrack-water-card.js?v=3` as a **JavaScript Module**.
3. Open your dashboard → **Edit Dashboard → (⋮) Raw configuration editor**, paste the `path: water` view from [dashboards/aquatrack-water-tab.yaml](dashboards/aquatrack-water-tab.yaml) under `views:`, update `currency` if needed, and save.

Both cards support `theme_mode` (`auto`, `dark`, `light`). `custom:aquatrack-ocr-photo-card` also supports an optional `image_url` override, a `1.75×` zoom lightbox, and switches its label from **Decoded Dials** to **Last Accepted Dials** while `binary_sensor.aquatrack_ocr_quarantined` is `on`. To evaluate both cards without Home Assistant, open [preview/aquatrack-water-card-preview.html](preview/aquatrack-water-card-preview.html) directly in a browser.

## 3. Energy Dashboard

Under **Settings → Dashboards → Energy → Water Consumption → Add Water Source**:
- **Water consumption**: `sensor.aquatrack_water_meter_total`
- **Flow rate (optional)**: `sensor.aquatrack_water_flow_rate`
- **Cost**: Track price with `input_number.aquatrack_water_tariff` (or a static rate)
