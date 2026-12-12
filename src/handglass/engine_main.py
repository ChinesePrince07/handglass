"""Run pymobiledevice3's CLI with Handglass's tuning applied.

    python -m handglass.engine_main <pymobiledevice3 args...>

HANDGLASS_STALL_SECS: how long the device may send nothing at all before the stream is
restarted (pymobiledevice3 default 5 s). Cellular and VPN links drop packets for a few
seconds at a time; restarting on every blip is what makes a remote connection "drop".
"""

import _thread
import os
import runpy
import signal
import sys
import threading


def watch_stdin() -> None:
    """Stop gracefully when Handglass writes "stop" or its end of stdin closes (it quit or died).

    A simulated Ctrl+C in the main thread: asyncio.run cancels the main task, so serve-web's
    cleanup runs and the iPhone's camera, microphone and screen-sharing indicator are released.
    A hard kill skips that cleanup and leaves the iPhone "observed remotely".
    """
    def run() -> None:
        for line in sys.stdin:
            if line.strip() == "stop":
                break
        if hasattr(signal, "pthread_kill"):
            # POSIX: the selector loop has no signal wakeup fd, so only a signal delivered to
            # the main thread itself interrupts its select() and lets the handler run.
            signal.pthread_kill(threading.main_thread().ident, signal.SIGINT)
        else:
            _thread.interrupt_main()  # Windows: the Proactor loop's wakeup fd wakes it

    threading.Thread(target=run, daemon=True, name="handglass-stdin").start()


if __name__ == "__main__":
    stall = os.environ.get("HANDGLASS_STALL_SECS")
    if stall:
        from pymobiledevice3.remote.core_device import screen_stream

        screen_stream._STALL_RESTART_SECS = float(stall)  # ponytail: private constant, re-check on pymobiledevice3 upgrades

    watch_stdin()
    sys.argv = ["pymobiledevice3", *sys.argv[1:]]
    runpy.run_module("pymobiledevice3", run_name="__main__", alter_sys=True)
