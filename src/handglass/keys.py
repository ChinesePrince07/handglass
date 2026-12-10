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
        states.append([SHIFT, code] if shifted else [code])
        states.append([])
    return states


if __name__ == "__main__":  # tiny self-check
    assert chords("aB") == [[0x04], [], [SHIFT, 0x05], []]
    assert chords("!") == [[SHIFT, 0x1E], []]
    print("ok")
