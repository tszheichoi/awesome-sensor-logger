// Sensor Logger custom decoder for a device that sends readings after connecting.
// The app connects, subscribes to every `notify` characteristic, then calls start().

const SERVICE = "6e400001-b5a3-f393-e0a9-e50e24dcca9e";
const DATA = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"; // notifications from the device
const COMMAND = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"; // commands to the device

export const decoder = {
  decoderName: "acme_imu",
  name: "ACME-IMU", // matched as a substring of the device name
  notify: [
    {
      service: SERVICE,
      characteristic: DATA,
      // data is a Buffer with one notification's bytes.
      onNotification: (deviceId, data) => ({
        acceleration_x_mg: data.readInt16LE(0),
        acceleration_y_mg: data.readInt16LE(2),
        acceleration_z_mg: data.readInt16LE(4),
      }),
    },
  ],
  // Tell the device to start streaming. isPreview is true in the settings preview.
  start: async (deviceId, isPreview, bleApi) => {
    await bleApi.write(deviceId, SERVICE, COMMAND, [0x01]);
  },
  stop: async (deviceId, bleApi) => {
    await bleApi.write(deviceId, SERVICE, COMMAND, [0x00]);
  },
};

export const tests = [
  {
    given: { data: [{ service: SERVICE, characteristic: DATA, data: "0a00f6ff0004" }] },
    expected: { acceleration_x_mg: 10, acceleration_y_mg: -10, acceleration_z_mg: 1024 },
  },
];
