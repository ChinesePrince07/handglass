"""Run pymobiledevice3's CLI with Handglass's tuning applied.

    python -m handglass.engine_main <pymobiledevice3 args...>

HANDGLASS_STALL_SECS: how long the device may send nothing at all before the stream is
restarted (pymobiledevice3 default 5 s). Cellular and VPN links drop packets for a few
seconds at a time; restarting on every blip is what makes a remote connection "drop".
"""

import os
import runpy
import sys

stall = os.environ.get("HANDGLASS_STALL_SECS")
if stall:
    from pymobiledevice3.remote.core_device import screen_stream

    screen_stream._STALL_RESTART_SECS = float(stall)  # ponytail: private constant, re-check on pymobiledevice3 upgrades

sys.argv = ["pymobiledevice3", *sys.argv[1:]]
runpy.run_module("pymobiledevice3", run_name="__main__", alter_sys=True)
