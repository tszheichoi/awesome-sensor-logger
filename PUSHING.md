# Data Pushing

Sensor Logger can send data off your device while you record. You can use more than one at the same time.

| | Stream | HTTP Push | MQTT | Meshtastic |
| --- | --- | --- | --- | --- |
| Server needed | No, managed by Sensor Logger Cloud | Yes, bring your own | Yes, bring your own broker | No, but you need a Meshtastic radio and a node to receive |
| Works without internet | No | On a local network | On a local network | Yes, over a LoRa mesh |
| Data sent | Every sample | Every sample | Every sample | Short summaries, position, annotations and Rule Engine notifications |
| Live view | Mission Control in any browser | Build your own | Build your own | Messages and map in the Meshtastic apps |
| Data after recording | Hourly zip files and API access | Whatever your server stores | Whatever your consumers store | Whatever the receiving node keeps |
| Images | Optional | Optional | Optional | No |
| Receive data on the phone | No | No | Yes, subscribe to topics and trigger Rules | No |
| Connection drops | A few minutes buffered and sent later | Not buffered | Queued while disconnected | Not buffered |

The local recording is complete regardless of the method, unless Skip Writing is on for HTTP Push or MQTT.

## Sensor Logger Stream

Stream sends each recording to Sensor Logger Cloud as it is recorded, with no server or broker to set up. Turn it on under Data Streaming in Settings.

- **Mission Control**: watch the recording live in any browser while it is active.
- **Private link**: each recording gets its own link to its Stream. It is private, but anyone with the link can view it and access its data, during and after the recording. Reset the link to revoke access.
- **Hourly files**: download the data as hourly zip files, during and after the recording, or access everything with the [Stream API](STREAM_API.md).
- **Images**: with Send Images on, camera images are streamed too, as rows of `Camera.csv` in the hourly files. Images larger than 4 MB (as base64) are skipped. Audio recordings are not streamed.

### What Is Kept, and for How Long

| | Duration | Detail | Kept For | Storage |
| --- | --- | --- | --- | --- |
| This Device | Whole Recording | Every Sample | Always | Device |
| Live | Last Minute | Every Sample | 1 Day After End | Unlimited |
| Live | Full Session | 1 per Second | 1 Day After End | Unlimited |
| Hourly Files | Whole Recording | Every Sample | Until Deleted | Counts Against Quota |

### Storage and Connection

- If your cloud storage fills up, streaming stops but your recording continues.
- If the connection drops, a few minutes of data is buffered on the device and sent when it returns. Longer outages may leave gaps in the Stream. If the buffer fills up, the oldest data is dropped from the Stream, not from the recording.

## HTTP Push and MQTT
Sensor Logger supports HTTP Push and MQTT Publishing during a recording session. This can be enabled by tapping the gear icon on the Logger page. All supported sensors during a recording will be streamed in JSON, once every configurable batch period, to the specified web server / broker via the specified protocol.

Both HTTP Push and MQTT have the same schema, configurable batching period and supported sensors. The only difference is the protocol. HTTP has a simpler setup and is more widely supported. On the other hand, MQTT is more lightweight and popular for IoT applications. Sensor Logger also supports _simultaneous_ HTTP pushing and MQTT publishing. 

