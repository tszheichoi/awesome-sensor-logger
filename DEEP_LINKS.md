# Deep Links

Sensor Logger supports deep links via the `sensorlogger://` URL scheme. These work with iOS Shortcuts, Android Tasker, NFC tags, and any app that can open a URL.

Links also work as web links: replace `sensorlogger://` with `https://sensorlogger.app/link/`, for example `https://sensorlogger.app/link/annotate/pothole`. Web links are clickable in places that don't accept custom schemes, such as emails and chat apps.

## Recording

| URL | Description |
|-----|-------------|
| `sensorlogger://start` | Start recording. No-op if already recording. |
| `sensorlogger://stop` | Stop recording. No-op if not recording. |
| `sensorlogger://boot` | Toggle recording (start if stopped, stop if started). |

All three navigate to the Logger screen.

## Annotations

| URL | Description |
|-----|-------------|
| `sensorlogger://annotate/pothole` | Record an annotation with text "pothole". |

A recording must already be in progress. If not, an alert is shown. If no text is provided (`sensorlogger://annotate`), the annotation prompt opens so you can type one. The annotation is timestamped when the link was opened.

**Notes:**
- Commas in annotation text are automatically stripped to ensure CSV export compatibility.
- Spaces and special characters in the path must be URL-encoded — for example, `speed bump` should be `sensorlogger://annotate/speed%20bump`. When in doubt, stick to simple alphanumeric text (e.g. `pothole`, `station_1`) to avoid encoding issues.

Because annotations don't require looking at the phone screen, they pair well with hands-free triggers. See the [Automation](#automation) section below for how to set up Siri, Action Button, Back Tap, NFC tags, widgets, Tasker and more. For example:
- Stick NFC tags along a route, each written with a different `annotate/...` URL — tap as you pass each one
- Assign `sensorlogger://annotate/pothole` to Siri and say "Hey Siri, pothole" while driving
- Add a Shortcuts widget with buttons for "Bus", "Train", "Walk" — each opening a different annotation URL

## Configuration

| URL | Description |
|-----|-------------|
| `sensorlogger://config/{code}` | Import a configuration (sensors, settings, rules). |

From Version 1.58 and onwards, to get the config code: Settings > Export, Share & Restore > **Copy Deep Link**. This copies a ready-to-use `sensorlogger://config/...` URL.

Sensor Logger will ask you to confirm before importing, as the existing configuration (including settings, selected sensors, rules, streaming configuration and more) will all be overridden.

You can chain config + start to programmatically change settings and begin recording:
1. Open `sensorlogger://config/{code}` to apply settings
2. Open `sensorlogger://start` to begin recording

## Studies

| URL | Description |
|-----|-------------|
| `sensorlogger://study/{studyId}` | Navigate to a specific study. |
| `sensorlogger://joinstudy` | Open the Join Study screen. |

## Custom BLE Decoders

| URL | Description |
|-----|-------------|
| `sensorlogger://decoder/{url}` | Open the Add Custom Decoder prompt with `{url}` pre-filled. |

