"""Compilation of the runners for the host and for Android ARM64."""

import os
import platform
import subprocess
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
RUNNER_SOURCE = REPOSITORY / "runner" / "compare.c"
LOAD_SOURCE = REPOSITORY / "runner" / "load.c"
NDK_REVISION = "27.2.12479018"
ANDROID_API = 29
FLAGS = ("-std=gnu11", "-O2")


class BuildError(Exception):
    """A compiler or the NDK is missing or failed."""


def _compile(command: list[str], output: Path) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603
    if result.returncode != 0:
        message = f"{' '.join(command)} failed:\n{result.stdout}{result.stderr}"
        raise BuildError(message)
    if result.stderr:
        print(result.stderr, end="")  # noqa: T201
    return output


def build_host_runner(lifted: Path, output: Path, source: Path = RUNNER_SOURCE) -> Path:
    """Compile a runner with the lifted C for this machine, with $CC or cc."""
    compiler = os.environ.get("CC", "cc")
    return _compile([compiler, *FLAGS, str(source), str(lifted), "-o", str(output)], output)


def build_load_runner(lifted: Path, output: Path) -> Path:
    """Compile the save load runner with the lifted load path for this machine."""
    return build_host_runner(lifted, output, LOAD_SOURCE)


def find_ndk() -> Path:
    """Return the NDK of the pinned revision, from $ANDROID_NDK_ROOT or the SDK."""
    if "ANDROID_NDK_ROOT" in os.environ:
        candidates = [Path(os.environ["ANDROID_NDK_ROOT"])]
    else:
        sdks = [
            Path(os.environ[name])
            for name in ("ANDROID_HOME", "ANDROID_SDK_ROOT")
            if name in os.environ
        ]
        sdks.append(Path.home() / "Library" / "Android" / "sdk")
        sdks.append(Path.home() / "Android" / "Sdk")
        candidates = [sdk / "ndk" / NDK_REVISION for sdk in sdks]
    for ndk in candidates:
        properties = ndk / "source.properties"
        if properties.is_file() and f"Pkg.Revision = {NDK_REVISION}" in properties.read_text():
            return ndk
    tried = ", ".join(str(candidate) for candidate in candidates)
    message = f"NDK {NDK_REVISION} not found; set ANDROID_NDK_ROOT. Tried: {tried}"
    raise BuildError(message)


def build_android_runner(lifted: Path, output: Path, source: Path = RUNNER_SOURCE) -> Path:
    """Compile a runner with the lifted C for Android ARM64 with the pinned NDK."""
    host = {"Darwin": "darwin-x86_64", "Linux": "linux-x86_64"}.get(platform.system())
    if host is None:
        message = f"no NDK host toolchain for {platform.system()}"
        raise BuildError(message)
    clang = find_ndk() / "toolchains" / "llvm" / "prebuilt" / host / "bin" / "clang"
    target = f"--target=aarch64-linux-android{ANDROID_API}"
    command = [str(clang), target, *FLAGS, str(source), str(lifted), "-o", str(output)]
    return _compile(command, output)
