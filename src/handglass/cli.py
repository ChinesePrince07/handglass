"""handglass command line: start the mirror, check the setup, or script the phone."""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

from . import __version__

DEFAULT_PORT = int(os.environ.get("HANDGLASS_PORT", "7417"))

HELP = f"""Handglass {__version__}: your iPhone, on your Windows PC.

  handglass                    open the mirror window
  handglass start [options]    same, with options (see handglass start -h)
  handglass doctor             check every requirement and say what to fix
  handglass start --host IP    connect straight to the iPhone, e.g. over Tailscale
  handglass release            free the iPhone's camera if an older Handglass left it blocked

Scripting (Handglass must be running; coordinates are screenshot pixels or 0-1 fractions):
  handglass status             connection state and screen size
  handglass shot [FILE.png]    save a full-resolution screenshot
  handglass tap X Y            tap a point
  handglass swipe X1 Y1 X2 Y2 [MS]
  handglass type "TEXT"        type ASCII text on the iPhone keyboard
  handglass press BUTTON       home, lock, volume-up, volume-down, mute, siri
  handglass keys COMBO         key combination, e.g. "cmd+a", "cmd+c", "cmd+shift+z", "cmd+left"
  handglass clipboard [TEXT]   print the iPhone clipboard, or set it
  handglass apps [FILTER]      list installed apps
  handglass launch APP         open an app by name or bundle id
"""


# ----- talking to a running Handglass -----

def api(method: str, path: str, payload: dict | None = None, port: int = DEFAULT_PORT, raw: bool = False):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
    except urllib.error.HTTPError as exc:
        sys.exit(f"handglass: {exc.read().decode(errors='replace') or exc.reason}")
    except urllib.error.URLError:
        sys.exit("handglass: not running. Start it first: handglass start --no-window")
    if raw:
        return body
    try:
        return json.loads(body or b"null")
    except ValueError:  # the device side answers some requests with plain text
        return body.decode(errors="replace").strip() or "ok"


def wait_live(port: int, timeout: float = 30) -> dict:
    deadline = time.time() + timeout
    while True:
        status = api("GET", "/api/status", port=port)
        if status.get("state") == "live" or time.time() > deadline:
            return status
        time.sleep(0.5)


# ----- the window -----

