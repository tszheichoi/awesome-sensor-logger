---
name: run-a-study
description: Plan and run a data-collection study with the Sensor Logger app, where participants record phone or watch sensor data that is delivered to the investigator. Use when the user wants to collect sensor data from other people, set up or manage a Sensor Logger Study, write questionnaires for participants, download Study recordings with the Study API, or build a Study webhook that processes uploads and replies to participants.
---

# Running a Sensor Logger Study

The facts live in the Sensor Logger docs: two folders up from this skill (`../../<FILE>.md`) when the whole repository is installed, otherwise at `https://github.com/tszheichoi/awesome-sensor-logger/blob/main/<FILE>.md`. Paths like `scripts/...` are relative to this skill's folder. The scripts import `recordings.py` from the `access-sensor-data` skill: install both skills, or copy that file next to them. Where a doc and this skill disagree, the doc wins. Study sizes and some features depend on the plan: check https://www.tszheichoi.com/sensor-logger-pricing-tiers before proposing a setup.

## How a Study works

- A Study collects recordings from other Sensor Logger users under one configuration set by the investigator. It is created in the app, from the Studies screen: Create / Join > I am an Investigator > Create a Study.
- The app's configuration at that moment becomes the Study's configuration: sensors, sampling rates, Rules, file format and naming, Stream, HTTP Push and MQTT. Creating a Study also joins the investigator to it.
- Delivery is Sensor Logger Cloud, Bring Your Own Bucket or Manual (STUDY_DATA_DELIVERY.md). Delivery, storage location and webhook mode can't be changed after creation.
- The size is S (3), M (10), L (100) or XL (2000) participants, including the investigator. The duration is 1, 7, 14 or 30 days, and can be extended before it ends. An ended Study can only be reactivated.
- Participants join with the Study ID or a link. Their own settings are saved and the Study's configuration is applied; settings stay locked while the Study is active on their device, and are put back when they leave or pause it.
- A person can be in at most 30 Studies. Join Study answers can't be edited; leaving and joining again replaces them.
- Uploads are refused once the Study has ended, or when the investigator's cloud storage is full. Recordings stay in the Study after a participant leaves.
- Participants appear under a pseudonymous ID that is different in every Study, and the investigator's own recordings as `Study Owner`. To link recordings to other data, ask for a participant code in a Join Study question.
- With Sensor Logger Cloud, a Study, its recordings and its Streams are kept until 90 days after the Study ends.

## Workflow

1. **Design the protocol** with the user: what is measured, which sensors and rates, how long and how often people record, and what to ask (QUESTIONNAIRE.md). Recommend Standardise Units & Frames so iOS and Android data match (CROSSPLATFORM.md).
2. **Set up the investigator's own phone first** and make a test recording.
3. **Create the Study in the app**, choosing size, duration, delivery, questionnaire, reminders and webhook (STUDY_DATA_DELIVERY.md).
4. **Invite** with `https://sensorlogger.app/link/study/<studyId>` or a QR code of it.
5. **Monitor and download** with `python scripts/study_pull.py <studyId> [out_dir]` (STUDY_API.md). It needs the Study's secret code in `SENSOR_LOGGER_STUDY_CODE` (Study page > Data tab > Generate New Code).
6. **Optionally automate** with a webhook that is notified per upload and replies with Markdown or PDF: `scripts/webhook_receiver.py` (STUDY_WEBHOOKS.md).
7. **Load the recordings** with the `access-sensor-data` skill.

## Traps

- Never retry a failed Study API request in a loop.
- Send the secret code without spaces (STUDY_API.md).
- Study Streams take the code in `x-study-code`, not `Authorization` (STREAM_API.md, "Study Streams").
- Webhook replies take the raw code in `Authorization`, with no `Bearer` (STUDY_WEBHOOKS.md).

## Safety and ethics

- Never ask the user to paste the secret code into the chat, and never print it. Anyone with it can download every recording.
- Deleting a Study recording can't be undone: only on explicit request, after confirming.
- The webhook notification carries the secret code: only use an HTTPS endpoint the investigator controls.
- Remind the user about consent and their institution's ethics requirements; a Signature question can record consent.
