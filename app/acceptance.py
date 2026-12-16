"""Acceptance test of the Android app: open saves through the document picker over adb.

The procedure and its prerequisites are in README.md, section "App Android".
"""

import argparse
import html
import re
import shlex
import subprocess
import tempfile
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from smac_port.android import Device, DeviceError

PACKAGE = "smac.viewer"
REMOTE = "/sdcard/Download"
OPEN_BUTTON = "Apri salvataggio"
WEBVIEW = "android.webkit.WebView"
TIMEOUT = 60.0
NODE = re.compile(r"<node\b[^>]*>")
TEXT = re.compile(r'\btext="([^"]*)"')
CLASS = re.compile(r'\bclass="([^"]*)"')
BOUNDS = re.compile(r'\bbounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"')
VALUES = tuple(re.compile(rf"\b{label} (\d+)") for label in ("anno", "basi", "conosciute"))
REFUSED = "non valido"
# Mission year, total bases and known tiles that the original x86 code reports (ANALISI.md).
EXPECTED = {"2101": (2101, 4, 21), "2102": (2102, 5, 21)}


class AcceptanceError(Exception):
    """The screen did not reach the expected state in time, or showed wrong values."""


class Node(NamedTuple):
    """One node of a uiautomator dump."""

    text: str
    kind: str
    x: int
    y: int
    height: int


class Status(NamedTuple):
    """The final state of the app after it loaded one file."""

    values: tuple[int, ...] | None
    map_shown: bool


def screen(device: Device) -> list[Node]:
    """Return the nodes on screen; nothing if the dump fails."""
    dump = device.run(["exec-out", "uiautomator", "dump", "/dev/tty"], check=False).stdout
    nodes = []
    for tag in NODE.findall(dump):
        text = TEXT.search(tag)
        kind = CLASS.search(tag)
        bounds = BOUNDS.search(tag)
        if text and kind and bounds:
            left, top, right, bottom = map(int, bounds.groups())
            center_x, center_y = (left + right) // 2, (top + bottom) // 2
            text_value = html.unescape(text.group(1))
            nodes.append(Node(text_value, kind.group(1), center_x, center_y, bottom - top))
    return nodes


def wait_until[T](device: Device, find: Callable[[list[Node]], T | None], what: str) -> T:
    """Return the first result of find on the screen, polling until TIMEOUT."""
    deadline = time.monotonic() + TIMEOUT
    while time.monotonic() < deadline:
        found = find(screen(device))
        if found is not None:
            return found
        time.sleep(1)
    message = f"{what} did not appear within {TIMEOUT:.0f} s"
    raise AcceptanceError(message)


def tap(device: Device, text: str) -> None:
    """Tap the node whose text is exactly text."""

    def find(nodes: list[Node]) -> Node | None:
        return next((node for node in nodes if node.text == text), None)

    node = wait_until(device, find, repr(text))
    device.shell(f"input tap {node.x} {node.y}")


def final_status(device: Device, name: str) -> Status:
    """Wait until the status line of name shows a result or a refusal, and return it."""

    def find(nodes: list[Node]) -> Status | None:
        map_shown = any(node.kind == WEBVIEW and node.height > 0 for node in nodes)
        for node in nodes:
            if not node.text.startswith(f"{name}:"):
                continue
            if REFUSED in node.text:
                return Status(None, map_shown)
            matches = [pattern.search(node.text) for pattern in VALUES]
            if all(matches):
                values = tuple(int(match.group(1)) for match in matches if match)
                return Status(values, map_shown)
        return None

    return wait_until(device, find, f"the result for {name}")


def capture(device: Device, path: Path) -> None:
    """Write a PNG screenshot of the device to path."""
    command = [device.adb, "-s", device.serial, "exec-out", "screencap", "-p"]
    path.write_bytes(subprocess.run(command, capture_output=True, check=True).stdout)  # noqa: S603


def run(device: Device, save_2101: Path, save_2102: Path, screens: Path | None) -> None:
    """Push the saves, open them in turn from the picker, and remove them from the device."""
    device.shell(f"pm path {PACKAGE}")
    tag = uuid.uuid4().hex[:8]
    first = f"smac-{tag}-2101.SAV"
    second = f"smac-{tag}-2102.SAV"
    invalid = f"smac-{tag}-half.SAV"
    steps = [
        (first, Status(EXPECTED["2101"], map_shown=True)),
        (second, Status(EXPECTED["2102"], map_shown=True)),
        (invalid, Status(None, map_shown=False)),
        (first, Status(EXPECTED["2101"], map_shown=True)),
    ]
    pushed: list[str] = []
    with tempfile.TemporaryDirectory() as local:
        half = Path(local) / "half.SAV"
        data = save_2101.read_bytes()
        half.write_bytes(data[: len(data) // 2])
        try:
            for name, path in ((first, save_2101), (second, save_2102), (invalid, half)):
                device.run(["push", str(path), f"{REMOTE}/{name}"])
                pushed.append(name)
            device.shell(f"am force-stop {PACKAGE}")
            device.shell(f"am start -W -n {PACKAGE}/.MainActivity")
            for index, (name, expected) in enumerate(steps, 1):
                tap(device, OPEN_BUTTON)
                tap(device, name)
                found = final_status(device, name)
                if found != expected:
                    message = f"step {index} ({name}): expected {expected}, found {found}"
                    raise AcceptanceError(message)
                print(f"step {index}: {name} {found}")
                if screens is not None:
                    screens.mkdir(parents=True, exist_ok=True)
                    capture(device, screens / f"step{index}.png")
        finally:
            for name in pushed:
                device.shell(f"rm -f {shlex.quote(f'{REMOTE}/{name}')}", check=False)
            device.shell(f"am force-stop {PACKAGE}", check=False)


def main() -> None:
    """Run the acceptance test on the device given by --serial and exit 1 if it fails."""
    parser = argparse.ArgumentParser(description="Acceptance test of the Android app.")
    parser.add_argument("--serial", required=True)
    parser.add_argument("--save-2101", type=Path, required=True)
    parser.add_argument("--save-2102", type=Path, required=True)
    parser.add_argument("--screens", type=Path, help="directory for one screenshot per step")
    args = parser.parse_args()
    try:
        run(Device(args.serial), args.save_2101, args.save_2102, args.screens)
    except (DeviceError, AcceptanceError) as error:
        message = f"error: {error}"
        raise SystemExit(message) from None
    print("acceptance: passed")


if __name__ == "__main__":
    main()
