// Sensor Logger custom decoder for a device that broadcasts its readings.
// Load in the app: Settings > Device Settings > Custom Decoders > Add Decoder, paste the raw URL.

export const decoder = {
  decoderName: "acme_thermo",
  manufacturer: "ffff", // first 2 bytes of manufacturerData, lowercase hex
  advertisementDecode: (manufacturerData, serviceData) => {
    // manufacturerData is a Buffer starting with those 2 bytes, or null.
    if (!manufacturerData || manufacturerData.length < 7) return null;
    return {
      temperature_C: manufacturerData.readInt16LE(2) / 100,
      humidity_percent: manufacturerData.readUInt16LE(4) / 100,
      battery_percent: manufacturerData[6],
    };
  },
  // Optional, shown on the device's page in the app.
  units: "temperature in °C, humidity in %RH, battery in %",
};

// Real payloads and what they should decode to, for check_decoder.mjs.
export const tests = [
  { given: { manufacturerData: "ffff29091a1564" }, expected: { temperature_C: 23.45, humidity_percent: 54.02, battery_percent: 100 } },
];
