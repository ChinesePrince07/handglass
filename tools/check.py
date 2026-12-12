"""Self-check that needs no iPhone: key mapping, origin guard, password guard, input validation.
    python tools/check.py
"""
import asyncio
import base64
import subprocess
import sys
import time

from aiohttp.test_utils import TestClient, TestServer

from handglass import keys
from handglass.server import Mirror, build_app


async def client(password=None):
    mirror = Mirror(fps=30, max_height=1600, quality=80, password=password)
    app = build_app(mirror)
    app.on_startup.clear()  # no device engine
    app.on_cleanup.clear()
    c = TestClient(TestServer(app))
    await c.start_server()
    return c


async def main():
    assert keys.chords("aB") == [[0x04], [], [0xE1], [0xE1, 0x05], []]  # shift down first, then B

    c = await client()
    assert (await c.get("/")).status == 200
    assert (await c.get("/api/status")).status == 200
    evil = await c.post("/api/tap", json={"x": 0.5, "y": 0.5}, headers={"Origin": "https://evil.example"})
    assert evil.status == 403, evil.status
    assert (await c.post("/api/tap", json={})).status == 400                 # missing field
    assert (await c.post("/api/tap", data="not json")).status == 400         # bad JSON
    assert (await c.post("/api/type", json={"text": "é"})).status == 400    # non-ASCII
    assert (await c.post("/api/tap", json={"x": 9e9, "y": 1})).status == 400 # off screen
    assert (await c.post("/api/keys", json={"combo": "cmd+nope"})).status == 400   # bad combo
    await c.close()

    c = await client(password="s3cret")
    assert (await c.get("/api/status")).status == 401
    good = "Basic " + base64.b64encode(b"x:s3cret").decode()
    bad = "Basic " + base64.b64encode(b"x:nope").decode()
    assert (await c.get("/api/status", headers={"Authorization": bad})).status == 401
    assert (await c.get("/api/status", headers={"Authorization": good})).status == 200
    await c.close()

    # The engine's stdin watcher turns "stop" into a clean shutdown (finally blocks run).
    child = (
        "import asyncio\n"
        "from handglass.engine_main import watch_stdin\n"
        "async def main():\n"
        "    try:\n"
        "        await asyncio.Event().wait()\n"
        "    finally:\n"
        "        print('cleaned', flush=True)\n"
        "watch_stdin()\n"
        "try:\n"
        "    asyncio.run(main())\n"
        "except KeyboardInterrupt:\n"
        "    pass\n"
    )
    p = subprocess.Popen([sys.executable, "-c", child], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    time.sleep(1)  # let it reach the wait
    try:
        out, _ = p.communicate("stop\n", timeout=5)
    finally:
        p.kill()
    assert "cleaned" in out, out
    print("ok")


asyncio.run(main())
