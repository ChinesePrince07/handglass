# Handglass: notes for coding agents

Windows and Linux app that mirrors and controls an iPhone (iOS 27+). Python 3.11+, aiohttp, PyAV, pymobiledevice3.

## Layout

- `src/handglass/engine.py`: runs `pymobiledevice3 developer core-device display serve-web` on a loopback port. `--host` sets `PYMOBILEDEVICE3_REMOTEPAIRING_HOST` so every pymobiledevice3 call goes over RemotePairing (port 49152) instead of usbmux.
- `src/handglass/server.py`: reads its HEVC stream, decodes with PyAV, serves JPEG frames on `/ws` and the `/api/*` routes.
- `src/handglass/cli.py`: `handglass` commands; `--app` mode quits when the last window closes.
- `src/handglass/web/`: the viewer (plain HTML/CSS/JS, no build step).
- `skills/handglass/SKILL.md` + `.claude-plugin/`: the agent skill and Claude Code plugin.
- `install.ps1` / `install.sh`: one-line installers (uv tool + Start menu or app-menu entry). Keep install.ps1 working on Windows PowerShell 5.1 and install.sh POSIX sh.

## Develop

```powershell
uv sync --python 3.13
uv run python tools/check.py      # self-check, no iPhone needed; must print "ok"
uv run handglass start -v         # needs a connected iPhone
```

## Rules

- Keep `install.ps1` working on Windows PowerShell 5.1.
- Anything that can touch the phone stays on 127.0.0.1 unless `--lan --password` is given; keep the origin check.
- Never add code that enters a passcode or bypasses the lock screen.
- Public screenshots and videos: only screens with no personal data (Calculator, Clock).
