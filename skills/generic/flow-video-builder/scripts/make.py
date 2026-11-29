"""One command for the whole build: voice, recording, frame sheets, video, privacy scan. Stops at the first failure.

    $FLOWVIDEO_HOME/venv/bin/python make.py --project DIR [--jobs 3] [sceneId ...]
    $FLOWVIDEO_HOME/venv/bin/python make.py --project DIR --no-record      # rebuild the video from existing recordings

Scene ids limit the recording and the frame sheets; the video always holds every recorded scene. Unchanged voice and video
segments are reused. The scan runs when DIR/terms.txt has at least one term.
"""
import argparse
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--project", default=".")
ap.add_argument("--jobs", type=int, default=1, help="lanes recorded at the same time (see references/recording-notes.md)")
ap.add_argument("--no-record", action="store_true")
ap.add_argument("scenes", nargs="*")
args = ap.parse_args()
PROJ = os.path.abspath(args.project)


def step(label, command):
    print(f"== {label}", flush=True)
    start = time.time()
    code = subprocess.run(command).returncode
    print(f"== {label}: {time.time() - start:.0f} s", flush=True)
    if code:
        sys.exit(f"stopped at: {label} (exit {code})")


def py(script, *extra):
    return [sys.executable, os.path.join(HERE, script), *extra]


step("voice", py("tts.py", "--project", PROJ))
if not args.no_record:
    step("record", ["node", os.path.join(HERE, "record.js"), "--project", PROJ, "--jobs", str(args.jobs), "--strict", *args.scenes])
step("frame sheets", py("check_frames.py", "--project", PROJ, *args.scenes))
step("assemble", py("assemble.py", "--project", PROJ))
terms = os.path.join(PROJ, "terms.txt")
if os.path.exists(terms) and any(l.strip() and not l.startswith("#") for l in open(terms)):
    step("privacy scan", py("ocr_scan.py", "--video", os.path.join(PROJ, "out", "video.mp4"), "--terms", terms))
else:
    print("== privacy scan SKIPPED: add real names to " + terms)
print("done:", os.path.join(PROJ, "out", "video.mp4"), "| look at the sheets in", os.path.join(PROJ, "out", "check"))
