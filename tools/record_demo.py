"""Record the README demo: drive the iPhone through Handglass while saving the live stream,
then render a 30 fps MP4 + GIF of the phone in a Handglass-style frame.

    python tools/record_demo.py OUT_DIR        (Handglass must be running)
Needs ffmpeg on PATH. Only uses Calculator and Clock so no personal data is on screen.
"""
import asyncio
import json
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import aiohttp
from PIL import Image, ImageDraw

BASE = "http://127.0.0.1:7417"
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "demo-out")


def post(path, payload):
    req = urllib.request.Request(BASE + path, json.dumps(payload).encode(), {"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=60).read()


def tap(x, y):
    post("/api/tap", {"x": x, "y": y})


SCRIPT = [  # (delay before, action)
    (1.0, lambda: post("/api/launch", {"app": "com.apple.calculator"})),
    (1.5, lambda: tap(0.379, 0.668)),            # AC
    (0.5, lambda: tap(0.144, 0.842)),            # 1
    (0.4, lambda: tap(0.379, 0.842)),            # 2
    (0.4, lambda: tap(0.615, 0.842)),            # 3
    (0.5, lambda: tap(0.849, 0.727)),            # x
    (0.5, lambda: tap(0.144, 0.785)),            # 4
    (0.5, lambda: tap(0.849, 0.901)),            # =
    (1.8, lambda: post("/api/launch", {"app": "com.apple.mobiletimer"})),
    (1.5, lambda: tap(0.602, 0.939)),            # Stopwatch tab
    (1.0, lambda: tap(0.861, 0.500)),            # Start
    (2.0, lambda: tap(0.130, 0.500)),            # Lap
    (1.2, lambda: post("/api/swipe", {"x1": 0.8, "y1": 0.33, "x2": 0.15, "y2": 0.33, "ms": 300})),  # analog face
    (2.5, lambda: tap(0.130, 0.500)),            # Lap
    (1.5, lambda: None),
]


async def capture(frames: list, stop: asyncio.Event):
    async with aiohttp.ClientSession() as s, s.ws_connect(BASE.replace("http", "ws") + "/ws") as ws:
        async for msg in ws:
            if msg.type == aiohttp.WSMsgType.BINARY:
                frames.append((time.monotonic(), msg.data))
            if stop.is_set():
                break


async def drive(stop: asyncio.Event):
    loop = asyncio.get_running_loop()
    for delay, action in SCRIPT:
        await asyncio.sleep(delay)
        await loop.run_in_executor(None, action)
    stop.set()


def rounded(size, radius):
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius, fill=255)
    return mask


def render(frames):
    raw = OUT / "frames"
    shutil.rmtree(raw, ignore_errors=True)
    raw.mkdir(parents=True)
    W, H, ph = 1080, 1350, 1210          # 4:5 canvas, phone height
    first = Image.open(__import__("io").BytesIO(frames[0][1]))
    pw = round(first.width * ph / first.height) // 2 * 2
    mask = rounded((pw, ph), round(pw * 0.13))
    bg = Image.new("RGB", (W, H), (13, 14, 16))
    d = ImageDraw.Draw(bg)
    x0, y0 = (W - pw) // 2, (H - ph) // 2
    d.rounded_rectangle([x0 - 9, y0 - 9, x0 + pw + 8, y0 + ph + 8], round(pw * 0.13) + 9, fill=(5, 5, 6), outline=(58, 61, 67), width=3)
    t0, fps, n = frames[0][0], 30, 0
    end = frames[-1][0]
    j = 0
    t = t0
    while t <= end:                       # resample to constant 30 fps (repeat newest frame)
        while j + 1 < len(frames) and frames[j + 1][0] <= t:
            j += 1
        img = Image.open(__import__("io").BytesIO(frames[j][1])).convert("RGB").resize((pw, ph), Image.LANCZOS)
        canvas = bg.copy()
        canvas.paste(img, (x0, y0), mask)
        canvas.save(raw / f"{n:05d}.jpg", quality=92)
        n += 1
        t += 1 / fps
    mp4, gif = OUT / "demo.mp4", OUT / "demo.gif"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", str(raw / "%05d.jpg"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart", str(mp4)], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), "-vf",
                    "fps=15,scale=480:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=4",
                    str(gif)], check=True)
    print(f"{n} frames -> {mp4} ({mp4.stat().st_size // 1024} KB), {gif} ({gif.stat().st_size // 1024} KB)")


async def main():
    frames, stop = [], asyncio.Event()
    await asyncio.gather(capture(frames, stop), drive(stop))
    render(frames)


asyncio.run(main())
