"""Command line: setup, generate, compare-host, compare-android, load-host, load-android."""

import argparse
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

from smac_port import android, build, comparison, experiments, oracle, pcrecomp, pe, saveload

BUILD = build.REPOSITORY / "build"
HOOKS = ".githooks"
LOAD_LIFTED = "load_lifted.c"
GUEST = "guest.bin"


def generated_dir(build_dir: Path) -> Path:
    """Return the directory of the lifted C and the reference CSVs."""
    return build_dir / "gen"


def setup(build_dir: Path) -> None:
    """Install the Git hooks of the repository and fetch the pinned pcrecomp."""
    subprocess.run(  # noqa: S603
        ["git", "-C", str(build.REPOSITORY), "config", "core.hooksPath", HOOKS],  # noqa: S607
        check=True,
    )
    print(f"pre-commit hook: {build.REPOSITORY / HOOKS}")
    print(f"pcrecomp: {pcrecomp.fetch(build_dir / 'deps')}")


def generate(exe: Path, build_dir: Path) -> None:
    """Lift the routines and record the results of the original code."""
    image = pe.load_terranx(exe)
    print(f"{exe}: SHA-256 {pe.TERRANX_SHA256}")
    tree = pcrecomp.fetch(build_dir / "deps")
    output = generated_dir(build_dir)
    output.mkdir(parents=True, exist_ok=True)
    (output / "lifted.c").write_text(pcrecomp.lift(tree, image, experiments.LIFTED))
    shutil.copyfile(tree / pcrecomp.RUNTIME_HEADER, output / pcrecomp.RUNTIME_HEADER.name)
    print(f"lifted C: {output / 'lifted.c'}")
    (output / LOAD_LIFTED).write_text(pcrecomp.lift(tree, image, saveload.LOAD_LIFTED))
    (output / GUEST).write_bytes(saveload.guest_memory(image))
    print(f"load path: {output / LOAD_LIFTED}, guest memory {output / GUEST}")
    for experiment in experiments.EXPERIMENTS:
        path = output / comparison.csv_name(experiment)
        path.write_bytes(oracle.csv_text(experiment, image).encode())
        print(f"{experiment.name}: {experiment.cases} cases in {path}")


def _require_generated(build_dir: Path) -> Path:
    output = generated_dir(build_dir)
    needed = [output / "lifted.c"]
    needed += [output / comparison.csv_name(e) for e in experiments.EXPERIMENTS]
    missing = [str(path) for path in needed if not path.is_file()]
    if missing:
        message = f"missing {', '.join(missing)}: run `smac generate --exe PATH` first"
        raise SystemExit(message)
    return output


def compare_host(build_dir: Path) -> None:
    """Build the runner for this machine and compare every experiment."""
    output = _require_generated(build_dir)
    runner = build.build_host_runner(output / "lifted.c", build_dir / "host" / "compare")
    comparison.write_negative_control(output)

    def execute(experiment: str, csv: str) -> tuple[str, int]:
        with (output / csv).open("rb") as cases:
            result = subprocess.run(  # noqa: S603
                [runner, experiment], stdin=cases, capture_output=True, check=False
            )
        return (result.stdout + result.stderr).decode(), result.returncode

    comparison.compare_all(execute, print)


def compare_android(serial: str, build_dir: Path) -> None:
    """Build the runner for Android ARM64 and compare every experiment on the device."""
    output = _require_generated(build_dir)
    device = android.Device(serial)
    runner = build.build_android_runner(output / "lifted.c", build_dir / "android" / "compare")
    negative = comparison.write_negative_control(output)
    csvs = [output / comparison.csv_name(e) for e in experiments.EXPERIMENTS]
    print(f"device {serial}: {android.ABI}")
    with device.staged([runner, *csvs, negative]) as execute:
        comparison.compare_all(execute, print)


Tiles = Sequence[tuple[int, int]]
INT32_MIN, INT32_MAX = -(2**31), 2**31 - 1


def _coordinate(text: str) -> int:
    """Return a tile coordinate in the signed 32-bit range that runner/load.c accepts."""
    value = int(text)
    if not INT32_MIN <= value <= INT32_MAX:
        message = f"{text} is outside the signed 32-bit range"
        raise argparse.ArgumentTypeError(message)
    return value


