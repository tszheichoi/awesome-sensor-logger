"""Download every recording of a Sensor Logger Study that isn't downloaded yet.

    export SENSOR_LOGGER_STUDY_CODE=...      # from the app: Study page, Data tab
    python study_pull.py <studyId> [out_dir]

Writes recordings.csv and participants.csv (with the questionnaire answers), then
<out_dir>/<uploadId>-<name> per recording. Re-run to fetch new ones: existing files
are skipped. A recording that is still uploading fails to download; re-run later.
"""

import sys
from pathlib import Path

import pandas as pd

# recordings.py comes from the access-sensor-data skill (or sits next to this file).
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "access-sensor-data" / "scripts"))
import recordings as sl

study_id = sys.argv[1].lower()
out = Path(sys.argv[2] if len(sys.argv) > 2 else study_id)
out.mkdir(parents=True, exist_ok=True)

study = sl.list_study(study_id)
recordings, users = study["recordings"], study["users"]
print(f"{len(recordings)} recordings, {len(users)} current participants")

pd.DataFrame(
    {"uploadId": r["uploadId"], "file": f"{r['uploadId']}-{r['name']}", "size": r["size"],
     "participant": r.get("userId"),  # missing for participants who left
     **r["questionAnswers"]}
    for r in recordings
).to_csv(out / "recordings.csv", index=False)
pd.DataFrame({"participant": u["userId"], **u["questionAnswers"]} for u in users).to_csv(
    out / "participants.csv", index=False
)

for r in recordings:
    target = out / f"{r['uploadId']}-{r['name']}"
    if not target.exists():
        sl.download_study_file(study_id, r["uploadId"], out).rename(target)
        print("downloaded", target.name)
