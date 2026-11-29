"""Join the recorded scenes into one video: title card, recording, narration, subtitles.

    $FLOWVIDEO_HOME/venv/bin/python assemble.py --project DIR [--jobs N] [--force]

Segments are encoded in parallel and kept: a card or scene is encoded again only when its inputs changed (--force redoes all).

Writes DIR/out/video.mp4 (subtitle track included), video.srt and transcript.md.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("--project", default=".")
ap.add_argument("--jobs", type=int, default=max(1, min(4, (os.cpu_count() or 2) // 2)))
ap.add_argument("--force", action="store_true", help="encode every segment again")
args = ap.parse_args()
PROJ = os.path.abspath(args.project)
OUT = os.path.join(PROJ, "out") + "/"
os.makedirs(OUT, exist_ok=True)
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
flow = json.load(open(os.path.join(PROJ, "flow.json")))
cfg = flow.get("config", {})
timing = json.load(open(os.path.join(PROJ, "audio", "timing.json")))
W, H = (cfg.get("viewport") or {}).get("width", 1440), (cfg.get("viewport") or {}).get("height", 900)
CARD_S = cfg.get("card_seconds", 2.4)
NAVY = tuple(cfg.get("card_color", [27, 42, 74]))
VF = f"scale={W}:{H}:flags=lanczos,fps=30,format=yuv420p"


def font(bold, size):
    names = ["NotoSans-Bold.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "Arial Bold.ttf", "arialbd.ttf"] if bold else ["NotoSans-Regular.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf", "Arial.ttf", "arial.ttf"]
    for root in ("/usr/share/fonts/truetype/noto", "/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/truetype/liberation", "/System/Library/Fonts/Supplemental", "/Library/Fonts", "C:/Windows/Fonts"):
        for n in names:
            p = os.path.join(root, n)
            if os.path.exists(p):
                return ImageFont.truetype(p, size)
    return ImageFont.load_default()


CACHE_FILE = OUT + "segments.json"
try:
    CACHE = json.load(open(CACHE_FILE))
except (OSError, ValueError):
    CACHE = {}


def stamp(path):
    st = os.stat(path)
    return [path, st.st_size, st.st_mtime_ns]


SCRIPT_HASH = hashlib.sha1(open(__file__, "rb").read()).hexdigest()


def signature(*parts):
    # this file is part of the inputs: a change to the encoding settings or the card drawing encodes everything again
    return hashlib.sha1(json.dumps([SCRIPT_HASH, *parts], sort_keys=True, default=str).encode()).hexdigest()


def fresh(seg, sig):
    """True when the segment on disk was finished from these same inputs. Otherwise its record is dropped first, so a
    segment left half written by a failed or stopped encode is never reused."""
    if not args.force and CACHE.get(os.path.basename(seg)) == sig and os.path.exists(seg):
        return True
    CACHE.pop(os.path.basename(seg), None)
    return False


def done_with(seg, sig):
    CACHE[os.path.basename(seg)] = sig


def run(*a):
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", *a], check=True)


def card(n, title):
    seg = OUT + f"card{n:02d}.mp4"
    sig = signature("card", n, title, W, H, CARD_S, NAVY, VF)
    if fresh(seg, sig):
        return seg
    im = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(im)
    d.text((W // 2, H // 2 - 30), title, font=font(True, 54), fill="white", anchor="mm")
    d.text((W // 2, H // 2 + 50), f"Scene {n:02d}", font=font(False, 24), fill=(170, 185, 215), anchor="mm")
    png = OUT + f"card{n:02d}.png"
    im.save(png)
    run("-loop", "1", "-framerate", "30", "-i", png, "-f", "lavfi", "-i", "anullsrc=r=22050:cl=mono", "-t", str(CARD_S),
        "-vf", f"fade=t=in:st=0:d=0.5,fade=t=out:st={CARD_S - 0.5}:d=0.5," + VF, "-c:v", "libx264", "-crf", "22", "-c:a", "aac", "-b:a", "128k", "-shortest", seg)
    done_with(seg, sig)
    return seg


def scene_segment(sc, m, tm):
    seg = OUT + sc["id"] + ".mp4"
    dur = m["lead"] + tm["total"] + 1.2
    audio = os.path.join(PROJ, "audio", sc["id"] + ".wav")
    sig = signature("scene", m, dur, VF, stamp(m["file"]), stamp(audio))
    if fresh(seg, sig):
        return seg
    lead_ms = int(m["lead"] * 1000)
    run("-ss", f"{m['offset']:.3f}", "-t", f"{dur:.3f}", "-i", m["file"], "-i", audio,
        "-filter_complex", f"[0:v]{VF}[v];[1:a]adelay={lead_ms}|{lead_ms},apad[a]", "-map", "[v]", "-map", "[a]", "-t", f"{dur:.3f}",
        "-c:v", "libx264", "-crf", "22", "-preset", "medium", "-c:a", "aac", "-b:a", "160k", seg)
    done_with(seg, sig)
    return seg


def srt_time(t):
    return "%02d:%02d:%02d,%03d" % (t // 3600, t % 3600 // 60, t % 60, int((t % 1) * 1000))


def duration(path):
    err = subprocess.run([FFMPEG, "-i", path], capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])


done, plan = [], []
for sc in flow["scenes"]:
    meta_p = os.path.join(PROJ, "rec", sc["id"], "meta.json")
    if not os.path.exists(meta_p):
        print("skipped (not recorded):", sc["id"])
        continue
    done.append(sc)
    if cfg.get("cards", True):
        plan.append((card, (len(done), sc["title"]), None))
    plan.append((scene_segment, (sc, json.load(open(meta_p)), timing[sc["id"]]), sc))

try:
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        jobs = [pool.submit(fn, *fn_args) for fn, fn_args, _ in plan]
        segs = [j.result() for j in jobs]
finally:
    json.dump(CACHE, open(CACHE_FILE, "w"), indent=1)

srt, t0 = [], 0.0
for seg, (_, fn_args, sc) in zip(segs, plan):
    if sc is None:
        t0 += CARD_S
        continue
    _, m, tm = fn_args
    ends = tm["starts"][1:] + [tm["total"]]
    for s, a, b in zip(sc["narr"], tm["starts"], ends):
        srt.append((t0 + m["lead"] + a, t0 + m["lead"] + b - 0.3, s))
    t0 += duration(seg)

open(OUT + "list.txt", "w").write("".join(f"file '{s}'\n" for s in segs))
with open(OUT + "video.srt", "w") as f:
    for i, (a, b, s) in enumerate(srt, 1):
        f.write(f"{i}\n{srt_time(a)} --> {srt_time(b)}\n{s}\n\n")
loud = cfg.get("loudnorm", "I=-21:TP=-2:LRA=9")  # soft voice: quieter than the usual -16
run("-f", "concat", "-safe", "0", "-i", OUT + "list.txt", "-i", OUT + "video.srt", "-map", "0:v", "-map", "0:a", "-map", "1",
    "-c:v", "copy", "-af", f"lowpass=f=9000,loudnorm={loud},aresample=44100", "-c:a", "aac", "-b:a", "160k",
    "-c:s", "mov_text", "-metadata:s:s:0", "language=eng", OUT + "video.mp4")
open(OUT + "transcript.md", "w").write("# Transcript\n\n" + "\n".join(f"## Scene {i}: {s['title']}\n\n" + " ".join(s["narr"]) + "\n" for i, s in enumerate(done, 1)))
print("scenes", len(done), "| seconds", round(t0, 1), "|", OUT + "video.mp4")
