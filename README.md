<div align="center">

<img src="docs/icon.png" width="112" alt="Handglass icon">

# Handglass

**Your iPhone, in a window on your Windows PC.**

See it, tap it, type on it. Over a cable or your Wi-Fi.

[![Windows 10 / 11](https://img.shields.io/badge/Windows-10%20%7C%2011-0b0c0e?style=flat-square&logo=windows&logoColor=white)](#install)
[![iOS 27+](https://img.shields.io/badge/iOS-27%2B-0b0c0e?style=flat-square&logo=apple&logoColor=white)](#what-you-need)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-0b0c0e?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![License: GPL-3.0](https://img.shields.io/badge/License-GPL--3.0-0b0c0e?style=flat-square)](LICENSE)

<br>

<img src="docs/demo.gif" width="420" alt="Handglass demo: typing 123 × 4 on the iPhone Calculator, then starting the Stopwatch, taking laps and swiping to the analog face">

<sub>Real recording, not a mockup. <a href="docs/demo.mp4">Watch the full-quality video (MP4)</a></sub>

</div>

<br>

Handglass turns your iPhone into a window on your Windows PC, similar to iPhone Mirroring on Mac. View the live screen, tap by clicking, swipe by dragging, scroll with the mouse wheel, and type with the keyboard.

I built Handglass because I kept getting distracted by my phone while working on my computer. It lets me interact with my phone without picking it up, and it’s also great for automating tasks on a real device from scripts or AI agents (there’s a tiny CLI for that).

## Contents

- [What it does](#what-it-does)
- [Install](#install)
- [What you need](#what-you-need)
- [First-time setup](#first-time-setup)
- [Using Handglass](#using-handglass)
- [Scripts and AI agents](#scripts-and-ai-agents)
- [Privacy and safety](#privacy-and-safety)
- [Troubleshooting](#troubleshooting)
- [How it works](#how-it-works)

## What it does

<table>
<tr>
<td width="50%" valign="top">

**Mirror**<br>
Live screen at up to 30 frames per second, sharp on high-DPI monitors. Rotates when the phone does.

**Control**<br>
Click to tap, drag to swipe, wheel to scroll, right-click for Home. Hardware buttons are one click away: Home, Lock, volume, mute, Siri.

**Type**<br>
Your PC keyboard becomes the iPhone keyboard. Paste text from your PC clipboard straight onto the phone.

</td>
<td width="50%" valign="top">

**Screenshots**<br>
One click saves a full-resolution PNG to your Downloads folder.

**Automate**<br>
`handglass tap`, `swipe`, `type`, `launch`, `shot` and a small HTTP API, so scripts and AI agents can use a real iPhone.

**Self-healing**<br>
Unplug the cable, lose Wi-Fi, let the phone sleep: Handglass waits, then reconnects on its own.

</td>
</tr>
</table>

<p align="center">
  <img src="docs/viewer.png" width="300" alt="The Handglass window showing the iPhone Stopwatch">
  &nbsp;&nbsp;&nbsp;
  <img src="docs/controls.png" width="300" alt="The More menu with volume, mute, Siri, Control Center and Notifications">
</p>

## Install

Open **PowerShell** (press Start, type `powershell`, press Enter) and paste this line:

```powershell
irm https://raw.githubusercontent.com/ChinesePrince07/handglass/main/install.ps1 | iex
```

It takes about a minute. It installs everything into your user folder (no admin rights) and adds **Handglass** to the Start menu and your desktop.

<details>
<summary>Prefer to install it yourself?</summary>

Handglass is a normal Python package. With [uv](https://docs.astral.sh/uv/):

```powershell
uv tool install --python 3.13 git+https://github.com/ChinesePrince07/handglass
handglass
```

Or with pip in any Python 3.11–3.14 environment: `pip install git+https://github.com/ChinesePrince07/handglass`.

</details>

## What you need

| | |
|---|---|
| **PC** | Windows 10 or 11 |
| **iPhone** | iOS 27 or later (screen sharing to a computer arrived in iOS 27) |
| **Driver** | [Apple Devices](https://apps.microsoft.com/detail/9NP83LWLPZ9K) from the Microsoft Store, or iTunes. The installer opens the Store page if it's missing. |
| **Once** | A USB cable for the first connection |

## First-time setup

You do this once per iPhone. It takes about five minutes.

1. **Plug the iPhone into your PC** with a cable and unlock it. Tap **Trust** and enter your passcode on the phone when it asks.
2. **Turn on Developer Mode** on the iPhone: **Settings → Privacy & Security → Developer Mode → On**, then let it restart.
   If you don't see the switch, run `handglass doctor --reveal` and look again.
3. **Check everything** by running this in PowerShell:
   ```powershell
   handglass doctor
   ```
   Every line should say `OK`. If one says `FIX`, it tells you what to do.
4. **Open Handglass** from the Start menu. Your iPhone appears in a few seconds.
5. *(Optional)* **Go wireless.** In the Apple Devices app, select your iPhone and turn on Wi-Fi syncing. From then on you can unplug the cable.

The first time you connect a device, it needs to be over cable so you can accept the “Trust this computer?” prompt. After that, if you have Wi-Fi syncing enabled in the Apple Devices app, you can unplug the phone and it will continue working as long as both are on the same network.

## Using Handglass

<img align="right" src="docs/clicks.gif" width="250" alt="Clicking the Calculator keys in the Handglass window">

| Do this on your PC | To do this on the iPhone |
|---|---|
| Click | Tap |
| Click and drag | Swipe or scroll |
| Mouse wheel | Scroll the page under the pointer |
| Right-click | Go Home |
| Type | Type (click the screen first) |
| <kbd>Ctrl</kbd>+<kbd>H</kbd> | Home |
| <kbd>Ctrl</kbd>+<kbd>L</kbd> | Lock or wake |
| <kbd>Ctrl</kbd>+<kbd>Tab</kbd> | App Switcher |
| <kbd>Ctrl</kbd>+<kbd>P</kbd> | Save a screenshot |
| <kbd>Ctrl</kbd>+<kbd>V</kbd> | Paste your PC clipboard |

The bar under the phone has Home, App Switcher, Lock, Screenshot and Paste. **More** opens volume, mute, Siri, Control Center and Notifications.

Close the window and Handglass quits.

<br clear="right">

## Scripts and AI agents

Run Handglass without a window, then drive the phone from any terminal:

```powershell
handglass start --no-window          # leave this running

handglass status                     # connected? screen size?
handglass launch Calculator          # open an app by name or bundle id
handglass tap 0.85 0.90              # tap (fractions of the screen, or pixels)
handglass swipe 0.5 0.8 0.5 0.3      # swipe up
handglass type "hello from my PC"    # type on the iPhone keyboard
handglass press home                 # home, lock, volume-up, volume-down, mute, siri
handglass shot screen.png            # full-resolution screenshot
handglass apps                       # list installed apps
```

Coordinates are either fractions (`0.5 0.5` is the middle of the screen) or pixels in the screenshot. The usual agent loop is: take a screenshot, look at it, tap, repeat.

Everything is also plain HTTP on `http://127.0.0.1:7417`:

| Method | Path | Body |
|---|---|---|
| `GET` | `/api/status` | |
| `GET` | `/api/screenshot` | returns PNG |
| `GET` | `/api/apps` | |
| `POST` | `/api/tap` | `{"x": 0.5, "y": 0.5}` |
| `POST` | `/api/swipe` | `{"x1":…, "y1":…, "x2":…, "y2":…, "ms": 250}` |
| `POST` | `/api/type` | `{"text": "hello"}` |
| `POST` | `/api/launch` | `{"app": "Calculator"}` |
| `POST` | `/api/device/button` | `{"name": "home", "state": "press"}` |

There is a ready-made skill for Claude Code and other agents in [`skill/SKILL.md`](skill/SKILL.md).

## Privacy and safety

Your iPhone streams the screen over cable or Wi-Fi, and Handglass decodes it on your PC and displays it in a simple window. No internet server involved, and by default not accessible from the network either, only from your PC.

Handglass does not unlock your phone by entering the passcode. If the device is locked or goes to sleep, it will indicate that on the screen and wait until you unlock it yourself.

- Web pages you visit can't control your phone through Handglass. It refuses requests from other sites.
- To use it from another computer on your network, you have to opt in and set a password:
  `handglass start --lan --password <something-long>`
- Developer Mode lowers your iPhone's guard a little. You can switch it off again when you stop using Handglass.

## Troubleshooting

Run `handglass doctor` first. It checks each step and says what to fix:

```text
Handglass 1.0.0 doctor

  OK   Apple's iPhone driver is running
  OK   iPhone found: My iPhone (iOS 27.0.1, USB)
  OK   iOS 27.0.1 supports screen mirroring
  OK   Developer Mode is on
  OK   Developer tools are mounted on the iPhone
  OK   iPhone answers developer requests

All good: run handglass to open the mirror.
```

<details>
<summary><b>The window says “iPhone not connected”</b></summary>

Unlock the phone and keep the screen on. If you're on Wi-Fi, plug in the cable once to wake the connection. Check that the Apple Devices app can see your phone.
</details>

<details>
<summary><b>“iPhone is asleep”</b></summary>

The phone locked itself. Unlock it with your face or passcode and the picture comes back. Handglass never unlocks it for you.
</details>

<details>
<summary><b>Typing gives the wrong characters</b></summary>

The iPhone treats your PC keyboard as a hardware keyboard. Check **Settings → General → Keyboard → Hardware Keyboard** on the phone and pick the layout that matches yours.
</details>

<details>
<summary><b>It feels slow or blurry</b></summary>

A cable is faster than Wi-Fi. You can trade sharpness for speed: `handglass start --max-height 1200 --quality 70`.
</details>

<details>
<summary><b>Where are the logs?</b></summary>

`%LOCALAPPDATA%\Handglass\logs`. Attach `engine.log` and `handglass.log` when you open an issue.
</details>

## How it works

Handglass is a small Python app. It communicates with the iPhone using the open source pymobiledevice3 library, which implements the protocols Apple uses to communicate with devices, so it doesn’t require a jailbreak or installing an app. Since browsers on Windows can’t play the video format iPhones use, Handglass decodes each frame on the PC and sends an image to the window.

```mermaid
flowchart LR
    A[iPhone] -- "screen video (HEVC)<br/>USB or Wi-Fi" --> B[pymobiledevice3]
    B --> C[Decoder<br/>PyAV on your PC]
    C -- "frames" --> D[Handglass window]
    D -- "taps, keys, buttons" --> B
    B --> A
```

## Credits

Built on [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) by doronz88 and contributors, [PyAV](https://github.com/PyAV-Org/PyAV) and [aiohttp](https://github.com/aio-libs/aiohttp).
Handglass is not affiliated with Apple. iPhone and iOS are trademarks of Apple Inc.

## License

[GPL-3.0-or-later](LICENSE), the same license as pymobiledevice3.
