// Load a Sensor Logger custom decoder file and run its tests.
//
//   node check_decoder.mjs my_decoder.js
//   node check_decoder.mjs my_decoder.js --manufacturer-data 99040512fc... --service-uuids fcd2 --name "ACME"
//   node check_decoder.mjs my_decoder.js --service-data "fcd2:4002c4"
//
// With a device's advertisement (values as in the recording's Bluetooth CSV), it also
// shows which decoder the app would pick, built-ins included. Node 18+, no dependencies.
// Exits 1 if the file is malformed or a test fails. It does not check the app's sandbox rules.

import { readFileSync } from "node:fs";
import { isDeepStrictEqual } from "node:util";

// Matching keys of the app's built-in decoders, in the order the app tries them.
const BUILT_INS = [
  { decoderName: "ruuvi", manufacturer: "9904" },
  { decoderName: "musev3", name: "muse_v3" },
  { decoderName: "bthome", serviceUUID: "fcd2" },
  { decoderName: "mopeka", manufacturer: "5900", serviceUUID: "fee5" },
  { decoderName: "cscs", serviceUUID: "1816" },
  { decoderName: "hrs", serviceUUID: "180d" },
  { decoderName: "cps", serviceUUID: "1818" },
  { decoderName: "rscs", serviceUUID: "1814" },
  { decoderName: "witmotion", name: "WT9" },
  { decoderName: "xiaomi_atc", name: "ATC", serviceUUID: "181a" },
  { decoderName: "mikrotik", manufacturer: "4f09" },
  { decoderName: "qingping", serviceUUID: "fdcd" },
];

function parse(code) {
  const transformed = code
    .replace(/^\s*export\s+default\s+/gm, "module.exports.default = ")
    .replace(/^\s*export\s+const\s+/gm, "const ")
    .replace(/^\s*export\s+let\s+/gm, "let ")
    .replace(/^\s*export\s+var\s+/gm, "var ")
    .replace(/^\s*export\s+function\s+/gm, "function ")
    .replace(/^\s*export\s+class\s+/gm, "class ");
  const isBundle = /^\s*export\s+(?:const|let|var)\s+decoders\b/m.test(code);
  const capture =
    `;if (typeof decoder !== "undefined" && !module.exports.decoder) { module.exports.decoder = decoder; }` +
    (isBundle ? `\n;if (typeof decoders !== "undefined" && !module.exports.decoders) { module.exports.decoders = decoders; }` : "") +
    // Not done by the app: lets this checker find the tests.
    `\n;if (typeof tests !== "undefined") { module.exports.__tests = tests; }`;
  const body = isBundle ? `{\n${transformed}\n${capture}\n}` : `${transformed}\n${capture}`;
  const evaluator = new Function("module", "exports", `"use strict";\n${body}`);
  const mod = { exports: {} };
  evaluator(mod, mod.exports);
  const exp = mod.exports;
  return {
    decoder: exp.decoder || exp.default || (exp.decoderName ? exp : null),
    decoders: exp.decoders,
    tests: exp.__tests,
  };
}

function shapeError(d) {
  if (!d || typeof d !== "object") return "Decoder must be an object.";
  if (typeof d.decoderName !== "string" || !d.decoderName.trim()) {
    return "decoder.decoderName must be a non-empty string.";
  }
  const adv = typeof d.advertisementDecode === "function";
  const gatt = typeof d.start === "function" && Array.isArray(d.notify);
  if (!adv && !gatt) {
    return "Decoder must define either an 'advertisementDecode' function or both 'start' function and 'notify' array.";
  }
  return null;
}

function validate(code) {
  let exp;
  try {
    exp = parse(code);
  } catch (e) {
    return { error: e.message };
  }
  let list;
  if (exp.decoders !== undefined) {
    if (!Array.isArray(exp.decoders) || exp.decoders.length === 0) {
      return { error: "'decoders' must be a non-empty array." };
    }
    if (exp.decoder && !exp.decoders.includes(exp.decoder)) {
      return { error: "Found both 'decoder' and 'decoders'. Add 'decoder' to the 'decoders' array or rename it." };
    }
    list = exp.decoders;
  } else if (exp.decoder) {
    list = [exp.decoder];
  } else {
    return { error: "No exported object named 'decoder' or 'decoders' found." };
  }
  const errors = [];
  const seen = new Set();
  list.forEach((d, i) => {
    const err = shapeError(d);
    const label = exp.decoders !== undefined ? `decoders[${i}]: ` : "";
    if (err) return errors.push(label + err);
    if (seen.has(d.decoderName)) errors.push(`${label}decoderName "${d.decoderName}" is used more than once in this file.`);
    seen.add(d.decoderName);
  });
  if (errors.length) return { error: errors.join("\n") };
  return { decoders: list, tests: exp.tests };
}

