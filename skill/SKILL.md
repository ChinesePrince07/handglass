---
name: handglass
description: See and control a real iPhone from Windows through Handglass (screenshot, tap, swipe, type, press buttons, launch apps). Use when asked to check, test, debug or operate something on the user's iPhone from a Windows PC.
---

# Handglass: drive a real iPhone from Windows

Handglass (https://github.com/ChinesePrince07/handglass) mirrors an iPhone (iOS 27+) to a Windows PC and exposes a CLI plus a local HTTP API on `http://127.0.0.1:7417`.

## Start

1. `handglass status`. If it says "not running", start it in the background: `handglass start --no-window`.
2. Wait until `status` shows `"state": "live"`. If it shows `offline` or `asleep`, tell the user to unlock the phone. If it stays offline, run `handglass doctor` and relay the FIX lines.

## Loop

Look, act, look again. Never act blind.

```
handglass shot screen.png        # then read the image
handglass tap X Y                # X Y as 0-1 fractions, or pixels of the screenshot
handglass swipe X1 Y1 X2 Y2 [MS] # scroll: swipe up (0.5 0.75 0.5 0.3) shows content further down
handglass type "text"            # ASCII only; tap a text field first
handglass press home|lock|volume-up|volume-down|mute|siri
handglass launch "App Name"      # or a bundle id; `handglass apps` lists them
```

After every tap or swipe, take a new screenshot before the next step. Wait about 1 second after launching an app.

## Rules

- Never type a passcode, password, PIN or one-time code. If the phone is locked or asks for one, stop and ask the user to do it.
- Ask before anything that sends, buys, deletes or posts (Send buttons, purchases, deleting data).
- Screens may show private messages. Describe only what the task needs.
