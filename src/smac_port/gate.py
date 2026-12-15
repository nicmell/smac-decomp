"""The gate: every offline check of the repository, run by the pre-commit hook."""

import platform
import shutil
import subprocess
import sys

from smac_port.build import REPOSITORY

C_SOURCES = ("runner/compare.c", "runner/load.c")
C_FILES = (*C_SOURCES, "runner/guest.h", "runner/load.h")
# -Wpadded reports struct layout, not a defect. -Wdeclaration-after-statement asks for C89.
# -Wpoison-system-directories reports /usr/local/include, a default path of Apple clang.
C_WARNINGS = (
    "-Weverything",
    "-Werror",
    "-Wno-padded",
    "-Wno-declaration-after-statement",
    "-Wno-poison-system-directories",
)


def _clang_tool(name: str) -> list[str]:
    found = shutil.which(name)
    if found is not None:
        return [found]
    if platform.system() == "Darwin":
        return ["xcrun", name]
    message = f"{name} not found on PATH"
    raise SystemExit(message)


def checks() -> list[tuple[str, list[str]]]:
    """Return each check with its command, in the order the gate runs them."""
    return [
        ("whitespace", ["git", "diff", "--cached", "--check"]),
        ("lock", ["uv", "lock", "--check", "--offline"]),
        ("format", ["ruff", "format", "--check", "."]),
        ("lint", ["ruff", "check", "."]),
        ("types", ["mypy"]),
        ("c format", [*_clang_tool("clang-format"), "--dry-run", "--Werror", *C_FILES]),
        (
            "c warnings",
            [*_clang_tool("clang"), "-std=gnu11", "-fsyntax-only", *C_WARNINGS, *C_SOURCES],
        ),
        ("tests", ["pytest"]),
    ]


def main() -> None:
    """Run every check and exit 1 if one fails."""
    failed = []
    for name, command in checks():
        result = subprocess.run(command, cwd=REPOSITORY, check=False)  # noqa: S603
        if result.returncode != 0:
            failed.append(name)
    print(f"gate: {'failed: ' + ', '.join(failed) if failed else 'passed'}")
    sys.exit(1 if failed else 0)
