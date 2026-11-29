"""Cut one frame at the end of every sentence and put each scene's frames on one sheet, so timing and highlights can be
checked at a glance instead of playing the video.

    $FLOWVIDEO_HOME/venv/bin/python check_frames.py --project DIR [sceneId ...] [--cols 2]

Writes DIR/out/check/<scene>.png. Frames come from the raw recordings, so it works before assemble.py.
Look for: the highlight on the thing the sentence names, the result visible when the sentence ends, no stray popup.
"""
import argparse
import json
import os
import subprocess
import tempfile

import imageio_ffmpeg
from PIL import Image, ImageDraw

ap = argparse.ArgumentParser()
ap.add_argument("--project", default=".")
ap.add_argument("--cols", type=int, default=2)
ap.add_argument("--width", type=int, default=720, help="width of one frame on the sheet")
ap.add_argument("scenes", nargs="*")
args = ap.parse_args()
PROJ = os.path.abspath(args.project)
OUT = os.path.join(PROJ, "out", "check")
os.makedirs(OUT, exist_ok=True)
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
flow = json.load(open(os.path.join(PROJ, "flow.json")))
timing = json.load(open(os.path.join(PROJ, "audio", "timing.json")))

unknown = set(args.scenes) - {sc["id"] for sc in flow["scenes"]}
if unknown:
    raise SystemExit("No such scene: " + ", ".join(sorted(unknown)))

for sc in flow["scenes"]:
    if args.scenes and sc["id"] not in args.scenes:
        continue
    meta_path = os.path.join(PROJ, "rec", sc["id"], "meta.json")
    if not os.path.exists(meta_path):
        print("skipped (not recorded):", sc["id"])
        continue
    meta, tm = json.load(open(meta_path)), timing[sc["id"]]
    ends = tm["starts"][1:] + [tm["total"]]
    frames = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, end in enumerate(ends):
            png = os.path.join(tmp, f"{i}.png")
            subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-ss", f"{meta['offset'] + meta['lead'] + end - 0.2:.2f}",
                            "-i", meta["file"], "-frames:v", "1", png], check=True)
            if os.path.exists(png):
                with Image.open(png) as im:
                    frames.append((i, im.convert("RGB").resize((args.width, round(im.height * args.width / im.width)))))
    if not frames:
        print("no frames:", sc["id"])
        continue
    w, h = frames[0][1].size
    rows = (len(frames) + args.cols - 1) // args.cols
    sheet = Image.new("RGB", (args.cols * w, rows * (h + 24)), (40, 40, 40))
    draw = ImageDraw.Draw(sheet)
    for k, (i, im) in enumerate(frames):
        x, y = (k % args.cols) * w, (k // args.cols) * (h + 24)
        draw.text((x + 6, y + 7), f"{sc['id']}  end of sentence {i}: {sc['narr'][i][:90]}", fill=(255, 220, 0))
        sheet.paste(im, (x, y + 24))
    path = os.path.join(OUT, sc["id"] + ".png")
    sheet.save(path)
    print("sheet", path)
