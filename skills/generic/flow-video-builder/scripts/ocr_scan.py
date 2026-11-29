"""Read the text in the finished video and fail if a forbidden word shows up (real names, work email addresses, keys).

    $FLOWVIDEO_HOME/venv/bin/python ocr_scan.py --video out/video.mp4 --terms terms.txt [--every 2] [--from 0 --to 120] [--all-frames]

A frame that looks the same as the last frame that was read gets that result without being read again, which is most of a
screen recording. --all-frames reads every frame.

terms.txt: one term per line, matched case-insensitively. A line starting with re: is a regular expression.
Exit code 1 when anything is found, with the time of each hit so the scene can be fixed and recorded again.
Text recognition can miss small or blurred text, so use it as a net under the masking rules, not instead of them.
"""
import argparse
import glob
import os
import re
import subprocess
import sys
import tempfile

import imageio_ffmpeg
from PIL import Image, ImageChops
from rapidocr_onnxruntime import RapidOCR

# A pixel counts as changed when its grey level moves by more than LEVEL (compression noise stays below it). A new word
# changes hundreds of pixels, so MIN_CHANGED is far below the size of any readable text.
LEVEL, MIN_CHANGED = 24, 12


def changed_pixels(a, b):
    return sum(ImageChops.difference(a, b).histogram()[LEVEL + 1:])


ap = argparse.ArgumentParser()
ap.add_argument("--video", required=True)
ap.add_argument("--terms", required=True)
ap.add_argument("--every", type=float, default=2.0, help="seconds between frames")
ap.add_argument("--from", dest="start", type=float, default=0.0)
ap.add_argument("--to", dest="end", type=float, default=0.0, help="0 means the whole video")
ap.add_argument("--all-frames", action="store_true", help="read every frame, also the unchanged ones")
args = ap.parse_args()

parts = []
for line in open(args.terms):
    line = line.strip()
    if line and not line.startswith("#"):
        # text recognition often drops the space between words ("JANEDOE"), so a plain term matches with or without it
        parts.append(line[3:] if line.startswith("re:") else r"\s*".join(map(re.escape, line.lower().split())))
rx = re.compile("|".join(parts), re.I)

tmp = tempfile.mkdtemp(prefix="ocrscan_")
cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-ss", str(args.start)]
if args.end:
    cmd += ["-t", str(args.end - args.start)]
cmd += ["-i", args.video, "-vf", f"fps=1/{args.every}", os.path.join(tmp, "f_%05d.png")]
subprocess.run(cmd, check=True)
frames = sorted(glob.glob(os.path.join(tmp, "f_*.png")))
ocr = RapidOCR()
hits = read = 0
last, found = None, []
for i, f in enumerate(frames):
    grey = Image.open(f).convert("L")
    # compared with the last frame that was read, not the previous frame, so slow changes add up and are read
    if args.all_frames or last is None or changed_pixels(last, grey) >= MIN_CHANGED:
        res, _ = ocr(f)
        found = sorted(set(rx.findall(" ".join(r[1] for r in (res or [])))))
        last = grey
        read += 1
    if found:
        hits += 1
        print("HIT t=%ds" % (args.start + i * args.every), found, flush=True)
    os.remove(f)
os.rmdir(tmp)
print("scanned %d frames, %d with hits (%d read, %d unchanged)" % (len(frames), hits, read, len(frames) - read))
sys.exit(1 if hits else 0)
