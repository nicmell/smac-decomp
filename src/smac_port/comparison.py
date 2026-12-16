"""Runs of the comparison runner over every experiment, and the negative control."""

from collections.abc import Callable
from pathlib import Path

from smac_port import experiments, report

# Tiles (0, 0) and (62, 0) on a wrapping map 64 wide: the case that takes the wrap branch.
EDGE_ROW_INPUTS = "64,0,0,0,62,0,"
NEGATIVE_CSV = "map-distance-negative.csv"

# Runs the runner for an experiment over a CSV file and returns its output and exit status.
Execute = Callable[[str, str], tuple[str, int]]


class ComparisonError(Exception):
    """A comparison failed, stopped early, or the negative control passed."""


def csv_name(experiment: experiments.Experiment) -> str:
    """Return the file name of the reference CSV of an experiment."""
    return f"{experiment.name}.csv"


def write_negative_control(generated: Path) -> Path:
    """Write a copy of the map CSV whose wrapping edge case expects a wrong result."""
    lines = (generated / csv_name(experiments.MAP)).read_bytes().split(b"\r\n")
    edges = [index for index, line in enumerate(lines) if line.startswith(EDGE_ROW_INPUTS.encode())]
    if len(edges) != 1:
        message = f"expected one row {EDGE_ROW_INPUTS}..., found {len(edges)}"
        raise ComparisonError(message)
    result = int(lines[edges[0]].rsplit(b",", 1)[1])
    lines[edges[0]] = f"{EDGE_ROW_INPUTS}{result + 1}".encode()
    path = generated / NEGATIVE_CSV
    path.write_bytes(b"\r\n".join(lines))
    return path


def compare_all(execute: Execute, log: Callable[[str], None]) -> None:
    """Require every experiment to match in full and the negative control to fail on one case."""
    for experiment in experiments.EXPERIMENTS:
        output, returncode = execute(experiment.name, csv_name(experiment))
        verdict = report.judge(output, returncode, experiment.cases)
        log(f"{experiment.name}: {verdict.cases - verdict.mismatches}/{experiment.cases} match")
        if not verdict.passed:
            message = f"{experiment.name} failed (exit {returncode}):\n{output}"
            raise ComparisonError(message)
    output, returncode = execute(experiments.MAP.name, NEGATIVE_CSV)
    verdict = report.judge(output, returncode, experiments.MAP.cases)
    if not (verdict.complete and verdict.mismatches == 1 and returncode == 1):
        message = f"negative control was not rejected (exit {returncode}):\n{output}"
        raise ComparisonError(message)
    log(f"negative control: rejected, {output.splitlines()[0]}")
