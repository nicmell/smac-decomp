"""Verdict on the output of a comparison runner."""

import re
from dataclasses import dataclass

SUMMARY = re.compile(r"^cases (\d+) mismatches (\d+)$", re.MULTILINE)


@dataclass(frozen=True)
class Verdict:
    """Outcome of one run of the runner over one CSV."""

    cases: int
    mismatches: int
    complete: bool
    passed: bool


def judge(output: str, returncode: int, expected_cases: int) -> Verdict:
    """Judge a run from the runner summary line, its exit status and the case count of the grid.

    A run is complete only if the runner printed its summary for every case of the grid.
    """
    summaries = SUMMARY.findall(output)
    if len(summaries) != 1:
        return Verdict(cases=0, mismatches=0, complete=False, passed=False)
    cases, mismatches = (int(value) for value in summaries[0])
    complete = cases == expected_cases
    passed = complete and mismatches == 0 and returncode == 0
    return Verdict(cases=cases, mismatches=mismatches, complete=complete, passed=passed)
