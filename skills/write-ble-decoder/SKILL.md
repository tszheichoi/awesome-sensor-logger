---
name: write-ble-decoder
description: Write, test and install a custom Bluetooth Low Energy (BLE) decoder for the Sensor Logger app, so it records readings from a BLE sensor (thermometers, tags, BTHome devices, heart rate or IMU sensors) as decoded columns. Use when the user wants Sensor Logger to support or decode a Bluetooth device, has raw manufacturerData or serviceData hex from a Sensor Logger recording, or is debugging why a custom decoder isn't matching.
---

# Writing a Sensor Logger BLE decoder

The rules live in the sensor-ble README, section "Loading a Custom Decoder into Sensor Logger": `https://raw.githubusercontent.com/tszheichoi/sensor-ble/main/README.md`. Read it first. Where it and this skill disagree, the README wins. Real decoders to learn from are in that repo's `devices/` folder. Paths like `scripts/...` and `templates/...` are relative to this skill's folder.

## Workflow

1. **Identify the device's data**: `manufacturerData` and `serviceData` hex from a Sensor Logger recording with the device selected (UNITS.md, "Bluetooth"), its `name` and `serviceUUIDs` from `BluetoothMetadata.csv`, and the device's protocol documentation. Collect at least two real payloads with known readings to use as tests.
2. **Choose the kind**: advertisement (`advertisementDecode`) if the device broadcasts its readings, connected (`notify`, `start`, `stop`) if it only sends after connecting.
3. **Choose the matching key** (README, "Order matters").
4. **Write the file** from `templates/advertisement-decoder.js` or `connected-decoder.js`, with a `tests` export of the real payloads.
5. **Check it** with `node scripts/check_decoder.mjs <file>`. It loads the file, runs the tests, and with `--manufacturer-data`, `--service-uuids`, `--service-data` or `--name` (values as in the recording's CSV) shows which decoder the app would pick and what it decodes.
6. **Host and load it** (README, "Steps"), then check the live preview and record briefly.

## Traps

- `manufacturer` is the first 2 bytes as lowercase hex, i.e. the company ID byte-swapped (Ruuvi 0x0499 is `"9904"`).
- `name` is a substring match, not a filter: a decoder with both `manufacturer` and `name` matches on `manufacturer` alone.
- Before finishing, re-read the README's rules on matching order, lowercase `decoderName` and output keys. The checker does not test the app's sandbox rules.

## Safety

Decoder code runs inside the user's app. Only load decoders from sources the user trusts, and never write code that tries to get around the sandbox.
