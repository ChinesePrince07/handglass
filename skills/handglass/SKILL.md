---
name: handglass
description: See and control a real iPhone from a Windows or Linux PC with Handglass (screenshot, tap, swipe, type, press buttons, launch apps, clipboard). Use when the user asks to debug or test an iPhone app, explore how an app works, map its screens, study its layout, or otherwise operate their iPhone from Windows or Linux.
---

# Handglass: drive a real iPhone from a PC

Handglass mirrors an iPhone (iOS 27+) to Windows or Linux and gives you a CLI plus an HTTP API on `http://127.0.0.1:7417`.

## 1. Make sure it runs

```powershell
handglass status
```

- `not running`: start it in the background with `handglass start --no-window`, then poll `status` every 2 s (up to 45 s).
- `handglass` not found: it isn't installed. Ask the user before installing; then run
  `irm https://raw.githubusercontent.com/ChinesePrince07/handglass/main/install.ps1 | iex` (Windows) or
  `curl -LsSf https://raw.githubusercontent.com/ChinesePrince07/handglass/main/install.sh | sh` (Linux).
- `"state": "offline"`: run `handglass doctor` and show the user the `FIX` lines. Setup steps (cable, Trust, Developer Mode) are the user's to do.
- `"state": "asleep"`: ask the user to unlock the phone. Never try to unlock it yourself.
- Phone not near the PC: if both are on Tailscale, use `handglass start --no-window --host <iphone-tailscale-ip>` (from `tailscale status`); check with `handglass doctor --host <ip>`.

Ready when `"state": "live"`.

## 2. Look, act, look again

```powershell
handglass shot screen.png             # full-resolution PNG; read it before acting
handglass tap X Y                     # 0-1 fractions (0.5 0.5 = centre) or screenshot pixels
handglass swipe X1 Y1 X2 Y2 [MS]      # 0.5 0.75 0.5 0.3 scrolls down the page
handglass type "text"                 # ASCII only; tap a text field first
handglass press home                  # home | lock | volume-up | volume-down | mute | siri
handglass launch "Settings"           # app name or bundle id; `handglass apps [filter]` lists them
handglass keys cmd+a                  # key combos: cmd+a select all, cmd+c copy, cmd+v paste, cmd+z undo, cmd+shift+z redo
handglass clipboard ["text"]          # read the iPhone clipboard, or set it
handglass keys cmd+a                  # key combos: cmd+a select all, cmd+c copy, cmd+v paste, cmd+z undo, cmd+shift+z redo
handglass clipboard ["text"]          # read the iPhone clipboard, or set it
```

- Take a new screenshot after every action. Wait ~1 s after launching an app or navigating.
- Prefer `launch` over hunting for icons on the home screen.
- Non-ASCII text: `handglass clipboard "..."`, tap the field, then `handglass keys cmd+v`.
- To read text off the screen exactly: select it (`keys cmd+a` in a field), `keys cmd+c`, then `handglass clipboard`.
- To go back: swipe from the left edge (`swipe 0.01 0.5 0.6 0.5`) or tap the top-left back button.

## Rules

- Never type a passcode, password, PIN or one-time code. Stop and ask the user.
- Ask before anything that sends, posts, buys, deletes or changes account settings.
- The screen can show private messages and notifications. Report only what the task needs, and don't save screenshots outside the task.

## Common jobs

- **Debug an app**: launch it by bundle id, reproduce the steps the user gave, screenshot each step, report the exact screen and action where it breaks.
- **Map an app**: from the first screen, visit each tab and main entry point, screenshot it, note how you got there (tap targets, gestures), and go back before moving on. Write a screen map.
- **Study a layout**: for each screen asked about, describe hierarchy, spacing, type sizes, colors and components from the full-resolution screenshot. Use it as reference; don't copy logos or proprietary content.
