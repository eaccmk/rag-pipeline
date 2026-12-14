#!/usr/bin/env python3
"""
tab_fetcher.py
--------------
1. Kills any running Chrome (so the debug flag actually takes effect).
2. Relaunches Chrome with remote debugging on port 9222.
3. Waits for the debugging endpoint to respond.
4. Prints every open tab as: URL <TAB> Title
5. Also saves the list to tabs.txt next to this script.

Run:  python3 tab_fetcher.py
"""

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
DEBUG_PORT = 9222
OUTPUT_FILE = Path(__file__).resolve().parent / "tabs.txt"


def kill_chrome() -> None:
    """Kill all Chrome processes so the --remote-debugging-port flag takes effect."""
    print("› Quitting any running Chrome processes…")
    subprocess.run(["killall", "Google Chrome"], capture_output=True)
    subprocess.run(["killall", "Google Chrome Helper"], capture_output=True)
    # Give the OS a moment to release everything.
    time.sleep(2)

    # Confirm nothing is still running.
    leftover = subprocess.run(
        ["pgrep", "-if", "Google Chrome"],
        capture_output=True,
        text=True,
    ).stdout.strip()
    if leftover:
        print("  Chrome still running (pid {}). Force-quitting…".format(leftover))
        subprocess.run(["pkill", "-9", "-f", "Google Chrome"], capture_output=True)
        time.sleep(2)


def launch_chrome_with_debug() -> subprocess.Popen:
    """Relaunch Chrome with remote debugging enabled."""
    print("› Launching Chrome with --remote-debugging-port={}…".format(DEBUG_PORT))
    profile_arg = "--restore-last-session"  # reopen your previously open tabs
    proc = subprocess.Popen(
        [
            CHROME_PATH,
            "--remote-debugging-port={}".format(DEBUG_PORT),
            profile_arg,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return proc


def wait_for_debug_endpoint(timeout: int = 30) -> bool:
    """Poll until the debugging JSON endpoint responds."""
    url = "http://localhost:{}/json/version".format(DEBUG_PORT)
    print("› Waiting for debugging endpoint…")
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                data = json.loads(resp.read().decode())
            print("  Connected. Browser: {}".format(data.get("Browser", "?")))
            return True
        except Exception:
            time.sleep(0.5)
    print("  Timed out waiting for the debugging endpoint.")
    return False


def fetch_tabs() -> list[dict]:
    """Fetch all open page tabs (url + title) from the debugging endpoint."""
    url = "http://localhost:{}/json".format(DEBUG_PORT)
    with urllib.request.urlopen(url, timeout=5) as resp:
        targets = json.loads(resp.read().decode())
    pages = [t for t in targets if t.get("type") == "page"]
    return pages


def main() -> int:
    if not os.path.exists(CHROME_PATH):
        print("ERROR: Chrome not found at {}".format(CHROME_PATH))
        print("Edit CHROME_PATH at the top of this file if Chrome lives elsewhere.")
        return 1

    kill_chrome()
    proc = launch_chrome_with_debug()

    if not wait_for_debug_endpoint():
        return 1

    # Give Chrome a moment to restore its tabs.
    print("› Letting Chrome restore tabs…")
    time.sleep(3)

    try:
        tabs = fetch_tabs()
    except Exception as e:
        print("ERROR fetching tabs: {}".format(e))
        return 1

    print("\n==================== OPEN TABS ({}) ====================".format(len(tabs)))
    lines = []
    for i, t in enumerate(tabs, 1):
        url = t.get("url", "")
        title = t.get("title", "").strip().replace("\n", " ")
        print("{:>3}. {}\t{}".format(i, url, title))
        lines.append("{}\t{}".format(url, title))

    OUTPUT_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n✓ Saved {} tabs to: {}".format(len(tabs), OUTPUT_FILE))
    print("  Chrome is still running (pid {}). Quit it normally when done.".format(proc.pid))
    return 0


if __name__ == "__main__":
    sys.exit(main())