def _load_cases(
    build_dir: Path, saves: Sequence[Path], tiles: Tiles
) -> tuple[Path, list[saveload.Case]]:
    output = generated_dir(build_dir)
    missing = [str(output / name) for name in (LOAD_LIFTED, GUEST) if not (output / name).is_file()]
    if missing:
        message = f"missing {', '.join(missing)}: run `smac generate --exe PATH` first"
        raise SystemExit(message)
    if len({save.name for save in saves}) != len(saves):
        message = "two saves have the same file name"
        raise SystemExit(message)
    guest = (output / GUEST).read_bytes()
    cases = [
        case
        for save in saves
        for case in saveload.cases(save.name, save.read_bytes(), guest, tiles)
    ]
    return output, cases


def _write_cases(directory: Path, cases: Sequence[saveload.Case]) -> list[Path]:
    paths = [directory / case.name for case in cases]
    for path, case in zip(paths, cases, strict=True):
        path.write_bytes(case.save)
    return paths


def load_host(saves: Sequence[Path], tiles: Tiles, build_dir: Path) -> None:
    """Load each save, its first half and a changed turn with the lifted path and the oracle."""
    output, cases = _load_cases(build_dir, saves, tiles)
    runner = build.build_load_runner(output / LOAD_LIFTED, build_dir / "host" / "load")
    with tempfile.TemporaryDirectory(dir=build_dir) as staging:
        _write_cases(Path(staging), cases)

        def execute(arguments: str, save: str) -> tuple[str, int]:
            guest, *coordinates = arguments.split()
            with (Path(staging) / save).open("rb") as data:
                result = subprocess.run(  # noqa: S603
                    [runner, output / guest, *coordinates], stdin=data, capture_output=True,
                    check=False, cwd=staging,
                )  # fmt: skip
            return (result.stdout + result.stderr).decode(), result.returncode

        saveload.check_all(cases, GUEST, tiles, execute, print)


def load_android(serial: str, saves: Sequence[Path], tiles: Tiles, build_dir: Path) -> None:
    """Run the load-host comparison on an Android ARM64 device."""
    output, cases = _load_cases(build_dir, saves, tiles)
    device = android.Device(serial)
    runner = build.build_android_runner(
        output / LOAD_LIFTED, build_dir / "android" / "load", build.LOAD_SOURCE
    )
    print(f"device {serial}: {android.ABI}")
    with tempfile.TemporaryDirectory(dir=build_dir) as staging:
        files = [runner, output / GUEST, *_write_cases(Path(staging), cases)]
        with device.staged(files, executable="load") as execute:
            saveload.check_all(cases, GUEST, tiles, execute, print)


def main() -> None:
    """Parse the command line and run one command."""
    parser = argparse.ArgumentParser(prog="smac", description=__doc__)
    parser.add_argument("--build-dir", type=Path, default=BUILD, help="default: %(default)s")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup", help="install the Git hooks and fetch pcrecomp")
    generate_parser = commands.add_parser("generate", help="lift and record the x86 results")
    generate_parser.add_argument("--exe", type=Path, required=True, help="path to terranx.exe")
    commands.add_parser("compare-host", help="compare on this machine")
    android_parser = commands.add_parser("compare-android", help="compare on a device via adb")
    android_parser.add_argument("--serial", required=True, help="adb serial of the device")
    load_parser = commands.add_parser("load-host", help="load saves on this machine")
    load_parser.add_argument("--save", type=Path, nargs="+", required=True, help="a .SAV file")
    load_android_parser = commands.add_parser("load-android", help="load saves on a device")
    load_android_parser.add_argument("--serial", required=True, help="adb serial of the device")
    for tile_parser in (load_parser, load_android_parser):
        tile_parser.add_argument(
            "--tile",
            type=_coordinate,
            nargs=2,
            action="append",
            default=[],
            metavar=("X", "Y"),
            help="a tile for the original is_known and veh_at; repeatable",
        )
    load_android_parser.add_argument(
        "--save", type=Path, nargs="+", required=True, help="a .SAV file"
    )
    arguments = parser.parse_args()
    build_dir: Path = arguments.build_dir.resolve()
    try:
        match arguments.command:
            case "setup":
                setup(build_dir)
            case "generate":
                generate(arguments.exe, build_dir)
            case "compare-host":
                compare_host(build_dir)
            case "compare-android":
                compare_android(arguments.serial, build_dir)
            case "load-host":
                load_host(arguments.save, [tuple(t) for t in arguments.tile], build_dir)
            case "load-android":
                load_android(
                    arguments.serial, arguments.save, [tuple(t) for t in arguments.tile], build_dir
                )
            case _:
                parser.error(f"unknown command {arguments.command}")
    except (
        android.DeviceError,
        build.BuildError,
        OSError,
        comparison.ComparisonError,
        oracle.OracleError,
        pcrecomp.DependencyError,
        pe.RevisionError,
        saveload.GuestError,
    ) as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(1)
