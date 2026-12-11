"""The Handglass app server: decodes the iPhone stream on the PC and serves the viewer.

    iPhone --(pymobiledevice3, HEVC)--> Engine (loopback) --> decoder thread (PyAV)
        --> JPEG frames --> WebSocket --> browser <canvas>
    browser clicks/keys --> /api/* --> Engine --> iPhone touch / buttons / keyboard
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import hmac
import io
import json
import logging
import os
import queue
import struct
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from importlib import resources

import aiohttp
import av
from aiohttp import web
from PIL import Image

from . import __version__, keys
from .engine import Engine, remote_host, run_pmd

log = logging.getLogger("handglass")

# /stream.bin message types (see pymobiledevice3 screen_stream): 4-byte length, 1-byte type, payload.
KEY, DELTA, KEY_RESET, CONFIG, ROTATION, ONLINE = range(6)


async def _quiet(coro) -> None:
    """Fire-and-forget send to a viewer that may already be gone."""
    with contextlib.suppress(ConnectionError, aiohttp.ClientConnectionResetError):
        await coro


class Decoder(threading.Thread):
    """Decodes every HEVC access unit (reference frames need all of them) and encodes JPEGs
    for viewers at most `fps` times per second. Runs off the event loop."""

    def __init__(self, on_jpeg, fps: int = 60, max_height: int = 0, quality: int = 85, workers: int = 3) -> None:
        super().__init__(daemon=True, name="handglass-decoder")
        self.inbox: queue.Queue = queue.Queue(maxsize=240)
        self.on_jpeg = on_jpeg
        self.interval = 1.0 / fps
        self._due = 0.0
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="handglass-jpeg")
        self._slots = threading.Semaphore(workers)
        self._order = threading.Lock()
        self._seq = self._published = 0
        self.decoded = 0
        self.encode_ms = 0.0  # moving average, for status
        self.max_height = max_height
        self.quality = quality
        self.ctx: av.CodecContext | None = None
        self.latest: av.VideoFrame | None = None
        self.size = (0, 0)
        self._got_key = False

    def configure(self, description: bytes) -> None:
        self.inbox.put(("config", description))

    def feed(self, kind: int, data: bytes) -> None:
        try:
            self.inbox.put_nowait(("frame", (kind, data)))
        except queue.Full:  # fell far behind: drop and wait for the next keyframe
            with contextlib.suppress(queue.Empty):
                while True:
                    self.inbox.get_nowait()
            self.inbox.put(("resync", None))

    def run(self) -> None:
        while True:
            op, payload = self.inbox.get()
            if op == "stop":
                return
            if op == "config":
                self.ctx = av.CodecContext.create("hevc", "r")
                self.ctx.extradata = payload
                self.ctx.thread_type = "AUTO"
                self._got_key = False
                continue
            if op == "resync":
                self._got_key = False
                continue
            kind, data = payload
            if kind in (KEY, KEY_RESET):
                self._got_key = True
            if not self._got_key or self.ctx is None:
                continue
            try:
                frames = self.ctx.decode(av.Packet(data))
            except av.error.FFmpegError as exc:
                log.debug("decode error: %s; waiting for next keyframe", exc)
                self._got_key = False
                continue
            for frame in frames:
                self.latest = frame
                self.size = (frame.width, frame.height)
                self.decoded += 1
                now = time.monotonic()
                # Encode on a small thread pool (JPEG + colour conversion release the GIL), so
                # full resolution keeps up at 60 fps. A busy pool means drop this frame, not queue it.
                # fps cap as a budget, not a gap: decoder threads hand frames over in pairs,
                # and a minimum gap would drop every second one.
                if now >= self._due and self._slots.acquire(blocking=False):
                    self._due = max(self._due, now - self.interval) + self.interval
                    self._seq += 1
                    self._pool.submit(self._encode_job, frame, self._seq)

    def _encode_job(self, frame: av.VideoFrame, seq: int) -> None:
        t0 = time.perf_counter()
        try:
            data = self.encode(frame)
            self.encode_ms = self.encode_ms * 0.9 + (time.perf_counter() - t0) * 100
        except Exception:  # noqa: BLE001 -- one bad frame must not kill the stream
            log.exception("encode failed")
            return
        finally:
            self._slots.release()
        with self._order:
            if seq <= self._published:  # a newer frame already went out
                return
            self._published = seq
        self.on_jpeg(data)

    def encode(self, frame: av.VideoFrame) -> bytes:
        w, h = frame.width, frame.height
        if self.max_height and h > self.max_height:
            w, h = round(w * self.max_height / h) // 2 * 2, self.max_height
        image = frame.to_image(width=w, height=h)
        out = io.BytesIO()
        image.save(out, "JPEG", quality=self.quality, optimize=False)
        return out.getvalue()

    def png(self) -> bytes | None:
        frame = self.latest
        if frame is None:
            return None
        out = io.BytesIO()
        frame.to_image().save(out, "PNG")
        return out.getvalue()


class Mirror:
    def __init__(self, *, fps: int, max_height: int, quality: int, password: str | None) -> None:
        self.engine = Engine()
        self.decoder = Decoder(self._on_jpeg, fps=fps, max_height=max_height, quality=quality)
        self.password = password
        self.session: aiohttp.ClientSession | None = None
        self.loop: asyncio.AbstractEventLoop | None = None
        self.state = {"state": "starting", "message": "Starting Handglass...", "rotation": 0,
                      "width": 0, "height": 0, "version": __version__}
        self.jpeg: bytes = b""
        self.seq = 0
        self.new_frame = asyncio.Event()
        self.clients: set[web.WebSocketResponse] = set()
        self.frames = 0
        self.rates = {"sourceFps": 0, "fps": 0}
        self.silent_since = 0.0
        self.had_viewer = False
        self.last_viewer_left = 0.0
        self.exit_when_closed = False
        self._tasks: list[asyncio.Task] = []

    # ----- device side -----

    def _on_jpeg(self, data: bytes) -> None:  # decoder thread
        assert self.loop is not None
        self.loop.call_soon_threadsafe(self._publish, data)

    def _publish(self, data: bytes) -> None:
        self.jpeg = data
        self.seq += 1
        self.frames += 1
        if self.state["state"] != "live":
            self.set_state(state="live", message="")
            # The device opens its input channel lazily and drops the first event that
            # triggers it; a lone touch release wakes it without touching anything.
            asyncio.ensure_future(self._warm_input())
        self.new_frame.set()
        self.new_frame = asyncio.Event()

    def set_state(self, **changes) -> None:
        self.state.update(changes)
        message = json.dumps({"type": "status", **self.state})
        for ws in list(self.clients):
            if not ws.closed:
                asyncio.ensure_future(_quiet(ws.send_str(message)))

    async def supervise(self) -> None:
        """Keep the device engine and the stream alive; recover from unplugging, sleep and errors."""
        backoff = 2.0
        while True:
            if not self.engine.alive():
                self.set_state(state="connecting", message="Looking for your iPhone...")
                await self.engine.start()
            config = await self.engine.wait_ready(self.session)
            if config is None:
                self.set_state(state="offline", message=self.engine.explain_failure())
                await self.engine.stop()
                await asyncio.sleep(backoff)
                backoff = min(backoff * 1.5, 15)
                continue
            backoff = 2.0
            self._apply_config(config)
            try:
                await self._read_stream()
            except (aiohttp.ClientError, asyncio.TimeoutError, ConnectionError) as exc:
                log.info("stream interrupted: %s", exc)
            if self.engine.alive():  # the engine restarted its stream: reattach quietly
                await asyncio.sleep(0.3)
            else:
                self.set_state(state="offline", message=self.engine.explain_failure())
                await asyncio.sleep(backoff)

    def _apply_config(self, config: dict) -> None:
        self.decoder.configure(base64.b64decode(config["description"]))
        display = config.get("display") or {}
        self.set_state(width=display.get("width", 0), height=display.get("height", 0),
                       rotation=display.get("rotation", self.state["rotation"]))

    async def _read_stream(self) -> None:
        timeout = aiohttp.ClientTimeout(total=None, sock_read=20)
        async with self.session.get(self.engine.base + "/stream.bin", timeout=timeout) as resp:
            if resp.status != 200:
                raise ConnectionError(f"stream answered {resp.status}")
            if self.state["state"] != "live":
                self.set_state(state="connecting", message="Waiting for the first frame...")
            buf = bytearray()
            async for chunk in resp.content.iter_any():
                buf += chunk
                while len(buf) >= 4:
                    (length,) = struct.unpack_from(">I", buf)
                    if len(buf) < 4 + length:
                        break
                    kind, data = buf[4], bytes(buf[5:4 + length])
                    del buf[:4 + length]
                    if kind == CONFIG:
                        self._apply_config(json.loads(data))
                    elif kind == ROTATION:
                        self.set_state(rotation=json.loads(data).get("rotation", 0))
                    elif kind == ONLINE:
                        info = json.loads(data)
                        if not info.get("online", True):
                            self.silent_since = self.silent_since or time.monotonic()
                            self.set_state(state="connecting", message="Waiting for the iPhone... "
                                           "Keep it awake; on Wi-Fi or cellular this can take a few seconds.")
                        else:
                            self.silent_since = 0.0
                        if info.get("online", True) and self.state["state"] == "connecting" and self.frames:
                            self.set_state(state="live", message="")
                    else:
                        self.decoder.feed(kind, data)

    async def _warm_input(self) -> None:
        with contextlib.suppress(Exception):
            # Not /key: that registers a hardware keyboard and iOS hides its on-screen one.
            await self.device("/touch", b'{"type": "release", "x": 0, "y": 0}')

    async def device(self, path: str, body: bytes | None = None, method: str = "POST"):
        """Forward a request to the engine; returns (status, body bytes)."""
        if not self.engine.alive():
            raise web.HTTPServiceUnavailable(text="iPhone not connected")
        async with self.session.request(method, self.engine.base + path, data=body,
                                        headers={"Content-Type": "application/json"},
                                        timeout=aiohttp.ClientTimeout(total=30)) as r:
            return r.status, await r.read()

    async def start(self, app: web.Application) -> None:
        self.loop = asyncio.get_running_loop()
        self.session = aiohttp.ClientSession()
        self.decoder.start()
        self._tasks.append(asyncio.create_task(self.supervise()))
        self._tasks.append(asyncio.create_task(self._measure()))
        if self.exit_when_closed:
            self._tasks.append(asyncio.create_task(self._exit_when_closed()))

    async def _measure(self) -> None:
        """Frames per second from the iPhone (decoded) and to viewers (sent), over the last second."""
        last = (self.decoder.decoded, self.frames)
        while True:
            await asyncio.sleep(1)
            now = (self.decoder.decoded, self.frames)
            self.rates = {"sourceFps": now[0] - last[0], "fps": now[1] - last[1]}
            last = now
            # Silent too long: the engine's tunnel is dead (e.g. the phone moved from cellular to
            # Wi-Fi), and its own stream restarts reuse it. A fresh engine opens a new tunnel.
            if self.silent_since and time.monotonic() - self.silent_since > 30:
                log.info("iPhone silent for 30 s; restarting the device engine")
                self.silent_since = 0.0
                await self.engine.stop()

    async def _exit_when_closed(self) -> None:
        """App mode: quit a few seconds after the last window closes (a reload reconnects in time)."""
        while True:
            await asyncio.sleep(2)
            if self.had_viewer and not self.clients and time.monotonic() - self.last_viewer_left > 8:
                logging.getLogger("handglass").info("window closed; quitting")
                await self.engine.stop()
                os._exit(0)

    async def stop(self, app: web.Application) -> None:
        for task in self._tasks:
            task.cancel()
        self.decoder.inbox.put(("stop", None))
        for ws in list(self.clients):
            await ws.close()
        await self.engine.stop()
        if self.session:
            await self.session.close()


# ----- HTTP -----

def build_app(mirror: Mirror) -> web.Application:
    static = resources.files("handglass") / "web"

    @web.middleware
    async def guard(request: web.Request, handler):
        # A web page on another site must not drive the phone through this port.
        origin = request.headers.get("Origin")
        if origin not in (None, "null") and urllib.parse.urlsplit(origin).netloc.lower() != request.host.lower():
            raise web.HTTPForbidden(text="cross-origin request refused")
        if mirror.password:
            auth = request.headers.get("Authorization", "")
            ok = False
            if auth.startswith("Basic "):
                with contextlib.suppress(ValueError, UnicodeDecodeError):
                    given = base64.b64decode(auth[6:]).decode().partition(":")[2]
                    ok = hmac.compare_digest(given.encode(), mirror.password.encode())
            if not ok:
                raise web.HTTPUnauthorized(headers={"WWW-Authenticate": 'Basic realm="Handglass"'})
        try:
            return await handler(request)
        except (KeyError, TypeError, json.JSONDecodeError) as exc:  # malformed client input
            raise web.HTTPBadRequest(text=f"bad request: missing or invalid {exc}") from exc

    async def page(request: web.Request) -> web.Response:
        name = request.match_info.get("name") or "index.html"
        if "/" in name or name.startswith("."):
            raise web.HTTPNotFound()
        item = static / name
        if not item.is_file():
            raise web.HTTPNotFound()
        types = {".html": "text/html", ".js": "text/javascript", ".css": "text/css",
                 ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon"}
        ctype = types.get("." + name.rsplit(".", 1)[-1], "application/octet-stream")
        return web.Response(body=item.read_bytes(), content_type=ctype,
                            headers={"Cache-Control": "no-cache"})

    async def status(request: web.Request) -> web.Response:
        w, h = mirror.decoder.size
        return web.json_response({**mirror.state, "frameWidth": w, "frameHeight": h,
                                  "framesSent": mirror.frames, **mirror.rates, "encodeMs": round(mirror.decoder.encode_ms, 1), "viewers": len(mirror.clients),
                                  "connection": remote_host() or "usb-or-wifi"})

    async def socket(request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(heartbeat=20, max_msg_size=1 << 20)
        await ws.prepare(request)
        mirror.clients.add(ws)
        await ws.send_str(json.dumps({"type": "status", **mirror.state}))
        sent = 0

        async def pump() -> None:
            nonlocal sent
            while not ws.closed:
                if mirror.seq == sent:
                    await mirror.new_frame.wait()
                    continue
                sent = mirror.seq
                try:
                    await ws.send_bytes(mirror.jpeg)  # a slow viewer just skips to the newest frame
                except (ConnectionError, aiohttp.ClientConnectionResetError):
                    return  # viewer went away mid-send

        task = asyncio.create_task(pump())
        mirror.had_viewer = True
        try:
            async for _ in ws:  # viewers send nothing; this keeps the socket open
                pass
        finally:
            task.cancel()
            mirror.clients.discard(ws)
            mirror.last_viewer_left = time.monotonic()
        return ws

    async def forward(request: web.Request) -> web.Response:
        path = "/" + request.match_info["what"]
        body = await request.read() if request.method == "POST" else None
        code, data = await mirror.device(path, body, request.method)
        return web.Response(status=code, body=data, content_type="application/json")

    def to_hid(value, extent: int) -> int:
        value = float(value)
        fraction = value if value <= 1 else value / max(extent, 1)
        if not 0 <= fraction <= 1:
            raise web.HTTPBadRequest(text=f"coordinate {value} is off the screen")
        return round(fraction * 65535)

    async def tap(request: web.Request) -> web.Response:
        data = await request.json()
        w, h = mirror.decoder.size
        x, y = to_hid(data["x"], w), to_hid(data["y"], h)
        # press + release like a finger; the engine's own "tap" stops working after a session restart
        await mirror.device("/touch", json.dumps({"type": "contact", "x": x, "y": y}).encode())
        await asyncio.sleep(0.06)
        await mirror.device("/touch", json.dumps({"type": "release", "x": x, "y": y}).encode())
        return web.json_response({"ok": True, "x": x, "y": y})

    async def swipe(request: web.Request) -> web.Response:
        data = await request.json()
        w, h = mirror.decoder.size
        x1, y1 = to_hid(data["x1"], w), to_hid(data["y1"], h)
        x2, y2 = to_hid(data["x2"], w), to_hid(data["y2"], h)
        steps = 12
        pause = max(float(data.get("ms", 250)), 50) / 1000 / steps
        for i in range(steps + 1):
            t = i / steps
            point = {"type": "contact", "x": round(x1 + (x2 - x1) * t), "y": round(y1 + (y2 - y1) * t)}
            await mirror.device("/touch", json.dumps(point).encode())
            await asyncio.sleep(pause)
        await mirror.device("/touch", json.dumps({"type": "release", "x": x2, "y": y2}).encode())
        return web.json_response({"ok": True})

    async def type_text(request: web.Request) -> web.Response:
        text = (await request.json())["text"]
        try:
            states = keys.chords(text)
        except ValueError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc
        for state in states:
            await mirror.device("/key", json.dumps({"usages": state}).encode())
            await asyncio.sleep(0.02)
        return web.json_response({"ok": True, "typed": len(text)})

    async def press_keys(request: web.Request) -> web.Response:
        """Press a key combination like "cmd+a" (Command = the iPhone's ⌘) and release it."""
        spec = (await request.json())["combo"]
        try:
            usages = keys.combo(spec)
        except ValueError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc
        for state in keys.press(usages):
            await mirror.device("/key", json.dumps({"usages": state}).encode())
            await asyncio.sleep(0.04)
        return web.json_response({"ok": True, "combo": spec})

    async def screenshot(request: web.Request) -> web.Response:
        png = await asyncio.to_thread(mirror.decoder.png)
        if png is None:
            raise web.HTTPServiceUnavailable(text="no frame yet")
        return web.Response(body=png, content_type="image/png",
                            headers={"Content-Disposition": f'inline; filename="iphone-{time.strftime("%Y%m%d-%H%M%S")}.png"'})

    async def apps(request: web.Request) -> web.Response:
        result = await asyncio.to_thread(run_pmd, "developer", "core-device", "list-apps")
        if result.returncode:
            raise web.HTTPBadGateway(text=result.stderr[-300:])
        listed = [{"name": a.get("name"), "bundle": a.get("bundleIdentifier")}
                  for a in json.loads(result.stdout) if not a.get("isHidden")]
        return web.json_response(sorted(listed, key=lambda a: (a["name"] or "").lower()))

    async def launch(request: web.Request) -> web.Response:
        wanted = (await request.json())["app"].strip()
        bundle = wanted
        if "." not in wanted:  # a display name: look it up
            listed = json.loads((await apps(request)).text)
            match = [a for a in listed if (a["name"] or "").lower() == wanted.lower()] or \
                    [a for a in listed if wanted.lower() in (a["name"] or "").lower()]
            if not match:
                raise web.HTTPNotFound(text=f"no app named {wanted!r}")
            bundle = match[0]["bundle"]
        result = await asyncio.to_thread(run_pmd, "developer", "core-device", "launch-application", bundle)
        if result.returncode:
            raise web.HTTPBadGateway(text=result.stderr[-300:])
        return web.json_response({"ok": True, "launched": bundle})

    app = web.Application(middlewares=[guard], client_max_size=8 << 20)
    app.router.add_get("/", page)
    app.router.add_get("/static/{name}", page)
    app.router.add_get("/ws", socket)
    app.router.add_get("/api/status", status)
    app.router.add_get("/api/screenshot", screenshot)
    app.router.add_get("/api/apps", apps)
    app.router.add_post("/api/tap", tap)
    app.router.add_post("/api/swipe", swipe)
    app.router.add_post("/api/type", type_text)
    app.router.add_post("/api/keys", press_keys)
    app.router.add_post("/api/launch", launch)
    app.router.add_route("*", "/api/device/{what:(touch|button|key|clipboard|rotate)}", forward)
    app.on_startup.append(mirror.start)
    app.on_cleanup.append(mirror.stop)
    return app
