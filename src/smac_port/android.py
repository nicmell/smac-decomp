"""Runs of the comparison runner on one Android ARM64 device through adb."""

import os
import shlex
import shutil
import subprocess
import uuid
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from smac_port.comparison import Execute

ABI = "arm64-v8a"
REMOTE_PARENT = "/data/local/tmp"


class DeviceError(Exception):
    """adb is missing, or the device is absent or not ARM64."""


def find_adb() -> str:
    """Return adb from $ADB, the PATH, or the platform-tools of the Android SDK."""
    if "ADB" in os.environ:
        return os.environ["ADB"]
    found = shutil.which("adb")
    if found is not None:
        return found
    for name in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        if name in os.environ:
            candidate = Path(os.environ[name]) / "platform-tools" / "adb"
            if candidate.is_file():
                return str(candidate)
    message = "adb not found; put it on PATH or set ADB"
    raise DeviceError(message)


class Device:
    """One device, always addressed by its serial."""

    def __init__(self, serial: str) -> None:
        """Bind adb to the serial and check that the device runs ARM64."""
        self.adb = find_adb()
        self.serial = serial
        state = self.run(["get-state"], check=False)
        if state.returncode != 0 or state.stdout.strip() != "device":
            message = f"device {serial} is not ready: {state.stdout}{state.stderr}".strip()
            raise DeviceError(message)
        abi = self.shell("getprop ro.product.cpu.abi").stdout.strip()
        if abi != ABI:
            message = f"device {serial} reports ABI {abi}, expected {ABI}"
            raise DeviceError(message)

    def run(
        self, arguments: Sequence[str], *, check: bool = True
    ) -> subprocess.CompletedProcess[str]:
        """Run an adb command against this device."""
        command = [self.adb, "-s", self.serial, *arguments]
        result = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603
        if check and result.returncode != 0:
            message = f"{' '.join(command)} failed: {result.stdout}{result.stderr}"
            raise DeviceError(message)
        return result

    def shell(self, command: str, *, check: bool = True) -> subprocess.CompletedProcess[str]:
        """Run a command in the device shell and return its status."""
        return self.run(["shell", command], check=check)

    @contextmanager
    def staged(self, files: Sequence[Path], executable: str = "compare") -> Iterator[Execute]:
        """Push files to a fresh directory, yield a runner there, and remove the directory.

        The runner runs the pushed executable with space-separated arguments and a pushed file
        as input.
        """
        remote = f"{REMOTE_PARENT}/smac-compare-{uuid.uuid4().hex[:12]}"
        self.shell(f"mkdir {shlex.quote(remote)}")
        try:
            for path in files:
                self.run(["push", str(path), f"{remote}/{path.name}"])
            self.shell(f"chmod 700 {shlex.quote(remote)}/{shlex.quote(executable)}")

            def execute(arguments: str, stdin: str) -> tuple[str, int]:
                words = " ".join(shlex.quote(word) for word in arguments.split())
                command = (
                    f"cd {shlex.quote(remote)} && "
                    f"./{shlex.quote(executable)} {words} < {shlex.quote(stdin)}"
                )
                result = self.shell(command, check=False)
                return result.stdout + result.stderr, result.returncode

            yield execute
        finally:
            self.shell(f"rm -rf {shlex.quote(remote)}", check=False)
