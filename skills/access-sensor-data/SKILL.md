---
name: access-sensor-data
description: Get data out of the Sensor Logger app (iOS, Android, Apple Watch, Wear OS) and read it correctly. Use when the user has a Sensor Logger zip, CSV or JSON export; wants recordings off the phone (exported zip, the app's local File Server, Sensor Logger Backups); wants live data in their own server, app, dashboard or broker (HTTP Push, MQTT, Sensor Logger Stream); wants phone sensors live in a web page, game, demo or agent session (Sandbox); or wants to control the app with sensorlogger:// deep links.
---

# Accessing Sensor Logger data

The facts about the data live in the Sensor Logger docs: two folders up from this skill (`../../<FILE>.md`) when the whole repository is installed, otherwise at `https://github.com/tszheichoi/awesome-sensor-logger/blob/main/<FILE>.md`. Paths like `scripts/...` are relative to this skill's folder. Read the relevant doc before interpreting values. Where a doc and this skill disagree, the doc wins.

## Pick the route

| Route | What the user gets | How | Doc |
| --- | --- | --- | --- |
| Export | A zip (or CSV, JSON, SQLite) of a finished recording | In the app, export the recording and share it to the computer (AirDrop, Files, email, a cloud drive) | README.md |
| File Server | Finished recordings copied over the local network, no cloud | See "File Server" below | |
| Backups | Recordings the user uploaded to Sensor Logger Cloud | `python scripts/recordings.py backups`, then `download-backup <id>` | BACKUPS_API.md |
| Stream | Live data to Sensor Logger Cloud, no server to run; files afterwards | `python scripts/recordings.py streams`, then `download-stream <id>`; live API in the doc | PUSHING.md, STREAM_API.md |
| HTTP Push | Live data to the user's HTTP endpoint | `scripts/receiver_http.py` | PUSHING.md |
| MQTT | Live data to the user's broker | `scripts/subscriber_mqtt.py` | PUSHING.md |
| Sandbox | Live accelerometer, gyroscope, orientation, magnetometer and barometer (up to about 100 Hz) in the user's page or script over WebRTC; nothing is recorded | The host examples in the doc | SANDBOX.md |
| Study | Recordings from other people | The `run-a-study` skill | STUDY_API.md |

Deep links (DEEP_LINKS.md) start, stop and annotate recordings, import settings, open a Study or Join Study, and open the Add Custom Decoder prompt; they move no data.

Some features need a paid plan: check https://www.tszheichoi.com/sensor-logger-pricing-tiers before proposing a route.

## Workflow

1. **Get the data** by the route above.
   - Backups and Streams need `SENSOR_LOGGER_API_KEY` in the environment (from https://sensorlogger.app/backups, "API & Agents" tab). If it is missing, ask the user to set it in their shell.
   - HTTP Push and MQTT receivers write one folder per `sessionId` with one CSV per sensor. The phone needs the computer's LAN IP (never `localhost`) on the same Wi-Fi, or a public HTTPS URL or tunnel. Configure it in Settings > Data Streaming, then test with "Test Push" (or "Test Publish") and a short recording.
2. **Read `Metadata.csv` first** (README.md, "Accessing Recording Metadata"). `platform` and `standardisation` decide axis signs and units (CROSSPLATFORM.md, UNITS.md). Pushed data has no Metadata: ask the user which phone and whether Standardise is on.
3. **Load** with `load_recording()` from `scripts/recordings.py` (add this skill's `scripts` folder to `sys.path`, then `import recordings as sl`): columns by name, indexed by UTC time (`time_ns` keeps the raw nanoseconds), Bluetooth `_decoded` expanded. It needs pandas. Sensors are keyed by file name (`rec["Accelerometer"]`). Use `require_metadata=False` for a receiver's `<out>/<sessionId>` folder, where they are named as pushed (`rec["accelerometer"]`). `python scripts/recordings.py summary <zip>` gives a quick overview. The loader reads zips and CSV folders only; for JSON and SQLite exports, see the "JSON" and "SQLite" sections of README.md.
4. **Check before using it**: the real sample rate and gaps, empty files, and `rec.problems`. Then do what the user asked, stating units on every result and axis.

## File Server

The phone serves its recordings over the local network.

1. In the app, open File Server from the Recordings screen and tap Start Local Server. The computer must be on the same network, or on the phone's hotspot (guest and office networks often block devices from reaching each other).
2. The app shows a link. Ask the user for it; it changes each time the server starts.
3. Open the link: the page lists the recordings, and its Command Line tab has ready-made `wget` and `curl` commands for downloading everything, one recording as a zip, or one file. Load each downloaded recording folder on its own.
4. The server stops as soon as the app goes to the background, so the user keeps the File Server screen open until the download finishes.

## Traps

- Read columns by name, never by position.
- Decide conventions from `platform` **and** `standardisation`. On Android, `standardisation=true` changes nothing (CROSSPLATFORM.md). Before app 1.63, Apple Watch and AirPods data was only partly standardised (see the tables in CROSSPLATFORM.md). Compare `appVersion` part by part: 1.9 is older than 1.63.
- `time` is UTC epoch nanoseconds, above 2^53. Parse it as int64 or a big integer, not float.
- Sampling is irregular and differs per sensor and phone. Measure it (SAMPLING.md); resample before combining sensors.
- A CSV's header is fixed by its first row; a 0-byte CSV means the sensor was on but sent nothing.
- HTTP Push sends `Authorization` exactly as typed: the user types `Bearer <token>` if the server expects that.
- "Test Push" sends a normal message whose `payload` holds one sample with `name: "test"`. MQTT "Test Publish" sends only that bare sample, with no `payload` or `sessionId`.
- A failed HTTP batch is not retried. Answer 200 fast and process afterwards.
- `messageId` is not reset between recordings, and HTTP and MQTT each have their own `sessionId`. Group by `sessionId`, sort by sample `time`.
- An MQTT topic with `${userId}` only resolves in a Study; outside one nothing is published.

## Other docs

COORDINATES.md, ORIENTATION.md, MICROPHONE.md, VIDEO.md, DEPTH.md, FUSEDLOCATION.md. Decoded Bluetooth columns come from the decoders in https://github.com/tszheichoi/sensor-ble.

## Safety

- Never ask the user to paste a key into the chat, and never print it.
- Downloading is read-only. Deleting a backup or Stream, or resetting a Stream link, can't be undone: only on explicit request, after confirming.
- Location is personal data, and pushed data can include it. Don't print raw coordinates unless asked, and don't expose a receiver publicly without checking the auth header.