function normalizeUUID(uuid) {
  if (!uuid) return "";
  const c = uuid.replace(/-/g, "").toLowerCase();
  if (c.length === 32 && c.startsWith("0000") && c.endsWith("00001000800000805f9b34fb")) return c.substring(4, 8);
  return c;
}

function findDecoder(all, peripheral) {
  const code = peripheral.manufacturerData?.substring(0, 4);
  if (code) {
    const d = all.find((x) => x.manufacturer === code);
    if (d) return [d, `manufacturer "${code}"`];
  }
  // The app counts service data UUIDs as service UUIDs.
  const uuids = [
    ...(peripheral.serviceUUIDs ?? "").split("|"),
    ...Object.keys(peripheral.serviceData ?? {}),
  ].filter(Boolean).map(normalizeUUID);
  const byUuid = all.find((x) => x.serviceUUID && uuids.includes(normalizeUUID(x.serviceUUID)));
  if (byUuid) return [byUuid, `serviceUUID "${byUuid.serviceUUID}"`];
  if (peripheral.name) {
    const byName = all.find((x) => x.name && peripheral.name.indexOf(x.name) !== -1);
    if (byName) return [byName, `name contains "${byName.name}"`];
  }
  return [null, null];
}

// Missing or empty data is null, as in the app.
function hexBuffer(hex) {
  return hex ? Buffer.from(hex, "hex") : null;
}

// "uuid:hex|uuid:hex" -> { uuid: Buffer }
function parseServiceData(text) {
  if (!text) return null;
  const data = {};
  for (const s of text.split("|")) {
    const [uuid, value] = s.split(":");
    if (uuid != null && value != null) data[uuid] = Buffer.from(value, "hex");
  }
  return data;
}

async function runTests(decoders, tests) {
  if (!Array.isArray(tests) || tests.length === 0) {
    console.log("No `tests` array found. Add one with real captured payloads.");
    return true;
  }
  let ok = true;
  for (const [i, test] of tests.entries()) {
    const d = decoders.length === 1 ? decoders[0] : decoders.find((x) => x.decoderName === test.decoderName);
    if (!d) {
      console.log(`test ${i}: FAIL, set test.decoderName to pick a decoder from the bundle`);
      ok = false;
      continue;
    }
    let decoded;
    const g = test.given;
    if (g.data != null) {
      // Like the app, start() runs while notifications arrive: some decoders wait for one in it.
      let startError;
      const started = (async () => d.start("test-device", false, { write: async () => {} }))().catch((e) => (startError = e));
      for (const m of g.data) {
        const h = d.notify.find(
          (n) => normalizeUUID(n.service) === normalizeUUID(m.service) &&
            normalizeUUID(n.characteristic) === normalizeUUID(m.characteristic),
        );
        if (!h) throw new Error(`test ${i}: no notify handler for ${m.service} ${m.characteristic}`);
        let out;
        try {
          out = h.onNotification("test-device", Buffer.from(m.data, "hex"));
        } catch (e) {
          console.log(`  onNotification threw: ${e?.message ?? e} (the app skips this notification)`);
        }
        if (out) decoded = out;
      }
      await Promise.race([started, new Promise((r) => setTimeout(r, 1000))]);
      if (startError) {
        console.log(`test ${i} (${d.decoderName}): FAIL, start() threw: ${startError?.message ?? startError} (the app disconnects and records nothing)`);
        ok = false;
        continue;
      }
    } else {
      const serviceData = g.serviceData == null ? null
        : Object.fromEntries(Object.entries(g.serviceData).map(([k, v]) => [k, Buffer.from(v, "hex")]));
      try {
        decoded = d.advertisementDecode(hexBuffer(g.manufacturerData), serviceData);
      } catch (e) {
        console.log(`  advertisementDecode threw: ${e?.message ?? e} (the app skips this packet)`);
        decoded = null;
      }
    }
    // Key order does not matter: the app writes columns by name.
    const pass = isDeepStrictEqual(decoded ?? null, test.expected ?? null);
    ok &&= pass;
    console.log(`test ${i} (${d.decoderName}): ${pass ? "pass" : "FAIL"}`);
    if (!pass) {
      console.log("  expected:", JSON.stringify(test.expected));
      console.log("  decoded: ", JSON.stringify(decoded));
    }
  }
  return ok;
}

