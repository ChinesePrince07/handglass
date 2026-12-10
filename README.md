<div align="center">

<img src="docs/icon.png" width="104" alt="Handglass icon">

# Handglass

**Your iPhone, in a window on your Windows PC. For you and your AI agents.**

[![Windows 10 / 11](https://img.shields.io/badge/Windows-10%20%7C%2011-0b0c0e?style=flat-square&logo=windows&logoColor=white)](#install)
[![iOS 27+](https://img.shields.io/badge/iOS-27%2B-0b0c0e?style=flat-square&logo=apple&logoColor=white)](#setup-once)
[![Agent skill](https://img.shields.io/badge/agent%20skill-Claude%20Code%20%7C%20Codex%20%7C%20Cursor-0b0c0e?style=flat-square)](#use-it-with-ai-agents)
[![License: GPL-3.0](https://img.shields.io/badge/License-GPL--3.0-0b0c0e?style=flat-square)](LICENSE)

<img src="docs/demo.gif" width="400" alt="Handglass demo: 123 × 4 on the iPhone Calculator, then the Stopwatch with laps">

<sub>Real recording. <a href="docs/demo.mp4">Full-quality MP4</a></sub>

</div>

Handglass turns your iPhone into a window on your Windows PC, similar to iPhone Mirroring on Mac. View the live screen, tap by clicking, swipe by dragging, scroll with the mouse wheel, and type with the keyboard.

I built Handglass because I kept getting distracted by my phone while working on my computer. It lets me interact with my phone without picking it up, and it’s also great for automating tasks on a real device from scripts or AI agents (there’s a tiny CLI for that).

## Install

In **PowerShell**:

```powershell
irm https://raw.githubusercontent.com/ChinesePrince07/handglass/main/install.ps1 | iex
```

About a minute, no admin rights. Adds **Handglass** to the Start menu and desktop.
Manual: `uv tool install --python 3.13 git+https://github.com/ChinesePrince07/handglass`

## Setup (once)

You need Windows 10/11, an iPhone on **iOS 27+**, [Apple Devices](https://apps.microsoft.com/detail/9NP83LWLPZ9K) (or iTunes) and a cable for the first connection.

1. Plug in the iPhone, unlock it, tap **Trust**.
2. On the iPhone: **Settings → Privacy & Security → Developer Mode → On**, then restart. No switch? Run `handglass doctor --reveal`.
3. Run `handglass doctor`. Every line should say `OK`; a `FIX` line says what to do.
4. Open **Handglass** from the Start menu.
5. Optional: turn on Wi-Fi syncing in Apple Devices, then unplug.

The first time you connect a device, it needs to be over cable so you can accept the “Trust this computer?” prompt. After that, if you have Wi-Fi syncing enabled in the Apple Devices app, you can unplug the phone and it will continue working as long as both are on the same network.

## Use it

<img align="right" src="docs/clicks.gif" width="230" alt="Clicking Calculator keys in the Handglass window">

| On your PC | On the iPhone |
|---|---|
| Click / drag | Tap / swipe |
| Mouse wheel | Scroll |
| Right-click, <kbd>Ctrl</kbd>+<kbd>H</kbd> | Home |
| Type | Type (click the screen first) |
| <kbd>Ctrl</kbd>+<kbd>L</kbd> | Lock or wake |
| <kbd>Ctrl</kbd>+<kbd>Tab</kbd> | App Switcher |
| <kbd>Ctrl</kbd>+<kbd>P</kbd> | Screenshot to Downloads |
| <kbd>Ctrl</kbd>+<kbd>V</kbd> | Paste your PC clipboard |

**More** (under the phone) has volume, mute, Siri, Control Center and Notifications. Close the window to quit.

<br clear="right">

## Away from home (Tailscale)

Your phone doesn't need to be near the PC. With [Tailscale](https://tailscale.com) (or another VPN) on both, Handglass connects straight to the iPhone wherever it is.

1. Use Handglass once at home first. That pairs the PC with the phone for network use.
2. Find the iPhone's address: `tailscale status` (for example `100.64.0.7`, or its name, like `my-iphone`).
3. Check it: `handglass doctor --host 100.64.0.7`
4. Run it: `handglass start --host 100.64.0.7`

To make the Start menu app use it too, set it once: `setx HANDGLASS_HOST 100.64.0.7`

## Use it with AI agents

Install the skill so your agent knows how to drive the phone safely:

| Agent | Command |
|---|---|
| **Claude Code** | `/plugin marketplace add ChinesePrince07/handglass` then `/plugin install handglass@handglass` |
| **Codex, Cursor, Claude Code, others** | `npx skills add ChinesePrince07/handglass` |
| **Anything else** | Point it at [`skills/handglass/SKILL.md`](skills/handglass/SKILL.md) |

Then just ask. Prompts that work well:

```text
Set up Handglass on this PC (github.com/ChinesePrince07/handglass), run `handglass doctor`, and walk me through anything marked FIX.
```
```text
Use Handglass to open Settings on my iPhone and tell me the battery maximum capacity.
```
```text
Use Handglass to test my app com.example.myapp: launch it, go through onboarding, screenshot every screen, and list anything that looks broken. Stop before any sign-in or payment.
```
```text
With Handglass, open Safari on my iPhone, load https://example.com, and check that the page fits the screen with no sideways scrolling.
```

The skill makes the agent take a screenshot before and after every action. It never types passcodes and asks before sending, buying or deleting anything.

<details>
<summary><b>CLI and HTTP API</b></summary>

```powershell
handglass start --no-window        # headless; leave running
handglass status                   # state: live / connecting / asleep / offline
handglass shot screen.png          # full-resolution PNG
handglass tap 0.5 0.5              # fractions of the screen, or screenshot pixels
handglass swipe 0.5 0.75 0.5 0.3   # scroll down
handglass type "hello"             # ASCII; use the clipboard API for other text
handglass press home               # home lock volume-up volume-down mute siri
handglass launch Calculator        # name or bundle id; `handglass apps` lists them
```

HTTP on `127.0.0.1:7417`: `GET /api/status`, `GET /api/screenshot`, `GET /api/apps`, `POST /api/tap {x,y}`, `POST /api/swipe {x1,y1,x2,y2,ms}`, `POST /api/type {text}`, `POST /api/launch {app}`, `POST /api/device/button {name,state:"press"}`, `GET|POST /api/device/clipboard {text}`.
</details>

## Privacy and safety

Your iPhone streams the screen over cable or Wi-Fi, and Handglass decodes it on your PC and displays it in a simple window. No internet server involved, and by default not accessible from the network either, only from your PC.

Handglass does not unlock your phone by entering the passcode. If the device is locked or goes to sleep, it will indicate that on the screen and wait until you unlock it yourself.

Other websites can't drive your phone through it. Network access is opt-in and needs a password: `handglass start --lan --password <long-password>`.

## Troubleshooting

Start with `handglass doctor`. Then:

- **“iPhone not connected”**: unlock the phone and keep it awake; on Wi-Fi, plug the cable in once.
- **“iPhone is asleep”**: unlock it yourself; the picture comes back.
- **Wrong characters when typing**: iPhone **Settings → General → Keyboard → Hardware Keyboard**, pick your layout.
- **Slow or blurry**: use the cable, or `handglass start --max-height 1200 --quality 70`.
- **Logs**: `%LOCALAPPDATA%\Handglass\logs` (attach to issues).

## How it works

Handglass is a small Python app. It communicates with the iPhone using the open source pymobiledevice3 library, which implements the protocols Apple uses to communicate with devices, so it doesn’t require a jailbreak or installing an app. Since browsers on Windows can’t play the video format iPhones use, Handglass decodes each frame on the PC and sends an image to the window.

Contributing or hacking on it: see [AGENTS.md](AGENTS.md). Run `uv run python tools/check.py` before a PR.

Built on [pymobiledevice3](https://github.com/doronz88/pymobiledevice3), [PyAV](https://github.com/PyAV-Org/PyAV) and [aiohttp](https://github.com/aio-libs/aiohttp). Not affiliated with Apple. [GPL-3.0-or-later](LICENSE).
