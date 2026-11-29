# Stream API

[Sensor Logger Stream](PUSHING.md#sensor-logger-stream) streams your recordings to Sensor Logger Cloud as you record. This API lets your scripts, notebooks or agents watch a Stream live and download its files. It also works for Streams of Study participants if you, as the investigator, have configured the Study to use Stream.

## Authentication

- **API Key:** from the *API & Agents* tab at [sensorlogger.app/backups](https://sensorlogger.app/backups), the same key as for backups. It can do everything, for all your Streams. Send it as `Authorization: <key>` or `Authorization: Bearer <key>`.
- **View Key:** the part after `#` in a Stream link, `https://sensorlogger.app/streams/<sessionId>#<viewKey>`. It can view that one Stream and download its files. Send it as the `key=<viewKey>` query parameter.
- **Study Secret Code:** it can do everything for the Streams of that Study's participants, see [Study Streams](#study-streams). Send it as `x-study-code: <secretCode>`, plus `studyId=<studyId>`.

## Concepts

- **Files:** every hour from the start of the recording, and when it ends, the data is packaged as a zip in the standard Sensor Logger format, one CSV per sensor plus `Metadata.csv`, named `<recording>_part001.zip`, `_part002.zip`, ... Each is ready about 10 minutes after its hour ends; the last one as soon as the recording ends.
- **Status:** `active`, `idle` after 5 minutes without data, or `ended`. An ended Stream has an `endReason`: `stopped`, `quota` when cloud storage filled up, or `expired` when it was never stopped in the app.
- **Live Data:** recent samples while a Stream is `active`, and one average per second for the whole Stream, see [Live Data](#live-data). About a day after the Stream goes quiet, only the files remain.

## Endpoints

Base URL: `https://sensorlogger.app/api`. Times are epoch milliseconds unless stated. A Stream you can't access returns `404`.

| Request | Returns |
| --- | --- |
| `GET /stream/list` | `{ "sessions": [...] }`: your 500 most recent Streams, newest first |
| `GET /stream/session?sessionId=<id>` | One Stream, plus `live` access, see [Live Data](#live-data) |
| `GET /stream/file?sessionId=<id>&index=<n>` | The zip with that `index`. Take `index` from `slices`: an hour with no data has no file, so numbers can skip |
| `GET /stream/link?sessionId=<id>` | `{ "viewUrl" }`, the Stream's private link |
| `POST /stream/rotate?sessionId=<id>` | A new `viewKey` and `viewUrl`. The old link stops working. Can't be undone |
| `DELETE /stream/session?sessionId=<id>` | Deletes the Stream and its files, not the recording on the phone. Can't be undone |

`session` and `file` also accept `&key=<viewKey>` instead of the API key.

A Stream looks like this:

```json
{
  "sessionId": "XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX",
  "name": "2026-09-26_11-59-46",
  "meta": { "device name": "iPhone 15", "sensors": "Accelerometer|Gyroscope", "…": "…" },
  "status": "ended",
  "endReason": "stopped",
  "startedAt": 1790423986518,
  "lastDataAt": 1790424026572,
  "endedAt": 1790424036983,
  "sampleCount": 10677,
  "slices": [
    { "index": 0, "fileName": "2026-09-26_11-59-46_part001.zip", "sizeInBytes": 90521, "samples": 10677 }
  ]
}
```

`meta` holds the recording's `Metadata.csv` columns, and `slices` are the files. Some units depend on `meta.platform` and `meta.standardisation`, see [Units](UNITS.md) and [Cross-Platform](CROSSPLATFORM.md).

### Study Streams

When a Study's configuration turns on Stream, the investigator can reach every participant's Stream with the Study's secret code:

- `GET /stream/study?studyId=<studyId>`: the Study's Streams, each with a `participant` field, the same ID as in the [Study API](STUDY_API.md).
- The endpoints above, except `list`, accept the code too, with `&studyId=<studyId>` added.

```sh
curl -H "x-study-code: <secretCode>" "https://sensorlogger.app/api/stream/study?studyId=<studyId>"
```

## Live Data

`GET /stream/session` returns where to read live data:

```json
{
  "session": { "sessionId": "…", "status": "active", "slices": [ … ] },
  "live": { "url": "https://wonder.sensorlogger.app/v1/sessions/XXXXXXXX-…", "token": "…", "expiresAt": 1790427668 }
}
```

`live` is `null` when live data isn't available. Otherwise, call the endpoints below on `live.url` with `Authorization: Bearer <token>`. The token lasts 1 hour, and `expiresAt` is in epoch **seconds**. On `401`, get the session again. `404` means live data has expired, so use the files, or on `/summary` that the sensor name is unknown.

### `GET {live.url}/latest?since=<epoch ms>&max=<rows>`

Recent samples newer than `since`, per sensor. `max` is rows per sensor, default 500, up to 5000; beyond it rows are thinned evenly. `sensors` is empty while the Stream is idle or ended.

```json
{
  "now": 1790424126562,
  "state": "active",
  "sensors": {
    "accelerometer": {
      "fields": ["z", "y", "x"],
      "rows": [[1790424121144, 0.98, 0.69, 0.07], [1790424121154, 0.97, 0.70, 0.08]]
    }
  }
}
```

Each row is `[epoch ms, ...values in fields order]`.

To follow a Stream live, poll about once a second with `max=5000`. Sensors arrive a few seconds apart, so set `since` to about 15 seconds before the newest sample you've seen and drop rows you already have, per sensor. Stop when `state` is `ended`, and use the files for full resolution.

### `GET {live.url}/summary?sensor=<name>&since=<epoch s>&max=<rows>`

One average per second for one sensor over the whole Stream. Row times are epoch **seconds**. `max` is rows, default 2000, up to 20000; beyond it rows are thinned evenly. Sensor names are as in `/latest` and can contain spaces, like `heart rate`, so URL-encode them.

```json
{ "fields": ["z", "y", "x"], "rows": [[1790423986, 0.61, -0.12, 0.05], [1790423987, 0.64, -0.10, 0.04]] }
```
