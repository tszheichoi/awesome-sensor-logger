"""Load Sensor Logger recordings and fetch them from Sensor Logger Cloud.

Usage as a module:
    import recordings as sl
    rec = sl.load_recording("Recording.zip")      # or an unzipped folder
    rec.meta["platform"], rec["Accelerometer"]

Usage from the command line:
    python recordings.py summary <zip or folder>
    python recordings.py backups                 # needs SENSOR_LOGGER_API_KEY
    python recordings.py download-backup <backupId> [out_dir]
    python recordings.py streams
    python recordings.py download-stream <sessionId> [out_dir]

Requires pandas.
"""

import io
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

BASE_URL = "https://sensorlogger.app/api"


class Recording(dict):
    """Sensor name (file name without .csv) -> DataFrame, plus .meta, .files and .problems."""


def _read_csv(raw):
    # time is int64 nanoseconds: pandas reads it exactly, a float would not.
    df = pd.read_csv(io.BytesIO(raw), dtype={"time": "int64"})
    if "time" not in df.columns:
        return df  # e.g. a resampled export, which has only seconds_elapsed
    if "_decoded" in df.columns:
        # Bluetooth decoders with a variable format store JSON with "," replaced by "|".
        decoded = df.pop("_decoded").map(lambda s: json.loads(s.replace("|", ",")))
        df = df.join(pd.DataFrame(list(decoded), index=df.index))
    df.index = pd.to_datetime(df["time"], unit="ns", utc=True)
    return df.rename(columns={"time": "time_ns"})


def _files(path):
    """(name, read) for every file in a folder or zip."""
    path = Path(path)
    if path.is_dir():
        return [(p.relative_to(path).as_posix(), p.read_bytes) for p in path.rglob("*") if p.is_file()]
    z = zipfile.ZipFile(path)
    return [(n, lambda n=n: z.read(n)) for n in z.namelist() if not n.endswith("/")]


def load_recording(path, require_metadata=True):
    """Load one recording (zip or folder).

    require_metadata=False loads folders without Metadata.csv, such as a receiver's
    <out>/<sessionId>; rec.meta is then empty, so platform and units are unknown.
    """
    files = _files(path)
    meta_paths = [n for n, _ in files if n.split("/")[-1] == "Metadata.csv"]
    if len(meta_paths) > 1:
        raise ValueError(f"{path} holds {len(meta_paths)} recordings; load each one on its own: {meta_paths}")
    if require_metadata and not meta_paths:
        raise ValueError(f"No Metadata.csv in {path}; is this a Sensor Logger recording?")
    # The recording is the folder holding Metadata.csv (a zip may wrap it in one folder).
    root = meta_paths[0][: -len("Metadata.csv")] if meta_paths else ""

    rec = Recording()
    rec.meta, rec.files, rec.problems = {}, [], {}
    for name, read in files:
        if not name.startswith(root):
            continue
        rel = name[len(root):]
        rec.files.append(rel)
        if "/" in rel or not rel.endswith(".csv"):
            continue  # Camera/, audio, video
        if rel == "Metadata.csv":
            rec.meta = pd.read_csv(io.BytesIO(read()), dtype=str).iloc[0].to_dict()
            continue
        try:
            rec[rel[:-4]] = _read_csv(read())
        except (ValueError, OverflowError) as e:  # empty file, or bad times
            rec.problems[rel[:-4]] = repr(e)
    if not meta_paths and not rec and not rec.problems:
        raise ValueError(f"No sensor CSVs at the top level of {path}; pass one recording, e.g. <out>/<sessionId>.")
    return rec


def summary(rec):
    """One line per sensor: rows, median sample rate, largest gap."""
    m = rec.meta
    lines = [f"platform={m.get('platform')} standardisation={m.get('standardisation')} app={m.get('appVersion')}"]
    for name, df in sorted(rec.items()):
        if "time_ns" not in df.columns:
            continue
        dt = df["time_ns"].diff().dropna() / 1e9
        lines.append(f"{name:32s} rows={len(df):8d} rate~{1 / dt.median():8.2f} Hz max_gap={dt.max():8.2f} s")
    for name, problem in sorted(rec.problems.items()):
        lines.append(f"PROBLEM {name}: {problem}")
    return "\n".join(lines)


def _get(path, params, auth):
    url = f"{BASE_URL}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"Authorization": auth, "User-Agent": "sensor-logger-skill"})
    with urllib.request.urlopen(req) as resp:
        return resp.read(), resp.headers


def _save(content, headers, out_dir, default_name):
    # The server names the file in Content-Disposition: filename*=UTF-8''<url-encoded name>
    match = re.search(r"filename\*=UTF-8''([^;]+)", headers.get("Content-Disposition", ""))
    target = Path(out_dir) / (urllib.parse.unquote(match.group(1)) if match else default_name)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return target


def list_backups():
    body, _ = _get("/backup/v1", {}, os.environ["SENSOR_LOGGER_API_KEY"])
    return json.loads(body)["backups"]


def download_backup(backup_id, out_dir="."):
    body, headers = _get("/backup/file/v1", {"backupId": backup_id}, os.environ["SENSOR_LOGGER_API_KEY"])
    return _save(body, headers, out_dir, f"{backup_id}.zip")


def list_streams():
    body, _ = _get("/stream/list", {}, os.environ["SENSOR_LOGGER_API_KEY"])
    return json.loads(body)["sessions"]


def download_stream(session_id, out_dir="."):
    """One zip per finished hourly slice (..._part001.zip, ...)."""
    key = os.environ["SENSOR_LOGGER_API_KEY"]
    body, _ = _get("/stream/session", {"sessionId": session_id}, key)
    paths = []
    for s in json.loads(body)["session"]["slices"]:
        content, headers = _get("/stream/file", {"sessionId": session_id, "index": s["index"]}, key)
        paths.append(_save(content, headers, out_dir, s["fileName"]))
    return paths


def list_study(study_id):
    """{"recordings": [...], "users": [...]}, with the code from SENSOR_LOGGER_STUDY_CODE."""
    body, _ = _get("/study/v1", {"studyId": study_id}, os.environ["SENSOR_LOGGER_STUDY_CODE"])
    return json.loads(body)


def download_study_file(study_id, upload_id, out_dir=".", code=None):
    code = code or os.environ["SENSOR_LOGGER_STUDY_CODE"]
    body, headers = _get("/study/file/v1", {"studyId": study_id, "uploadId": upload_id}, code)
    return _save(body, headers, out_dir, f"{upload_id}.zip")


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    out_dir = args[1] if len(args) > 1 else "."
    if cmd == "summary":
        print(summary(load_recording(args[0])))
    elif cmd == "backups":
        for b in list_backups():
            print(b["backupId"], b["createdOn"], b["name"], b["size"])
    elif cmd == "download-backup":
        print(download_backup(args[0], out_dir))
    elif cmd == "streams":
        for s in list_streams():
            print(s["sessionId"], s["status"], s["name"], len(s["slices"]), "slices")
    elif cmd == "download-stream":
        print(*download_stream(args[0], out_dir), sep="\n")
    else:
        raise SystemExit(__doc__)
