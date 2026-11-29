"""Subscribe to Sensor Logger MQTT messages and write <out>/<sessionId>/<sensor>.csv.

    pip install paho-mqtt
    python subscriber_mqtt.py --host broker.example.com --port 8884 --tls --websocket --topic "sensor-logger/#"

Credentials, if the broker needs them, come from MQTT_USERNAME and MQTT_PASSWORD.
--websocket matches the app's default transport (path /mqtt).
"""

import argparse
import json
import os

import paho.mqtt.client as mqtt

from receiver_http import write_samples

p = argparse.ArgumentParser()
p.add_argument("--host", required=True)
p.add_argument("--port", type=int, required=True)
p.add_argument("--topic", required=True)
p.add_argument("--tls", action="store_true")
p.add_argument("--websocket", action="store_true")
p.add_argument("--out", default="received")
args = p.parse_args()

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, transport="websockets" if args.websocket else "tcp")
if args.websocket:
    client.ws_set_options(path="/mqtt")
if args.tls:
    client.tls_set()
if "MQTT_USERNAME" in os.environ:
    client.username_pw_set(os.environ["MQTT_USERNAME"], os.environ["MQTT_PASSWORD"])


def on_connect(client, userdata, flags, reason, properties):
    print("connect:", reason, flush=True)
    client.subscribe(args.topic)


def on_message(client, userdata, m):
    msg = json.loads(m.payload)
    if "payload" not in msg:  # "Test Publish" sends one bare sample
        print(m.topic, "test message", flush=True)
        return
    write_samples(args.out, msg)
    print(m.topic, f"message {msg['messageId']}: {len(msg['payload'])} samples", flush=True)


client.on_connect = on_connect
client.on_message = on_message
client.connect(args.host, args.port)
client.loop_forever()