function arg(name) {
  const i = process.argv.indexOf(name);
  return i === -1 ? undefined : process.argv[i + 1];
}

const file = process.argv[2];
if (!file) {
  console.error("usage: node check_decoder.mjs <decoder.js> [--manufacturer-data HEX] [--service-uuids 'a|b'] [--service-data 'uuid:hex|uuid:hex'] [--name NAME]");
  process.exit(2);
}
const result = validate(readFileSync(file, "utf8"));
if (result.error) {
  console.log(`REJECTED by the app's loader:\n${result.error}`);
  process.exit(1);
}
for (const d of result.decoders) {
  const keys = ["manufacturer", "serviceUUID", "name"].filter((k) => d[k]).map((k) => `${k}=${JSON.stringify(d[k])}`);
  if (d.decoderName !== d.decoderName.toLowerCase()) {
    console.log(`WARNING: decoderName "${d.decoderName}" has capital letters; the app then records no decoded data. Use lowercase.`);
  }
  console.log(`accepted: ${d.decoderName} (${typeof d.start === "function" ? "connected" : "advertisement"}${d.variableFormat ? ", variableFormat" : ""}) ${keys.join(" ") || "NO MATCHING KEYS: the app will never pick it"}`);
  for (const b of BUILT_INS) {
    if (b.decoderName === d.decoderName) console.log(`  note: replaces the built-in "${b.decoderName}" decoder`);
    else if ((d.manufacturer && b.manufacturer === d.manufacturer) || (d.serviceUUID && b.serviceUUID && normalizeUUID(b.serviceUUID) === normalizeUUID(d.serviceUUID))) {
      console.log(`  note: built-in "${b.decoderName}" uses the same key; yours is tried first and takes over its devices, even for packets where it returns null`);
    }
  }
}
const testsOk = await runTests(result.decoders, result.tests);

if (arg("--manufacturer-data") || arg("--service-uuids") || arg("--service-data") || arg("--name")) {
  // Custom decoders are tried first (all three passes), then the built-ins.
  const custom = result.decoders;
  const builtIns = BUILT_INS.map((b) => custom.find((d) => d.decoderName === b.decoderName) ?? b);
  const peripheral = {
    manufacturerData: arg("--manufacturer-data")?.toLowerCase(),
    serviceUUIDs: arg("--service-uuids"),
    serviceData: parseServiceData(arg("--service-data")),
    // As the app reports it: commas become "-", and a device without a name is "Unknown Name".
    name: (arg("--name") ?? "Unknown Name").replace(/,/g, "-"),
  };
  const fromCustom = findDecoder(custom, peripheral);
  const [match, why] = fromCustom[0] ? fromCustom : findDecoder(builtIns, peripheral);
  console.log(match ? `the app would pick: ${match.decoderName} (by ${why})` : "the app would pick: no decoder");
  if (match && !custom.includes(match)) {
    console.log("  WARNING: a built-in decoder wins for this device, not yours");
  } else if (match && typeof match.advertisementDecode === "function" && (peripheral.manufacturerData || peripheral.serviceData)) {
    let out;
    try {
      out = match.advertisementDecode(hexBuffer(peripheral.manufacturerData), peripheral.serviceData);
    } catch (e) {
      console.log(`  advertisementDecode threw: ${e?.message ?? e} (the app skips this packet)`);
    }
    console.log(`  it decodes this packet as: ${out == null ? "null (the app skips the packet, so no decoded row)" : JSON.stringify(out)}`);
  }
}
process.exit(testsOk ? 0 : 1);
