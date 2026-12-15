"""Command line: setup, generate, compare-host, compare-android."""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from smac_port import android, build, comparison, experiments, oracle, pcrecomp, pe

BUILD = build.REPOSITORY / "build"
HOOKS = ".githooks"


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
    ) as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(1)
