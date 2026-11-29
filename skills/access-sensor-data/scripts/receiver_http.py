"""Minimal Sensor Logger HTTP Push receiver (standard library only).

Writes <out>/<sessionId>/<sensor>.csv, with columns time,<fields...> taken from the
first sample of each sensor. There is no Metadata.csv.

    python receiver_http.py --port 8000 --out received
    # in the app: HTTP Push URL = http://<this computer's LAN IP>:8000/data

Set RECEIVER_TOKEN to require that exact Authorization header (the app's Auth Header).
"""

import argparse
import csv
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

columns = {}  # csv path -> fields, fixed by the sensor's first sample


def write_samples(out_dir, msg):
    for sample in msg["payload"]:
        if sample["name"] == "test":  # the app's Test Push
            continue
        path = Path(out_dir) / msg["sessionId"] / f"{sample['name']}.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        new_file = not path.exists()
        if path not in columns:
            if new_file:
                columns[path] = list(sample["values"])
            else:  # after a restart, keep the columns of the file already there
                with open(path, newline="") as f:
                    columns[path] = next(csv.reader(f))[1:]
        fields = columns[path]
        with open(path, "a", newline="") as f:
            writer = csv.writer(f)
            if new_file:
                writer.writerow(["time", *fields])
            writer.writerow([sample["time"], *(sample["values"].get(k) for k in fields)])


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        token = os.environ.get("RECEIVER_TOKEN")
        if token and self.headers.get("Authorization") != token:
            self.send_response(401)
            self.end_headers()
            return
        msg = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.send_response(200)  # answer first: the app does not retry
        self.end_headers()
        write_samples(self.server.out_dir, msg)
        print(f"message {msg['messageId']}: {len(msg['payload'])} samples", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--out", default="received")
    args = p.parse_args()
    server = HTTPServer(("0.0.0.0", args.port), Handler)
    server.out_dir = args.out
    print(f"Listening on port {args.port}, writing to {args.out}/")
    server.serve_forever()
