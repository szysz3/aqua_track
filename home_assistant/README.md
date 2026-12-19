# Home Assistant Integration, Billing & Liquid Glass Dashboard

This folder contains everything needed to integrate **AquaTrack** (`Sensus 820`) into Home Assistant with:
- **REST telemetry & processed OCR photo** (water reading, 24h & last-cycle usage, flow rate, battery/voltage/power mode, OCR confidence & quarantine status, plus `image.aquatrack_last_ocr_photo` proxied directly from the backend)
- **Streamlined water billing** (`utility_meter` for daily usage/cost and manual-reset billing cycle since last payment; example default **`7.18 PLN/m³` gross** tariff managed in **Settings → Devices & Services → Helpers**, plus a one-tap **Reset Bill** action)
- **Mobile leak & reader health notifications** (continuous leak, leak cleared, high 24h usage, low battery, offline reader, OCR quarantined)
- **Minimal Liquid Glass cards** (`custom:aquatrack-water-card` + `custom:aquatrack-ocr-photo-card` bundled in one zero-dependency module with automatic dark/light theme support)
- **Dedicated Water dashboard tab** (`dashboards/aquatrack-water-tab.yaml`)

---

## Files

| File | Purpose |
| :--- | :--- |
| [configuration.yaml](configuration.yaml) | Complete drop-in Home Assistant package (`/config/packages/aquatrack.yaml`): REST sensors, `image.aquatrack_last_ocr_photo`, daily & bi-monthly bill utility meters, cost templates, bill-reset script, and alert automations |
| [www/aquatrack-water-card.js](www/aquatrack-water-card.js) | Zero-dependency Liquid Glass Lovelace bundle (`/config/www/aquatrack-water-card.js`): `custom:aquatrack-water-card` + `custom:aquatrack-ocr-photo-card` (with full-size zoom lightbox) |
| [dashboards/aquatrack-water-tab.yaml](dashboards/aquatrack-water-tab.yaml) | Clean 2-column **Water** Sections view (hero meter card, inline Leak & Safety badges, processed OCR photo preview, daily & bi-monthly bill usage/cost tiles, 30-day consumption bar chart) |
| [lovelace_widget.yaml](lovelace_widget.yaml) | Minimal card snippet for embedding on your Home overview tab |
| [preview/aquatrack-water-card-preview.html](preview/aquatrack-water-card-preview.html) | Interactive standalone browser preview for both hero & OCR photo cards (dark/light, presets, live odometer/dial pointers/flow/bill sliders, zoom lightbox) |

---

## 1. Install the Home Assistant Package

1. In `/config/configuration.yaml`, ensure packages are enabled:
   ```yaml
   homeassistant:
     packages: !include_dir_named packages
   ```
2. Copy [configuration.yaml](configuration.yaml) to `/config/packages/aquatrack.yaml`.
3. Add your AquaTrack backend URLs to `/config/secrets.yaml`:
   ```yaml
   aquatrack_status_url: "http://<DOCKER_HOST_IP>:<PORT>/api/ha/status"
   aquatrack_calibration_url: "http://<DOCKER_HOST_IP>:<PORT>/api/meter/calibration"
   ```
4. In `/config/packages/aquatrack.yaml`, replace `notify.your_phone` in `aquatrack_water_alerts` with your Home Assistant notify entity (or switch to `action: notify.mobile_app_<your_device>` without `target:`), and adjust the default `7.18 PLN/m³` tariff/currency if needed.
5. Validate via **Developer Tools → YAML → Check configuration**, then **restart Home Assistant**.

### Exposed Entities
- **Meter & Flow**: `sensor.aquatrack_water_meter_total` (`m³`, `total_increasing`), `sensor.aquatrack_water_usage_24h` (`L`), `sensor.aquatrack_last_cycle_usage` (`L`), `sensor.aquatrack_water_flow_rate` (`L/h`, `volume_flow_rate`)
- **Last OCR Photo**: `image.aquatrack_last_ocr_photo` (trigger-based template image automatically derived from `aquatrack_status_url` → `/api/meter/latest-processed?t=<last_seen>`, proxied by Home Assistant for HTTPS & mobile app access; defaults to `verify_ssl: false` for LAN HTTP/self-signed certs—flip to `true` behind trusted TLS)
- **Billing & Cost (PLN gross)**: `sensor.aquatrack_water_bill_cost` (bi-monthly / since last payment), `sensor.aquatrack_water_bill_usage` (`m³`), `sensor.aquatrack_water_daily_cost` / `_usage`, `sensor.aquatrack_water_24h_cost`, `input_number.aquatrack_water_tariff` (`7.18 PLN/m³` seeded once via `input_boolean.aquatrack_defaults_initialized` so even `0.00` edits persist across restarts; managed under **Settings → Devices & Services → Helpers**)
- **Manual Baseline Command**: `input_number.aquatrack_manual_baseline` + `rest_command.aquatrack_set_baseline` (backend rejects `0.0` or lowering unless `force_baseline: true`; uncomment the `X-API-Key` header if `AQUATRACK_API_KEY` is enabled)
- **Hardware & OCR**: `sensor.aquatrack_battery_level` (`%`), `sensor.aquatrack_battery_voltage` (`V`), `sensor.aquatrack_power_mode`, `sensor.aquatrack_ocr_status`
- **Alerts**: `binary_sensor.aquatrack_leak_detected`, `binary_sensor.aquatrack_high_usage_alert`, `binary_sensor.aquatrack_sensor_offline`, `binary_sensor.aquatrack_ocr_quarantined`, `binary_sensor.aquatrack_battery_low`, `binary_sensor.aquatrack_reader_health`
- **Billing Script**: `script.aquatrack_mark_bill_paid` (resets `sensor.aquatrack_water_bill_usage` to `0 m³` via `utility_meter.calibrate`)

---

## 2. Install the Animated Liquid Glass Cards & Water Tab

1. Copy [www/aquatrack-water-card.js](www/aquatrack-water-card.js) to `/config/www/aquatrack-water-card.js`.
2. In Home Assistant go to **Settings → Dashboards → (⋮) Resources**:
   - Add (or update) **URL**: `/local/aquatrack-water-card.js?v=3` (**JavaScript Module**) so browsers pick up the new version without stale cache.
3. Open your dashboard → **Edit Dashboard → (⋮) Raw configuration editor**, paste/replace the `path: water` view from [dashboards/aquatrack-water-tab.yaml](dashboards/aquatrack-water-tab.yaml) under `views:`, and save.

Both cards accept `theme_mode` (`auto`, `dark`, `light`); `custom:aquatrack-ocr-photo-card` also accepts an optional `image_url` override, provides a `1.75×` zoom lightbox, and switches its label from **Decoded Dials** to **Last Accepted Dials** when an OCR reading is quarantined.

---

## 3. Add to Home Assistant Energy / Water Dashboard

Go to **Settings → Dashboards → Energy → Water Consumption → Add Water Source**:
- **Water consumption**: `sensor.aquatrack_water_meter_total`
- **Flow rate (optional)**: `sensor.aquatrack_water_flow_rate`
- **Cost**: Use entity tracking price → `input_number.aquatrack_water_tariff` (or static `7.18 PLN/m³`)