`{url}` is the raw URL of a [custom decoder file](https://github.com/tszheichoi/sensor-ble/blob/main/README.md#loading-a-custom-decoder-into-sensor-logger). For security reasons, nothing is added until you explicitly tap **OK**.

URL-encode the address with `encodeURIComponent(url)` in JavaScript or `urllib.parse.quote(url, safe="")` in Python, for example:

```python
from urllib.parse import quote

decoder_url = "https://example.com/my-decoder.js"
deep_link = f"sensorlogger://decoder/{quote(decoder_url, safe='')}"
```

## Automation

Any app or system feature that can open a URL can trigger Sensor Logger deep links. Below are platform-specific ways to integrate.

### iOS Shortcuts

1. Open the **Shortcuts** app
2. Create a new shortcut > Add Action > **Open URLs**
3. Set the URL to any `sensorlogger://` link (e.g. `sensorlogger://start`)

Once created, a Shortcut can be triggered from many places:

| Trigger | How to set up |
|---------|---------------|
| Siri voice command | Shortcut settings > "Add to Siri" — assign a custom phrase like "Start logging" or "Mark pothole". |
| Action Button | Settings > Action Button > Shortcut (iPhone 15 Pro and later). |
| Back Tap | Settings > Accessibility > Touch > Back Tap > choose Double or Triple Tap > select your Shortcut. |
| Home screen icon | Long-press the Shortcuts app > tap your shortcut > "Add to Home Screen". |
| Lock screen widget | Add a Shortcuts widget to the lock screen (iOS 16+). |
| Control Centre | Settings > Control Centre > add a Shortcuts toggle (iOS 18+). |
| NFC tag | Automations > Create Personal Automation > NFC > scan a tag > add "Open URL" action. Tap your phone to the tag to trigger — no confirmation needed. |
| Location-based | Automations > Arrive/Leave a location > "Open URL". Automatically start recording when you arrive at a trailhead or lab. |
| Time of day | Automations > Time of Day > "Open URL". Start a daily commute recording at 8am. |
| CarPlay / Bluetooth connect | Automations > CarPlay or Bluetooth > "Open URL". Start recording when your phone connects to your car. |
| Apple Watch | The Shortcuts app syncs to Apple Watch — run deep links from your wrist. |
| Focus mode | Automations > When Focus turns on > "Open URL". Start recording when Driving Focus activates. |

You can chain multiple URLs in a single Shortcut to configure and start in one tap:
1. Open URLs: `sensorlogger://config/{code}`
2. Wait 1 second
3. Open URLs: `sensorlogger://start`

### Android

The same `sensorlogger://` links work on Android via any automation app or system feature that can open a URL.

| App / Feature | How to set up |
|---------------|---------------|
| Tasker | Task > Net > Browse URL > enter the `sensorlogger://` URL. Trigger from profiles (location, time, Bluetooth, sensor state, etc.), widgets, or Quick Settings tiles. |
| Bixby Routines (Samsung) | Create Routine > add condition (e.g. Bluetooth connected) > add action "Open app or URL". |
| MacroDroid | Add Action > Open Website > enter URL. Trigger from geofence, NFC, shake, widget, notification, and more. |
| Google Assistant Routines | Add action > "Open URL" (availability varies by region). Say "Hey Google, start logging". |
| Home screen shortcut | Most automation apps (Tasker, MacroDroid) let you place a single-tap shortcut/widget on the home screen. |
| Quick Settings tile | Tasker and MacroDroid can add custom Quick Settings tiles that open a URL — accessible from the notification shade without unlocking. |
| NFC tag | Use NFC Tools or Tasker to write a URL to a tag. Tap to trigger. |
| Wear OS | Tasker tasks can be triggered from a Wear OS watch face or complication. |

### Multi-step Workflows

Combine deep links for more powerful automations:

- **Drive logging**: CarPlay/Bluetooth connect → `config` (enable GPS + accelerometer) → `start` → on disconnect → `stop`
- **Lab experiment**: NFC tag at each station → `annotate/station_1`, `annotate/station_2`, etc.
- **Transportation study**: Shortcuts widget with buttons for "Bus", "Train", "Walk", "Car" — each opens `annotate/bus`, etc.
- **Daily routine**: Time-of-day automation at 8am → `start`, at 6pm → `stop`

### Remote & Hardware Triggers (Arduino, Microcontrollers, Scripts)

Deep links (`sensorlogger://start`, `sensorlogger://stop`, `sensorlogger://boot`, `sensorlogger://config/{code}`) navigate the app to the foreground and are designed for on-device automation (iOS Shortcuts, Action Button, Back Tap, NFC tags, Android Tasker). Due to mobile OS background restrictions, deep links cannot reliably start a new recording silently while the phone is locked or in the background.

If you want to control or annotate a session wirelessly from external hardware (such as an Arduino, ESP32, or Raspberry Pi over Wi-Fi) or a remote server:
1. Start the recording session on the phone beforehand.
2. Configure **MQTT Subscription** and **Rules Driven by MQTT** (see [PUSHING.md](PUSHING.md#rules-driven-by-mqtt)) so messages published by your microcontroller or script pause/resume logging, record templated annotations, or trigger alerts in real time.