def open_window(url: str) -> None:
    """Open the viewer as a borderless app window (Edge/Chrome --app), else a browser tab."""
    # Edge, then Chrome, each in system-wide and per-user installs (any channel).
    roots = [os.environ.get(v, "") for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
    names = [r"Microsoft\Edge\Application\msedge.exe", r"Microsoft\Edge Beta\Application\msedge.exe",
             r"Google\Chrome\Application\chrome.exe", r"Google\Chrome Beta\Application\chrome.exe",
             r"Google\Chrome SxS\Application\chrome.exe", r"BraveSoftware\Brave-Browser\Application\brave.exe"]
    linux = ["microsoft-edge", "google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "brave-browser"]
    candidates = [shutil.which("msedge"), shutil.which("chrome")] + [shutil.which(n) for n in linux] + \
                 [os.path.join(r, n) for n in names for r in roots if r]
    for exe in candidates:
        if exe and Path(exe).exists():
            profile = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Handglass" / "window"
            subprocess.Popen([exe, f"--app={url}", "--window-size=480,980",
                              f"--user-data-dir={profile}", "--no-first-run",
                              "--no-default-browser-check"],
                             creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
            return
    webbrowser.open(url)


def start(args: argparse.Namespace) -> None:
    from aiohttp import web

    from .server import Mirror, build_app

    if args.lan and not args.password:
        sys.exit("handglass: --lan needs --password so nobody else on the network can control your phone")
    url = f"http://127.0.0.1:{args.port}/"
    try:  # already running? just bring up another window
        urllib.request.urlopen(url + "api/status", timeout=1).read()
        if not args.no_window:
            open_window(url)
        print(f"Handglass is already running at {url}")
        return
    except (urllib.error.URLError, OSError):
        pass
    from .engine import data_dir, use_remote_host
    use_remote_host(args.host)
    log_args = {"filename": data_dir() / "logs" / "handglass.log"} if args.app else {}
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S", **log_args)
    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)
    host = "0.0.0.0" if args.lan else "127.0.0.1"
    mirror = Mirror(fps=args.fps, max_height=args.max_height, quality=args.quality, password=args.password)
    mirror.exit_when_closed = args.app
    app = build_app(mirror)
    print(f"Handglass {__version__} running at {url}  (Ctrl+C to quit)")
    if not args.no_window:
        app.on_startup.append(lambda _app: _later(open_window, url))
    web.run_app(app, host=host, port=args.port, print=None, handle_signals=True)


def _later(fn, *a):
    import asyncio

    async def go():
        await asyncio.sleep(0.4)
        fn(*a)
    asyncio.get_running_loop().create_task(go())
    return asyncio.sleep(0)


# ----- doctor -----

def doctor(args: argparse.Namespace) -> None:
    from .engine import run_pmd

    if args.host:
        return doctor_remote(args.host)
    ok = True

    def line(passed: bool, text: str, fix: str = "") -> None:
        nonlocal ok
        ok &= passed
        print(f"  {'OK ' if passed else 'FIX'}  {text}")
        if fix and not passed:
            print(f"       -> {fix}")

    print(f"Handglass {__version__} doctor\n")
    if sys.platform == "win32":
        # iTunes installs a Windows service; the Store's Apple Devices app runs a background process.
        service = subprocess.run(["sc", "query", "Apple Mobile Device Service"], capture_output=True, text=True)
        procs = subprocess.run(["tasklist", "/FI", "IMAGENAME eq AppleMobileDeviceProcess.exe"],
                               capture_output=True, text=True)
        running = "RUNNING" in service.stdout or "AppleMobileDeviceProcess" in procs.stdout
        line(running, "Apple's iPhone driver is running",
             "Install Apple Devices from the Microsoft Store (or iTunes), then reconnect the iPhone.")
    else:  # Linux: USB goes through usbmuxd
        line(Path("/var/run/usbmuxd").exists(), "usbmuxd (the iPhone USB service) is running",
             "Install and start it: sudo apt install usbmuxd (Fedora: sudo dnf install usbmuxd), then replug the "
             "iPhone. No USB? Use a direct connection instead: handglass doctor --host <iphone-ip>")
    found = run_pmd("usbmux", "list", timeout=30)
    try:
        devices = json.loads(found.stdout or "[]")
    except ValueError:
        devices = []
    line(bool(devices), "iPhone found" + (f": {devices[0].get('DeviceName')} "
                                         f"(iOS {devices[0].get('ProductVersion')}, {devices[0].get('ConnectionType')})"
                                         if devices else ""),
         "Plug the iPhone in with a cable, unlock it and tap Trust. Wi-Fi works after that.")
    if not devices:
        print("\nFix the item above and run handglass doctor again.")
        return
    version = devices[0].get("ProductVersion", "0")
    line(int(version.split(".")[0]) >= 27, f"iOS {version} supports screen mirroring",
         "Update the iPhone to iOS 27 or later (Settings > General > Software Update).")
    mode = run_pmd("amfi", "developer-mode-status", timeout=30)
    line("true" in mode.stdout.lower(), "Developer Mode is on",
         "On the iPhone: Settings > Privacy & Security > Developer Mode > On, then restart. "
         "If the switch is missing, run: handglass doctor --reveal")
    mount = run_pmd("mounter", "auto-mount", timeout=180)
    line(mount.returncode == 0, "Developer tools are mounted on the iPhone",
         (mount.stderr or mount.stdout).strip().splitlines()[-1:][0] if (mount.stderr or mount.stdout).strip() else
         "Keep the iPhone unlocked and connected, then run handglass doctor again.")
    probe = run_pmd("developer", "core-device", "list-apps", timeout=90)
    line(probe.returncode == 0, "iPhone answers developer requests",
         "Unlock the iPhone and keep it awake while you run Handglass.")
    print("\nAll good: run handglass to open the mirror." if ok else "\nFix the items marked FIX, then try again.")


def doctor_remote(host: str) -> None:
    """Checks for a direct connection (Tailscale or another VPN) instead of USB/Wi-Fi discovery."""
    import socket

    from .engine import run_pmd, use_remote_host

    print(f"Handglass {__version__} doctor (direct connection to {host})\n")
    records = list((Path.home() / ".pymobiledevice3").glob("remote_*.plist"))
    rows = [(bool(records), "This PC has a network pairing for the iPhone",
             "Use Handglass once at home (cable or same Wi-Fi). That creates it.")]
    name, _, port = host.partition(":")
    try:
        socket.create_connection((name, int(port or 49152)), timeout=5).close()
        reachable = True
    except OSError:
        reachable = False
    rows.append((reachable, f"iPhone answers at {name}:{port or 49152}",
                 "Turn Tailscale on for the PC and the iPhone, and keep the iPhone awake. "
                 "Find its address with: tailscale status"))
    if records and reachable:
        use_remote_host(host)
        probe = run_pmd("developer", "core-device", "list-apps", timeout=90)
        rows.append((probe.returncode == 0, "iPhone accepts developer requests over this connection",
                     "Unlock the iPhone. If it still fails, connect once at home and try again."))
    for passed, text, fix in rows:
        print(f"  {'OK ' if passed else 'FIX'}  {text}")
        if not passed:
            print(f"       -> {fix}")
    print(f"\nAll good: handglass start --host {host}" if all(r[0] for r in rows)
          else "\nFix the items marked FIX, then try again.")


def release(args: argparse.Namespace) -> None:
    """Open and cleanly close one device session, freeing an iPhone left blocked by an old hard kill."""
    import asyncio

    import aiohttp

    from .engine import Engine, use_remote_host

    try:
        urllib.request.urlopen(f"http://127.0.0.1:{args.port}/api/status", timeout=3).close()
        running = True
    except urllib.error.HTTPError:
        running = True  # answering (e.g. password-protected)
    except (urllib.error.URLError, OSError):
        running = False
    if running:
        sys.exit(f"handglass: Handglass is running on port {args.port} and owns the iPhone. Close it first; "
                 "it releases the iPhone when it closes.")
    use_remote_host(args.host)

    async def go() -> bool:
        engine = Engine()
        await engine.start()
        try:
            async with aiohttp.ClientSession() as session:
                return await engine.wait_ready(session, 45) is not None
        finally:
            await engine.stop()

    if not asyncio.run(go()):
        sys.exit("handglass: could not reach the iPhone. Run `handglass doctor` to find out why.")
    print("Released the iPhone's screen-sharing session.")


def reveal(_: argparse.Namespace) -> None:
    from .engine import run_pmd
    result = run_pmd("amfi", "reveal-developer-mode", timeout=60)
    print("The Developer Mode switch is now visible on the iPhone: Settings > Privacy & Security."
          if result.returncode == 0 else result.stderr.strip()[-300:])


# ----- entry point -----

def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in ("-h", "--help", "help"):
        print(HELP)
        return
    if argv and argv[0] in ("-V", "--version"):
        print(__version__)
        return
    if not argv or argv[0].startswith("-"):
        argv = ["start", *argv]
    parser = argparse.ArgumentParser(prog="handglass", add_help=True)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("start", help="open the mirror")
    p.add_argument("--port", type=int, default=DEFAULT_PORT)
    p.add_argument("--no-window", action="store_true", help="run headless (for scripts and AI agents)")
    p.add_argument("--fps", type=int, default=60, help="max frames per second sent to the viewer (default 60)")
    p.add_argument("--max-height", type=int, default=0, help="cap the picture height in pixels (default 0 = full resolution)")
    p.add_argument("--quality", type=int, default=85, help="JPEG quality 40-95 (default 85)")
    p.add_argument("--lan", action="store_true", help="allow other devices on your network (needs --password)")
    p.add_argument("--password", help="password for --lan")
    p.add_argument("--host", default=os.environ.get("HANDGLASS_HOST"),
                   help="reach the iPhone directly at this address, e.g. its Tailscale IP (env: HANDGLASS_HOST)")
    p.add_argument("-v", "--verbose", action="store_true")
    p.add_argument("--app", action="store_true", help=argparse.SUPPRESS)  # Start-menu mode: quit with the window
    p.set_defaults(fn=start)

    d = sub.add_parser("doctor", help="check the setup")
    d.add_argument("--reveal", action="store_true", help="make the Developer Mode switch appear on the iPhone")
    d.add_argument("--host", default=os.environ.get("HANDGLASS_HOST"), help="check a direct (Tailscale) connection")
    d.set_defaults(fn=lambda a: reveal(a) if a.reveal else doctor(a))

    r = sub.add_parser("release", help="free an iPhone whose camera stays blocked after an older Handglass")
    r.add_argument("--port", type=int, default=DEFAULT_PORT, help="refuse if Handglass is running on this port")
    r.add_argument("--host", default=os.environ.get("HANDGLASS_HOST"), help="reach the iPhone at this address")
    r.set_defaults(fn=release)

    sub.add_parser("status").set_defaults(fn=lambda a: print(json.dumps(api("GET", "/api/status"), indent=2)))

    s = sub.add_parser("shot")
    s.add_argument("file", nargs="?", default=f"iphone-{time.strftime('%Y%m%d-%H%M%S')}.png")
    s.set_defaults(fn=lambda a: (Path(a.file).write_bytes(api("GET", "/api/screenshot", raw=True)),
                                 print(f"saved {Path(a.file).resolve()}")))

    t = sub.add_parser("tap")
    t.add_argument("x", type=float)
    t.add_argument("y", type=float)
    t.set_defaults(fn=lambda a: print(api("POST", "/api/tap", {"x": a.x, "y": a.y})))

    w = sub.add_parser("swipe")
    for name in ("x1", "y1", "x2", "y2"):
        w.add_argument(name, type=float)
    w.add_argument("ms", type=float, nargs="?", default=250)
    w.set_defaults(fn=lambda a: print(api("POST", "/api/swipe", vars(a) | {"fn": None})))

    k = sub.add_parser("type")
    k.add_argument("text")
    k.set_defaults(fn=lambda a: print(api("POST", "/api/type", {"text": a.text})))

    kc = sub.add_parser("keys", help='press a key combination, e.g. "cmd+a", "cmd+c", "cmd+shift+z"')
    kc.add_argument("combo")
    kc.set_defaults(fn=lambda a: print(api("POST", "/api/keys", {"combo": a.combo})))

    cb = sub.add_parser("clipboard", help="print the iPhone clipboard, or set it to TEXT")
    cb.add_argument("text", nargs="?")
    cb.set_defaults(fn=lambda a: print(api("POST", "/api/device/clipboard", {"text": a.text}) if a.text is not None
                                       else (api("GET", "/api/device/clipboard") or {}).get("text") or ""))

    b = sub.add_parser("press")
    b.add_argument("button", choices=("home", "lock", "volume-up", "volume-down", "mute", "siri"))
    b.set_defaults(fn=lambda a: print(api("POST", "/api/device/button", {"name": a.button, "state": "press"})))

    a = sub.add_parser("apps")
    a.add_argument("filter", nargs="?", default="")
    a.set_defaults(fn=lambda a: [print(f"{x['name']:<32} {x['bundle']}") for x in api("GET", "/api/apps")
                                 if a.filter.lower() in f"{x['name']} {x['bundle']}".lower()])

    l = sub.add_parser("launch")
    l.add_argument("app")
    l.set_defaults(fn=lambda a: print(api("POST", "/api/launch", {"app": a.app})))

    args = parser.parse_args(argv)
    args.fn(args)


def app_main() -> None:
    """Entry point for the Start menu shortcut (no console window)."""
    main(["start", "--app"])


if __name__ == "__main__":
    main()
