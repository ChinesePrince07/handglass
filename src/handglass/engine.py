"""The device side: pymobiledevice3's screen-stream server, run as a private child process.

pymobiledevice3 talks to the iPhone (Apple's CoreDevice services, iOS 27+): it receives the
HEVC screen stream and sends touch, button and key events. It serves them on a loopback
port that only Handglass uses. Handglass decodes the video itself, so the browser never has
to support HEVC (most Windows PCs can't).
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import socket
import subprocess
import sys
from pathlib import Path

import aiohttp

log = logging.getLogger("handglass.engine")


def data_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    path = Path(base) / "Handglass"
    (path / "logs").mkdir(parents=True, exist_ok=True)
    return path


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


HOST_ENV = "PYMOBILEDEVICE3_REMOTEPAIRING_HOST"  # every pymobiledevice3 command we run honours it


_fallback_host = ""  # from --host: used only while the iPhone isn't on USB or the local network


def remote_host() -> str:
    """The address the current connection uses (e.g. the iPhone's Tailscale IP), else '' (USB/local Wi-Fi)."""
    return os.environ.get(HOST_ENV, "")


def use_remote_host(host: str | None) -> None:
    """Remember HOST:PORT (RemotePairing, default port 49152) as the way to reach an iPhone that is away."""
    global _fallback_host
    if host:
        _fallback_host = host
        os.environ[HOST_ENV] = host


def choose_route() -> str:
    """Prefer USB / local Wi-Fi when the iPhone is there (faster, survives network changes);
    otherwise the --host address. Returns the route name for logs and status."""
    if not _fallback_host:
        return "usb-or-wifi"
    os.environ.pop(HOST_ENV, None)
    with contextlib.suppress(subprocess.TimeoutExpired, OSError):
        if '"ConnectionType"' in run_pmd("usbmux", "list", timeout=15).stdout:
            return "usb-or-wifi"
    os.environ[HOST_ENV] = _fallback_host
    return _fallback_host


def pmd_command(*args: str) -> list[str]:
    return [sys.executable, "-m", "pymobiledevice3", *args]


def run_pmd(*args: str, timeout: float = 60) -> subprocess.CompletedProcess:
    """Run a one-shot pymobiledevice3 command and capture its output."""
    env = dict(os.environ, PYTHONUTF8="1")
    return subprocess.run(pmd_command(*args), capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, env=env,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


class Engine:
    """Starts, watches and restarts the pymobiledevice3 stream server."""

    def __init__(self) -> None:
        self.port = free_port()
        self.base = f"http://127.0.0.1:{self.port}"
        self.process: asyncio.subprocess.Process | None = None
        self.log_path = data_dir() / "logs" / "engine.log"
        self.last_error = ""

    async def start(self) -> None:
        await self.stop()
        route = await asyncio.to_thread(choose_route)
        log.info("starting device engine on port %d via %s", self.port, route)
        logfile = open(self.log_path, "ab")  # noqa: SIM115 -- owned by the child for its lifetime
        self.process = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "handglass.engine_main", "developer", "core-device", "display", "serve-web",
            "--bind", "127.0.0.1", "--http-port", str(self.port), "--no-audio",
            stdout=logfile, stderr=subprocess.STDOUT, stdin=asyncio.subprocess.PIPE,  # "stop" or EOF = clean exit
            # remote links (Tailscale, cellular) lose packets for seconds at a time: be patient
            env=dict(os.environ, PYTHONUTF8="1", **({} if not remote_host() or "HANDGLASS_STALL_SECS" in os.environ
                                                    else {"HANDGLASS_STALL_SECS": "12"})),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        logfile.close()

    def alive(self) -> bool:
        return self.process is not None and self.process.returncode is None

    def tail(self, lines: int = 40) -> str:
        try:
            return "\n".join(self.log_path.read_text("utf-8", "replace").splitlines()[-lines:])
        except OSError:
            return ""

    def explain_failure(self) -> str:
        """Turn the engine log into one sentence a person can act on."""
        text = self.tail(60).lower()
        host = remote_host()
        if "camera or microphone is in use" in text or "9022" in text:
            return ("An app on the iPhone (like Camera or Voice Memos) is using the camera or microphone. "
                    "Close it; iOS can't share the screen and use them at the same time.")
        if host and "remotepairing record" in text:
            return "This PC has no network pairing for the iPhone yet. Use Handglass once at home (cable or same Wi-Fi), then try again."
        if host:
            return (f"Can't reach the iPhone at {host}. Check Tailscale (or your VPN) is on for both the PC "
                    "and the iPhone, and keep the iPhone awake and unlocked.")
        if "no device" in text or "device not found" in text or "nodeviceconnected" in text:
            return "No iPhone found. Plug it in with a cable, unlock it and tap Trust."
        if "developer mode" in text:
            return "Turn on Developer Mode: Settings > Privacy & Security > Developer Mode, then restart the iPhone."
        if "password protected" in text or "locked" in text:
            return "Unlock your iPhone."
        if "did not answer" in text or "timed out" in text or "timeout" in text:
            return "The iPhone did not answer. Keep it awake, unlocked and on the same Wi-Fi, or use a cable."
        if "pair" in text:
            return "This PC is not paired with the iPhone yet. Plug it in by cable and tap Trust."
        if "not supported" in text or "unsupported" in text:
            return "Screen mirroring needs iOS 27 or later."
        return "Could not reach the iPhone. Run `handglass doctor` to find out why."

    async def wait_ready(self, session: aiohttp.ClientSession, timeout: float = 45) -> dict | None:
        """Wait for the stream server to publish its decoder config; None if it never does."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        while loop.time() < deadline:
            if not self.alive():
                return None
            with contextlib.suppress(aiohttp.ClientError, asyncio.TimeoutError, ValueError):
                async with session.get(self.base + "/codec", timeout=aiohttp.ClientTimeout(total=5)) as r:
                    if r.status == 200:
                        return await r.json(content_type=None)
            await asyncio.sleep(0.5)
        return None

    async def stop(self) -> None:
        if not self.alive():
            self.process = None
            return
        assert self.process is not None
        # Graceful first: the engine's own shutdown releases the iPhone's camera and microphone.
        if self.process.stdin is not None:
            with contextlib.suppress(OSError, RuntimeError):
                self.process.stdin.write(b"stop\n")
                await self.process.stdin.drain()
            with contextlib.suppress(OSError, RuntimeError):
                self.process.stdin.close()
        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.wait_for(self.process.wait(), 12)
        if not self.alive():
            log.info("device engine stopped cleanly")
            self.process = None
            return
        log.warning("device engine did not stop within 12 s; killing it")
        pid = self.process.pid
        # pymobiledevice3 holds device tunnels in child processes; end the whole tree.
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        else:
            with contextlib.suppress(ProcessLookupError):
                self.process.kill()
        with contextlib.suppress(asyncio.TimeoutError, ProcessLookupError):
            await asyncio.wait_for(self.process.wait(), 5)
        self.process = None
