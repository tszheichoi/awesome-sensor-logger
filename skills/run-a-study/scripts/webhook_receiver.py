"""Sensor Logger Study webhook: on each upload, download it, check it, and reply to the participant.

    python webhook_receiver.py --port 8080

Deploy behind HTTPS and set that URL as the Study's webhook in the app. Participants
see the reply only if the webhook mode is "Notify & Respond".

To customise it, copy this file and recordings.py (from the access-sensor-data skill)
into your project and edit analyse(): it gets a loaded recording and returns Markdown.
"""

import argparse
import json
import sys
import threading
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "access-sensor-data" / "scripts"))
import recordings as sl


def analyse(rec):
    lines = ["# Thanks for your recording", "", "| Sensor | Samples |", "|---|---|"]
    lines += [f"| {name} | {len(df)} |" for name, df in sorted(rec.items())]
    return "\n".join(lines)


def reply(note, markdown):
    query = urllib.parse.urlencode({"studyId": note["studyId"], "uploadId": note["uploadId"]})
    req = urllib.request.Request(
        f"{sl.BASE_URL}/study/webhook/v1?{query}",
        data=markdown.encode(),
        method="PUT",
        # The raw secret code, no "Bearer".
        headers={"Authorization": note["secretCode"], "Content-Type": "text/markdown",
                 "User-Agent": "sensor-logger-skill"},
    )
    urllib.request.urlopen(req)


def process(note):
    if note["uploadId"] == "testupload":  # the app's webhook test
        return
    with TemporaryDirectory() as tmp:
        path = sl.download_study_file(note["studyId"], note["uploadId"], tmp, code=note["secretCode"])
        report = analyse(sl.load_recording(path))
    reply(note, report)
    print("replied to", note["uploadId"], flush=True)


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        note = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.send_response(200)  # answer first: each notification is sent once
        self.end_headers()
        threading.Thread(target=process, args=(note,)).start()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8080)
    port = p.parse_args().port
    print(f"Listening on port {port}", flush=True)
    HTTPServer(("0.0.0.0", port), Handler).serve_forever()
