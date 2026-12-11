"""Text -> USB HID keyboard usages (what the iPhone's hardware-keyboard channel understands)."""

SHIFT = 0xE1

_BASE = {"\n": 0x28, "\t": 0x2B, " ": 0x2C, "-": 0x2D, "=": 0x2E, "[": 0x2F, "]": 0x30,
         "\\": 0x31, ";": 0x33, "'": 0x34, "`": 0x35, ",": 0x36, ".": 0x37, "/": 0x38}
_SHIFTED = {"_": "-", "+": "=", "{": "[", "}": "]", "|": "\\", ":": ";", '"': "'", "~": "`",
            "<": ",", ">": ".", "?": "/", "!": "1", "@": "2", "#": "3", "$": "4", "%": "5",
            "^": "6", "&": "7", "*": "8", "(": "9", ")": "0"}

NAMED = {"enter": 0x28, "return": 0x28, "escape": 0x29, "esc": 0x29, "backspace": 0x2A,
         "delete": 0x2A, "tab": 0x2B, "space": 0x2C, "right": 0x4F, "left": 0x50, "down": 0x51,
         "up": 0x52}

BUTTONS = ("home", "lock", "volume-up", "volume-down", "mute", "siri")


def usage(char: str) -> tuple[int, bool] | None:
    """(HID usage, needs shift) for one ASCII character, or None if it can't be typed."""
    if "a" <= char <= "z":
        return 0x04 + ord(char) - ord("a"), False
    if "A" <= char <= "Z":
        return 0x04 + ord(char) - ord("A"), True
    if "1" <= char <= "9":
        return 0x1E + ord(char) - ord("1"), False
    if char == "0":
        return 0x27, False
    if char in _BASE:
        return _BASE[char], False
    if char in _SHIFTED:
        return usage(_SHIFTED[char])[0], True  # type: ignore[index]
    return None


def chords(text: str) -> list[list[int]]:
    """Key states to send in order: each char becomes [down...] then [] (all released)."""
    states: list[list[int]] = []
    for char in text:
        found = usage(char)
        if found is None:
            raise ValueError(f"cannot type {char!r}; only ASCII text can be typed (use the clipboard for the rest)")
        code, shifted = found
        states += [[SHIFT], [SHIFT, code], []] if shifted else [[code], []]
    return states


MODIFIERS = {"cmd": 0xE3, "command": 0xE3, "ctrl": 0xE0, "control": 0xE0, "shift": SHIFT,
             "alt": 0xE2, "option": 0xE2}


def press(usages: list[int]) -> list[list[int]]:
    """Key states for one press, modifiers first like a real keyboard (iOS ignores a modifier
    that arrives in the same report as its key): [mods], [mods + key], [mods], []."""
    mods = [u for u in usages if u >= 0xE0]
    return ([mods] if mods else []) + [usages] + ([mods] if mods else []) + [[]]


def combo(spec: str) -> list[int]:
    """'cmd+shift+z' -> HID usages held together. Last part is the key: a character or a NAMED key."""
    *mods, key = [part.strip() for part in spec.lower().split("+")] if spec != "+" else ["+"]
    usages = []
    for mod in mods:
        if mod not in MODIFIERS:
            raise ValueError(f"unknown modifier {mod!r} (use cmd, ctrl, shift, alt)")
        usages.append(MODIFIERS[mod])
    if key in NAMED:
        usages.append(NAMED[key])
    elif len(key) == 1 and usage(key):
        code, shifted = usage(key)  # type: ignore[misc]
        usages += [SHIFT, code] if shifted and SHIFT not in usages else [code]
    else:
        raise ValueError(f"unknown key {key!r}")
    return usages


if __name__ == "__main__":  # tiny self-check
    assert chords("aB") == [[0x04], [], [SHIFT], [SHIFT, 0x05], []]
    assert chords("!") == [[SHIFT], [SHIFT, 0x1E], []]
    assert press([0xE3, 0x04]) == [[0xE3], [0xE3, 0x04], [0xE3], []]
    assert combo("cmd+a") == [0xE3, 0x04]
    assert combo("cmd+shift+z") == [0xE3, SHIFT, 0x1D]
    assert combo("cmd+space") == [0xE3, 0x2C]
    print("ok")