If you want to push to other protocols currently not supported by Sensor Logger, many managed MQTT brokers support out-of-the-box data forwarding to pretty much anything. For example, [EMQ X Cloud Data Integration](https://www.emqx.io/docs/en/latest/data-integration/data-bridges.html) supports message forwarding to Kafka, and GCP PubSub Sources.

## HTTP Push

<img width="667" alt="Screenshot 2023-10-25 at 15 09 43" src="https://github.com/tszheichoi/awesome-sensor-logger/assets/30114997/19e800bb-3efd-40ae-b25b-22c92da1e071">

HTTP Push sends a POST request to the supplied URL with content-type "application/json". The request body is of the following format:
```
{
    messageId: 0,
    sessionId: "identifier",
    deviceId: "identifier",
    userId: "identifier",
    payload: [
        {
            "name": "accelerometer",
            "time": 1698501144401773000,
            <other fields depending on sensor>
        },
        {
            "name": "location",
            "time": 1698501145514000000,
            <other fields depending on sensor>
        },
    ],
}
```
- `messageId` is incremented for each message sent. The `messageId` is useful because the messages can be received out-of-order, which may need to be handled depending on your use case.
- `sessionId` is the same for all messages in a single recording.
- `deviceId` is the same for all messages from a single device.
- `userId` only exists if there is an active Study. This matches the `userId` that the investigator can use to reference against recordings and questionnaires. This is new in version 1.57. 

The time is always in UTC epoch nanoseconds.

Note: due to legacy reasons, on Android only, some sensors report accuracy alongside `name` and `time`. This is left in-place for backwards compatibility. Interpreting this field:
- 0 means unreliable
- 1 means low accuracy
- 2 means medium accuracy
- 3 means maximum accuracy

### Setting Up Server
There are many ways to setup a server that can accept messages pushed from Sensor Logger -- from off-the-shelf solutions to running the server yourself. Here are some pointers to get you started. It is recommended (but not required) for servers to respond with HTTP code 200. If the server responds with HTTP code 499 and the body contains text, then this message will be shown to the user (once per recording).

#### RequestBin
To simply consume and explore the data, you may want to use something like https://requestbin.com/. To plot the data in real-time, you may need something more custom. See https://github.com/mhaberler/sensorlogger-telegraf for a solution using telegraf. 

#### Timeplus
Also checkout Timeplus, a real-time streaming analytics platform: https://www.youtube.com/watch?v=iWA8FHjyatE. They also offer a dockerised solution. See https://github.com/timeplus-io/proton/tree/develop/examples/awesome-sensor-logger

![image](https://user-images.githubusercontent.com/30114997/224557365-dfe593f5-e84f-4fcf-9900-9bcfd31c5e44.png)

#### Javascript Webserver
Thanks to [Harshad Joshi](https://github.com/hj91), you can find a javascript implementation using nodejs for a webserver that is designed for Sensor Logger: https://github.com/hj91/json-server

#### Python Webserver
If you prefer sticking with Python, here is an implementation using Plotly Dash to get you started. Dash is powered by Flask under the hood, and provides an easy way to set up a web server for real-time, interactive data visualisation. This code listens on the `/data` endpoint, filters only the values from the accelerometer and plots it. The `update_graph()` callback is triggered every `UPDATE_FREQ_MS`, and updates the plot with any accumulated measurements so far. You will have to customise this script yourself if you want to plot measurements from other sensors. 

```python
from collections import deque
from datetime import datetime, timezone
import threading
from dash import Dash, Input, Output, dcc, html
from flask import Flask, request
import plotly.graph_objs as go

server = Flask(__name__)
app = Dash(__name__, server=server)

MAX_DATA_POINTS = 1000
UPDATE_FREQ_MS = 100

lock = threading.Lock()
time = deque(maxlen=MAX_DATA_POINTS)
accel_x = deque(maxlen=MAX_DATA_POINTS)
accel_y = deque(maxlen=MAX_DATA_POINTS)
accel_z = deque(maxlen=MAX_DATA_POINTS)

app.layout = html.Div(
    [
        dcc.Markdown(
            children="""
            # Live Sensor Readings
            Streamed from Sensor Logger: tszheichoi.com/sensorlogger
        """
        ),
        dcc.Graph(id="live_graph"),
        dcc.Interval(id="counter", interval=UPDATE_FREQ_MS),
    ]
)


@app.callback(Output("live_graph", "figure"), Input("counter", "n_intervals"))
def update_graph(_counter):
    with lock:
        t = list(time)
        xs = list(accel_x)
        ys = list(accel_y)
        zs = list(accel_z)

    data = [
        go.Scatter(x=t, y=d, name=name)
        for d, name in zip([xs, ys, zs], ["X", "Y", "Z"])
    ]

    graph = {
        "data": data,
        "layout": go.Layout(
            {
                "xaxis": {"type": "date"},
                "yaxis": {"title": "Acceleration ms<sup>-2</sup>"},
            }
        ),
    }
    if t:  # cannot adjust plot ranges until there is at least one data point
        if t[0] < t[-1]:
            graph["layout"]["xaxis"]["range"] = [t[0], t[-1]]
        y_min = min(min(xs), min(ys), min(zs))
        y_max = max(max(xs), max(ys), max(zs))
        if y_min < y_max:
            graph["layout"]["yaxis"]["range"] = [y_min, y_max]

    return graph


@server.route("/data", methods=["POST"])
def data():  # listens to the data streamed from the sensor logger
    payload = request.get_json(force=True, silent=True)
    if not isinstance(payload, dict):
        return "success"
    samples = []
    for d in payload.get("payload") or []:
        if isinstance(d, dict) and d.get("name") == "accelerometer":  # modify to access different sensors
            try:
                values = d["values"]
                samples.append((d["time"], values["x"], values["y"], values["z"]))
            except (KeyError, TypeError):
                continue
    samples.sort(key=lambda s: s[0])
    with lock:
        for raw_ns, x, y, z in samples:
            ts = datetime.fromtimestamp(raw_ns / 1_000_000_000, tz=timezone.utc)
            if not time or ts > time[-1]:
                time.append(ts)
                accel_x.append(x)
                accel_y.append(y)
                accel_z.append(z)
    return "success"


if __name__ == "__main__":
    app.run(port=8000, host="0.0.0.0")
```

Run this Python script and visit `http://localhost:8000/` on your computer. Then you have to enter the correct Push URL in Sensor Logger on your phone under the settings page. To find out the LAN IP address of the device you are running the webserver on, you can, for example, do something like this in Python:

```python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
    s.connect(("8.8.8.8", 80))
    print(s.getsockname()[0])
```

For example, if it returns `192.168.1.168`, then you want to enter `http://192.168.1.168:8000/data` in Sensor Logger. Use the "Test Push" button to test whether Sensor Logger can properly reach the endpoint. If it shows "Got status: 200", then you are good to go! Start a recording as usual, and you should begin to see data being streamed in:

<img width="1440" alt="Screenshot 2022-07-10 at 10 23 03" src="https://user-images.githubusercontent.com/30114997/178138947-8522be59-4c0b-4966-84ad-49416fda5fc0.png">

If "Test Push" fails, this usually indicates a networking issue between your phone and your computer. Check that both devices are on the same network (i.e. the same WiFi). Some WiFi networks, particularly corporate or university ones, may block cross-device connections. If you've entered the URL into your phone (e.g. http://192.168.x.xxx:8000/data) and it isn't working, it is most likely being blocked by the router. Note that if you're using the Python script as is, the URL must end with /data and must not include "localhost". If you're being blocked by the router, you can try using a tool like ngrok by installing it from here and running "ngrok http 8000", then entering the resulting URL (which usually ends in ngrok-free.app) into the Sensor Logger app as the HTTP push URL (e.g. https://xxx.ngrok-free.app/data).

## MQTT Publishing
MQTT (Message Queuing Telemetry Transport) is a lightweight messaging protocol that is widely used for IoT (Internet of Things) applications. It is more lightweight than HTTP, but requires a more involved setup. 

A simple web based demo app is available at https://github.com/tszheichoi/sensor-logger-streaming-demo-app. It connects to an MQTT broker, consumes streaming data, and visualizes it in an interactive plot. The demo also illustrates how to handle data from multiple devices simultaneously.

### Setting Up a Managed Broker
You can either run your own broker (e.g. Mosquitto, EMQX, HiveMQ, RabbitMQ, and VerneMQ), or use a managed and hosted one.

#### HiveMQ Cloud Example
For this example, we will use HiveMQ Cloud, which is free to use and does not require you to install anything on your computer. 

1. Visit https://www.hivemq.com/company/get-hivemq/ and then select HiveMQ Cloud. You will need to create a free account.
2. Select the free Serverless option.
3. Select AWS as the provider. A cluster will then be provisioned for you.
4. Navigate to Access Management at the top.
5. Create a username and password under the Credentials section. 

Copy the Broker URL, Username and Password as shown below. Make sure Use TLS is toggled on. You can change the topic name as you wish. The default is `sensor-logger`. 

<img width="1452" alt="Screenshot 2024-03-09 at 17 10 25" src="https://github.com/tszheichoi/awesome-sensor-logger/assets/30114997/8d657c37-e4ed-4e08-8255-48727da7a931">

To test the connection, navigate to the Web Client at the top on HiveMQ. Connect to the client via the same username and password you have just created. Then, enter the topic you have configured on Sensor Logger. It is `sensor-logger` by default. On Sensor Logger, tap "Test Publish". If successful, it should say "Message sent". On the web client, you should see an incoming test message.  

<img width="1544" alt="Screenshot 2024-03-09 at 17 24 38" src="https://github.com/tszheichoi/awesome-sensor-logger/assets/30114997/7d77c471-e2bc-468a-8e82-46e1d0b90276">

It is also via this web client that you can see incoming messages during a recording session when MQTT Publishing is enabled.

#### EMQX Cloud Example
EMQX Cloud works very similarly to HiveMQ Cloud, and also provides a generous free tier for you to try things out. 

1. Sign up for a new account at https://www.emqx.com/en/cloud.
2. Choose and deploy the Serverless plan.
3. Select the newly created cluster in the Deployments.
4. Create a username and password under the Credentials section. 

Copy the Broker URL, Username and Password as shown below. Make sure Use TLS is toggled on. You can change the topic name as you wish. The default is `sensor-logger`. 
<img width="866" alt="Screenshot 2024-03-28 at 16 47 24" src="https://github.com/tszheichoi/awesome-sensor-logger/assets/30114997/a88ac1da-0fa5-4a0e-ab27-bdbcea0c7328">

To test the connection, navigate to the Online Test section in the sidebar and enter the Topic the same as that configured in Sensor Logger. Then click Subscribe. On Sensor Logger, tap "Test Publish". If successful, it should say "Message sent". On the web client, you should see an incoming test message.  

### Setting Up a Local Broker
You can also run EMQX locally if you do not want to use one of the managed cloud services. In this case, unless you expose your IP address, Sensor Logger should be on the same local network as your machine. 

#### EMQX Locally Using Docker
1. Install docker on your machine https://docs.docker.com/engine/install/
2. Get the docker image for EMQX following [these instructions](https://www.emqx.io/downloads). Specifically, run `docker pull emqx/emqx:5.6.0`.
3. Start the container `docker run -d --name emqx -p 1883:1883 -p 8083:8083 -p 8084:8084 -p 8883:8883 -p 18083:18083 emqx/emqx:5.6.0`.
4. Navigate to `http://localhost:18083/` on a browser. The default username and password are `admin` and `public`, which you can change.
5. Select Authentication from the sidebar and then click `+ Create`. Follow the workflow to create a Password-Based authentication. For most options, such as the backend and encryption mechanism, the defaults are fine.
6. Select Websocket Client in the sidebar. There, you should find the host and port number you should enter into Sensor Logger.
7. On that same page, you can connect and subscribe to the `sensor-logger` topic for testing. 

### Publishing to the Broker
Once you have setup your broker, you can toggle "Enable MQTT Publish" on and start a recording session as usual. The JSON schema for the published MQTT messages is the same as the HTTP Push ones, namely: 

```
{
    messageId: 0,
    sessionId: "identifier",
    deviceId: "identifier",
    userId: "identifier",
    payload: [
        {
            "name": "accelerometer",
            "time": 1698501144401773000,
            <other fields depending on sensor>
        },
        {
            "name": "location",
            "time": 1698501145514000000,
            <other fields depending on sensor>
        },
    ],
}
```
The `messageId` is incremented for each message sent. The `sessionId` is the same for all messages in a single recording, and the `deviceId` is the same for all messages from a single device. The time is in UTC epoch nanoseconds.

Further, note the following:
- Sensor Logger publishes with a quality of service level 0 (at most once).
- Sensor Logger supports both websockets and TCP. Typically websockets are on port 8000 (no TLS) or 8884 (TLS). Typically TCP connections are on port 1883 (no TLS) or 8883 (TLS).

### Real-Time Visualization
A simple web based demo app is available at https://github.com/tszheichoi/sensor-logger-streaming-demo-app. It connects to an MQTT broker, consumes streaming data, and visualizes it in an interactive plot. The demo also illustrates how to handle data from multiple devices simultaneously.

### Consuming From the Broker
Once your measurements have reached the broker, it is up to you how to use those messages. Typically, you would set up another client to consume these messages. As an example, you can do this via Python. 
```bash
pip install paho-mqtt
```
Then you can adapt the following Python script for your use cases. 
```python
import paho.mqtt.client as mqtt

BROKER_URL = "your_broker.com"
BROKER_PORT = 8884
USERNAME = "your_username"
PASSWORD = "your_password"

def on_connect(client, userdata, flags, reason_code, properties):
    print(f"Connected with result code {reason_code}")
    client.subscribe("sensor-logger")

def on_message(client, userdata, msg):
    print(f"msg: {msg.topic} {msg.payload}")

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, transport="websockets")
client.username_pw_set(username=USERNAME, password=PASSWORD)
client.on_connect = on_connect
client.on_message = on_message
client.tls_set()
client.connect(BROKER_URL, BROKER_PORT, 60)
client.loop_forever()
```
See the HTTP Push documentation for an example of how to plot the sensor data live using Plotly Dash. 

### Rules Driven by MQTT

When MQTT subscribing is set up, messages received on the phone can drive Rules. An MQTT condition compares the received message (decoded as UTF-8 text) with a value, using the same operators as other conditions.

Each MQTT condition has a window:

- **Within 30 s of receipt** (default): the condition stays true for 30 seconds after a matching message arrives.
- **On receipt**: the condition is only true at the moment a message arrives, so the Rule fires once per message.

#### Templating

Notification titles, bodies and icons, tags and annotations in a Rule can be filled in from the MQTT message that triggered it:

| Placeholder | Filled in with |
| --- | --- |
| `${message}` | The whole message |
| `${message.title}` | A field of a JSON message. Dot paths reach nested fields, for example `${message.alert.level}` |
| `${topic}` | The topic the message arrived on |

For example, a notification with title `${message.title}` and body `${message.body}` shows whatever the publisher sends:

```
mosquitto_pub -t sensorlogger/alerts -m '{"title": "Door opened", "body": "Back door, 14:02", "icon": "🚪"}'
```

- If a JSON message has a non-empty `icon` field, it is used as the notification icon. Otherwise the Rule's own icon is used.
- A placeholder that cannot be filled in (for example a missing field) is left as typed, so the problem is visible where the text is used.
- Filled-in text is joined into a single line. Notification titles keep their first 200 characters, and bodies and annotations their first 500.
- A tag or annotation that comes out empty is not added. A filled-in tag gets the same checks as one added on the Tags screen, so reserved or over-long tags are skipped.
- Text without a placeholder is used exactly as typed.

#### Rate Limit

By default, notifications from a Rule are limited to one every 60 seconds (5 seconds for On Change Rules), and sounds to one every 3 seconds. Setting Rate Limit to **Unrestricted** (Advanced) removes these limits, so every trigger notifies and plays its sound.

## Typescript Payload Schema

Regardless of whether you are using MQTT or HTTP Push, you can use the following Typescript definitions.  

```ts
type Message = {
  messageId: number;
  sessionId: string;
  deviceId: string;
  userId?: string; // only in an active Study
  payload: SensorReading[];
};

type SensorReading =
  | MicrophoneReading
  | LocationReading
  | XYZReading
  | OrientationReading
  | BarometerReading
  | BrightnessReading
  | NetworkReading
  | BatteryReading
  | BluetoothReading
  | BluetoothMetadataReading
  | WristMotionReading
  | PedometerReading
  | HeadphoneReading
  | AnnotationReading
  | CameraReading
  | MqttReading;

type MicrophoneReading = {
  name: "microphone";
  time: number;
  values: {
    dBFS: number;
  };
};

type LocationReading = {
  name: "location";
  time: number;
  values: {
    altitude: number;
    speedAccuracy: number;
    bearingAccuracy: number;
    latitude: number;
    altitudeAboveMeanSeaLevel?: number;
    bearing: number;
    horizontalAccuracy: number;
    verticalAccuracy: number;
    longitude: number;
    speed: number;
  };
};

type XYZReading = {
  name:
    | "magnetometeruncalibrated"
    | "gyroscopeuncalibrated"
    | "accelerometeruncalibrated"
    | "magnetometer"
    | "gyroscope"
    | "accelerometer"
    | "gravity"
    | "totalacceleration";
  time: number;
  values: {
    z: number;
    y: number;
    x: number;
  };
  accuracy?: number;
};

type OrientationReading = {
  name: "orientation";
  time: number;
  values: {
    yaw: number;
    qx: number;
    qz: number;
    roll: number;
    qw: number;
    qy: number;
    pitch: number;
  };
};
type BarometerReading = {
  name: "barometer";
  time: number;
  values: {
    relativeAltitude: number;
    pressure: number;
  };
};
type BrightnessReading = {
  name: "brightness";
  time: number;
  values: {
    brightness: number;
  };
};

type NetworkReading = {
  name: "network";
  time: number;
  values: {
    type?: string;
    isConnected?: boolean | null;
    isInternetReachable?: boolean | null;
    isWifiEnabled?: boolean;
    isConnectionExpensive?: boolean;
    ssid?: string;
    bssid?: string;
    strength?: number;
    ipAddress?: string;
    frequency?: number;
    cellularGeneration?: "2g" | "3g" | "4g" | "5g" | null;
    carrier?: string;
  };
};

type BatteryReading = {
  name: "battery";
  time: number;
  values: {
    batteryLevel: number;
    batteryState: "unknown" | "unplugged" | "charging" | "full";
    lowPowerMode: boolean;
    voltage?: number;
    chargingCurrent?: number;
    health?:
      | "good"
      | "overheat"
      | "dead"
      | "over_voltage"
      | "unspecified_failure"
      | "cold";
  };
};

type BluetoothReading = {
  name: "bluetooth";
  time: number;
  values: {
    id: string;
    rssi: number | null;
    txPowerLevel?: number;
    manufacturerData?: string;
    advertisement?: string;
    serviceData?: string;
  };
};

type BluetoothMetadataReading = {
  name: "bluetoothmetadata";
  time: number;
  values: {
    id: string;
    name: string;
    isConnectable: number;
    localName?: string;
    serviceUUIDs?: string;
    manufacturer?: string;
    model?: string;
  };
};

type WristMotionReading = {
  name: "wrist motion";
  time: number;
  values: {
    rotationRateX: number;
    rotationRateY: number;
    rotationRateZ: number;
    gravityX: number;
    gravityY: number;
    gravityZ: number;
    accelerationX: number;
    accelerationY: number;
    accelerationZ: number;
    quaternionW: number;
    quaternionX: number;
    quaternionY: number;
    quaternionZ: number;
    pitch: number;
    roll: number;
    yaw: number;
  };
};

type PedometerReading = {
  name: "pedometer";
  time: number;
  values: {
    steps: number;
  };
};
type HeadphoneReading = {
  name: "headphone";
  time: number;
  values: {
    devicelocation: "left" | "right";
    roll: number;
    yaw: number;
    pitch: number;
    rotationRateX: number;
    rotationRateY: number;
    rotationRateZ: number;
    quaternionW: number;
    quaternionX: number;
    quaternionY: number;
    quaternionZ: number;
    gravityX: number;
    gravityY: number;
    gravityZ: number;
    accelerationX: number;
    accelerationY: number;
    accelerationZ: number;
  };
};

type AnnotationReading = {
  name: "annotation";
  time: number;
  values: {
    text: string;
    millisecond_press_duration: number;
  };
};

// Only when Send Images is on, with the camera in Images or Snapshot mode.
type CameraReading = {
  name: "camera";
  time: number;
  values: {
    image: string; // base64 JPEG
    imageFormat: "jpg";
  };
};

// Messages received through MQTT Subscription. Sent by HTTP Push and Stream,
// never re-published over MQTT.
type MqttReading = {
  name: "mqtt";
  time: number;
  values: {
    topic: string;
    message: string; // base64
  };
};
```

## Meshtastic Push

From version 1.70, Sensor Logger can send data over a [Meshtastic](https://meshtastic.org) LoRa mesh while it records, with no internet, phone signal or server. The phone talks to a Meshtastic radio over Bluetooth, and the radio passes short messages across the mesh to a node you choose.

LoRa is slow and shared, so this is not a stream of raw samples. Sensor Logger sends:

| What | When | Meshtastic type |
|---|---|---|
| Sensor summary | Every Sensor Summary Interval | Text message |
| Position | With each summary, if there is a location fix | Position packet |
| Annotation | As soon as you add one by hand | Text message |
| Rule Engine notification | When a rule sends a notification | Text message |

The full recording is still saved on the phone as usual.

### What You Need

- A Meshtastic radio with Bluetooth, already working in the Meshtastic app.
- A second node to receive the messages.
- A Sensor Logger subscription.

Any radio that runs Meshtastic works. Popular choices are the [Heltec LoRa 32](https://meshtastic.org/docs/hardware/devices/heltec-automation/lora32/), [LILYGO T-Beam](https://meshtastic.org/docs/hardware/devices/lilygo/tbeam/), [LILYGO T-Echo](https://meshtastic.org/docs/hardware/devices/lilygo/techo/), [RAK WisBlock](https://meshtastic.org/docs/hardware/devices/rak-wireless/wisblock/) and [SenseCAP T1000-E](https://meshtastic.org/docs/hardware/devices/seeed-studio/sensecap/card-tracker/). See the [Meshtastic hardware list](https://meshtastic.org/docs/hardware/devices/) and [getting started guide](https://meshtastic.org/docs/getting-started/), and buy the frequency band for your region.

### Setup

Open **Settings > Data Streaming > Meshtastic**.

1. Turn on **Enable Meshtastic Push**.
2. Tap **Scan for Radios**, then tap your radio to connect.
3. Pick a **Recipient**. Use **Refresh Nodes** if it is missing.
4. Tap **Test Message** and check that it arrives.
5. Choose a **Sensor Summary Interval** (Off, 1m, 5m, 15m or 30m), and whether to **Send Annotations** and **Send Notifications**.

Then start a recording. The Logger screen shows `Meshtastic Push (Last Sent 12:34)` as messages go out.

### Message Format

Everything is sent as a direct message to the recipient, never broadcast to a channel. Text messages are at most 200 bytes.

**Sensor summary**

```
[12:34:56] 📍51.5007,-0.1246 75m 1.3m/s | hr:74 | acc:0.12(pk 2.4) | gyr:0.5 | baro:1013hPa | bat:85% | hdg:274° | 842pts/7sens
```

| Field | Sensor | Value |
|---|---|---|
| `📍lat,lon alt spd` | Location | Latest fix: latitude, longitude, altitude (m), speed (m/s) |
| `hr:` | Heart Rate | Latest, bpm |
| `acc:mean(pk max)` | Accelerometer, or Total Acceleration if it is off | Mean and peak magnitude over the interval |
| `gyr:` | Gyroscope | Peak rotation rate over the interval, rad/s |
| `baro:` | Barometer | Latest pressure, hPa |
| `mic:` | Microphone | Loudest level over the interval, dBFS |
| `lux:` | Light | Latest, lux |
| `steps:` | Pedometer | Latest step count |
| `bat:` | Battery | Latest phone battery level, % |
| `hdg:` | Compass | Latest magnetic bearing, degrees |
| `ori:r,p,y` | Orientation | Latest roll, pitch, yaw, degrees |
| `mag:` | Magnetometer | Latest field strength, µT |
| `grav:x,y,z` | Gravity | Latest gravity vector |
| `Npts/Msens` | All | Samples in the interval, and how many sensors sent them |

A field appears only if its sensor is enabled and reported during the interval, except `📍`, which repeats the last fix. If the message would be too long, fields are dropped from the end.

**Annotation and Rule Engine notification**

```
[12:35:10 📍51.5007,-0.1246] Reached the summit
[12:36:02 📍51.5007,-0.1246] 🔔 Fall detected: Check on them
```

- Only annotations you add by hand are sent. Annotations added by the Rule Engine are not, as a rule can add one on every sample. Use a notification action for rule alerts instead.
- Notifications follow the Rule Engine's rate limit. Do not combine an Every Time rule with the Unrestricted rate limit, as it will flood the mesh.

**Position**

A standard `POSITION_APP` packet with latitude, longitude, altitude, time, speed and heading, so your node shows on the map in the recipient's Meshtastic app. Coordinate cloaking is applied first, and with **Drop** no location is sent at all.

### Good to Know

- **Delivery is not guaranteed.** "Last Sent" means the message reached your radio, not the recipient. Sensor Logger does not queue or resend messages, so one that comes due while the radio is disconnected, or the recipient is out of range, can be lost.
- **Privacy.** Text messages can only be read by the recipient once the two radios have exchanged keys. Positions are encrypted with the channel key only, so on the default public channel anyone in range can read them.
- **Meshtastic app.** It can stay connected to the same radio on the same phone. If Sensor Logger cannot connect, disconnect the radio in the Meshtastic app first.
- **Exported configuration.** The Meshtastic settings are included, except the paired radio, which stays on the phone.
- **Incoming messages** are not supported yet. If receiving messages from the mesh as annotations would be useful to you, please [reach out](https://www.tszheichoi.com/sensor-logger-feedback).
