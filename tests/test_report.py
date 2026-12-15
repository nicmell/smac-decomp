from smac_port import report


def test_run_that_stops_before_last_case_is_not_complete() -> None:
    truncated_output = "cases 46079 mismatches 0\n"

    verdict = report.judge(truncated_output, returncode=0, expected_cases=46080)

    assert not verdict.passed
    assert not verdict.complete
