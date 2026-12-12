<div align="center">

<img src="docs/icon.png" width="104" alt="Handglass icon">

# Handglass

**Your iPhone, in a window on your Windows or Linux PC. For you and your AI agents.**

[![Windows 10 / 11](https://img.shields.io/badge/Windows-10%20%7C%2011-0b0c0e?style=flat-square&logo=windows&logoColor=white)](#install)
[![Linux](https://img.shields.io/badge/Linux-supported-0b0c0e?style=flat-square&logo=linux&logoColor=white)](#install)
[![iOS 27+](https://img.shields.io/badge/iOS-27%2B-0b0c0e?style=flat-square&logo=apple&logoColor=white)](#setup-once)
[![Agent skill](https://img.shields.io/badge/agent%20skill-Claude%20Code%20%7C%20Codex%20%7C%20Cursor-0b0c0e?style=flat-square)](#use-it-with-ai-agents)
[![License: GPL-3.0](https://img.shields.io/badge/License-GPL--3.0-0b0c0e?style=flat-square)](LICENSE)

<img src="docs/demo.gif" width="400" alt="Handglass demo: 123 × 4 on the iPhone Calculator, then the Stopwatch with laps">

<sub>Real recording. <a href="docs/demo.mp4">Full-quality MP4</a></sub>

</div>

Handglass turns your iPhone into a window on your Windows PC, similar to iPhone Mirroring on Mac. View the live screen, tap by clicking, swipe by dragging, scroll with the mouse wheel, and type with the keyboard.

I built Handglass because I kept getting distracted by my phone while working on my computer. It lets me interact with my phone without picking it up, and it’s also great for automating tasks on a real device from scripts or AI agents (there’s a tiny CLI for that).

## What it's for

If you are building or studying iPhone apps, Handglass will be very useful to you.

- **Debug your app.** You can debug your own app on your iPhone with your PC. You can watch it run on your PC at full speed, or you can click through to find the flow that causes the issue. Or you can take full-res screenshots for the bug report.
- **Let AI agents use real apps.** You can let AI agents (e.g., Claude Code, Codex, Cursor) use real-world apps. They can click through all screens for you, take a screenshot for each screen, and tell you how the app is composed.
- **Learn from great apps.** You can learn from the apps you like. You can let an AI agent walk through the apps and tell you about the layout, spacing and components, etc.

## Install

**Windows** (PowerShell):

```powershell
irm https://raw.githubusercontent.com/ChinesePrince07/handglass/main/install.ps1 | iex
```

**Linux** (terminal):

```sh
curl -LsSf https://raw.githubusercontent.com/ChinesePrince07/handglass/main/install.sh | sh
```

Takes a minute. No admin rights needed. Puts **Handglass** in your Start menu & on your desktop (on Linux, in your app menu).
Manual: `uv tool install --python 3.13 git+https://github.com/ChinesePrince07/handglass`

## Setup (once)

Works on Windows 10 and 11. Requires **iOS 27+** on your iPhone. Needs the [Apple Devices](https://apps.microsoft.com/detail/9NP83LWLPZ9K) app or iTunes. Needs a cable the first time you connect.
On Linux, USB needs `usbmuxd` (`sudo apt install usbmuxd`); with a [direct connection](#away-from-home-tailscale) you don't need USB at all.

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
| Type | Type (click the screen first) |
| <kbd>Ctrl</kbd>+<kbd>1</kbd> or right-click | Home |
| <kbd>Ctrl</kbd>+<kbd>2</kbd> | App Switcher |
| <kbd>Ctrl</kbd>+<kbd>3</kbd> | Search |
| <kbd>Ctrl</kbd>+<kbd>L</kbd> | Lock or wake |
| <kbd>Ctrl</kbd>+<kbd>P</kbd> | Screenshot to Downloads |
| <kbd>Ctrl</kbd>+<kbd>C</kbd> / <kbd>X</kbd> | Copy / cut on the iPhone, and onto your PC clipboard |
| <kbd>Ctrl</kbd>+<kbd>V</kbd> | Paste your PC clipboard |
| <kbd>Ctrl</kbd>+<kbd>A</kbd>, <kbd>Z</kbd>, <kbd>Shift</kbd>+<kbd>Z</kbd>, ← → … | Any ⌘ shortcut: <kbd>Ctrl</kbd> acts as the iPhone's ⌘ key, like iPhone Mirroring on a Mac |

Click **More** below the phone to control volume, mute, activate Siri, open Control Center and Notifications. Close the window to quit.

<br clear="right">

## Away from home (Tailscale)

Your iPhone doesn't need to be near your PC. If you've installed [Tailscale](https://tailscale.com) (or another VPN) on your iPhone and PC, you can connect directly to your iPhone from anywhere.

1. First use Handglass at home, so it learns how to talk to your iPhone over a network.
2. Find the iPhone's address: `tailscale status` (for example `100.64.0.7`, or its name, like `my-iphone`).
3. Check it: `handglass doctor --host 100.64.0.7`
4. Run it: `handglass start --host 100.64.0.7`

With `--host` set, Handglass still uses the cable or your home Wi-Fi whenever the iPhone is there, and switches to Tailscale only when it isn't.

Then set it up once to also work when you run it from your Start menu, by running this: `setx HANDGLASS_HOST 100.64.0.7` (Linux: add `export HANDGLASS_HOST=100.64.0.7` to `~/.profile`)

## Use it with AI agents

Install the skill so that your agent can drive your phone safely:

| Agent | Command |
|---|---|
| **Claude Code** | `/plugin marketplace add ChinesePrince07/handglass` then `/plugin install handglass@handglass` |
| **Codex, Cursor, Claude Code, others** | `npx skills add ChinesePrince07/handglass` |
| **Anything else** | Point it at [`skills/handglass/SKILL.md`](skills/handglass/SKILL.md) |

Then prompt your agent with things like:

**Debug your app**
```text
Use Handglass to launch my app com.example.myapp on my iPhone. Reproduce this bug: <what goes wrong>. Screenshot every step and tell me exactly which screen and action it breaks on.
```
```text
Use Handglass to walk through my app's onboarding and settings. List anything that looks broken, cut off or misaligned, with screenshots. Stop before any sign-in or payment.
```

**Learn how an app works**
```text
Use Handglass to explore the <App> app on my iPhone. Map every main screen and how you get there, screenshot each one, and write it up as a screen map.
```

**Study a layout**
```text
Use Handglass to open <App> and screenshot its home and settings screens. Describe the layout: hierarchy, spacing, type sizes and components, so I can build a similar screen in SwiftUI.
```

**Set it up**
```text
Set up Handglass on this PC (github.com/ChinesePrince07/handglass), run `handglass doctor`, and walk me through anything marked FIX.
```

The skill takes screenshots before & after each action it takes on your phone. It will never type in passcodes, and will always ask you before sending, buying, deleting etc.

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
handglass keys cmd+a               # any key combo: cmd+c, cmd+shift+z, cmd+left, ...
handglass clipboard                # print the iPhone clipboard (or: handglass clipboard "text")
handglass launch Calculator        # name or bundle id; `handglass apps` lists them
```

HTTP on `127.0.0.1:7417`: `GET /api/status`, `GET /api/screenshot`, `GET /api/apps`, `POST /api/tap {x,y}`, `POST /api/swipe {x1,y1,x2,y2,ms}`, `POST /api/type {text}`, `POST /api/launch {app}`, `POST /api/device/button {name,state:"press"}`, `GET|POST /api/device/clipboard {text}`.
</details>

## Privacy and safety

Your iPhone streams the screen over cable or Wi-Fi, and Handglass decodes it on your PC and displays it in a simple window. No internet server involved, and by default not accessible from the network either, only from your PC.

Handglass does not unlock your phone by entering the passcode. If the device is locked or goes to sleep, it will indicate that on the screen and wait until you unlock it yourself.

Other websites cannot drive your phone using Handglass. Talking to Handglass over the network is opt-in and needs a password: `handglass start --lan --password <long-password>`.

## Troubleshooting

Start with `handglass doctor`. Then:

- **“iPhone not connected”**: try unlocking it and keeping it awake. If you're using Wi-Fi, try connecting via cable again.
- **“iPhone is asleep”**: wake it up yourself and you'll start seeing its picture again.
- **Wrong characters when typing**: iPhone **Settings → General → Keyboard → Hardware Keyboard**, pick your layout.
- **iPhone keyboard missing**: while you type from the PC, iOS treats it as a hardware keyboard and hides the on-screen one, like with a Bluetooth keyboard. It comes back after Handglass reconnects.
- **Keeps freezing after many reconnects**: restart the iPhone. Its screen-sharing service can get stuck.
- **Camera or microphone not working after using Handglass**: run `handglass release` (versions before 1.4.1 didn't release them when closing). While Handglass is connected, iOS blocks the camera and microphone by design.
- **Slow or choppy**: try using a cable. Handglass sends full resolution at up to 60 fps by default; on a slow PC or link, lower it: `handglass start --max-height 1600 --fps 30`.
- **Logs**: `%LOCALAPPDATA%\Handglass\logs` on Windows, `~/.local/share/Handglass/logs` on Linux (attach to issues).

## How it works

Handglass is a small Python app. It communicates with the iPhone using the open source pymobiledevice3 library, which implements the protocols Apple uses to communicate with devices, so it doesn’t require a jailbreak or installing an app. Since browsers on Windows can’t play the video format iPhones use, Handglass decodes each frame on the PC and sends an image to the window.

Contributing or hacking on it: see [AGENTS.md](AGENTS.md). Run `uv run python tools/check.py` before a PR.

Built on [pymobiledevice3](https://github.com/doronz88/pymobiledevice3), [PyAV](https://github.com/PyAV-Org/PyAV) and [aiohttp](https://github.com/aio-libs/aiohttp). Not affiliated with Apple. [GPL-3.0-or-later](LICENSE).
