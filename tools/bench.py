"""Benchmark the per-frame cost of colour conversion + JPEG at several sizes (no iPhone needed)."""
import io, os, time
import av
from PIL import Image

src = Image.radial_gradient("L").resize((1328, 2896)).convert("RGB")
frame = av.VideoFrame.from_image(src).reformat(format="yuv420p")   # like a decoded HEVC frame
print("cpu threads:", os.cpu_count())
for h in (1600, 2000, 2400, 2896):
    w = round(1328 * h / 2896) // 2 * 2
    for q in (80, 90):
        t = time.perf_counter(); n = 20
        for _ in range(n):
            img = frame.to_image(width=w, height=h)
            buf = io.BytesIO(); img.save(buf, "JPEG", quality=q)
        ms = (time.perf_counter() - t) / n * 1000
        print(f"{w}x{h} q{q}: {ms:5.1f} ms/frame -> {1000/ms:5.1f} fps on 1 thread, {len(buf.getvalue())//1024} KB")
