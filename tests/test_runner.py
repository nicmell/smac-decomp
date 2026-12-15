import subprocess
from pathlib import Path

from smac_port import build, report

# Returns the flat-map distance whatever the map shape: the wrap branch is lost.
LIFTED_WITHOUT_WRAP = """
#include <stdint.h>
extern uint32_t g_eax, g_esp;
void sub_004F8090(void) {}
void sub_005A5910(void) { g_eax = 46; g_esp += 4; }
"""

# Tiles (0, 0) and (62, 0) on a map 64 wide: 1 when the map wraps, 46 when it is flat.
WRAPPING_EDGE = "width,flat,x1,y1,x2,y2,result\n64,0,0,0,62,0,1\n"
FLAT_EDGE = "width,flat,x1,y1,x2,y2,result\n64,1,0,0,62,0,46\n"


def run_map_distance(runner: Path, csv: str) -> report.Verdict:
    result = subprocess.run(
        [runner, "map-distance"], input=csv, capture_output=True, text=True, check=False
    )
    return report.judge(result.stdout, result.returncode, expected_cases=1)


def test_wrong_result_at_map_edge_fails_comparison(tmp_path: Path) -> None:
    lifted = tmp_path / "lifted.c"
    lifted.write_text(LIFTED_WITHOUT_WRAP)
    runner = build.build_host_runner(lifted, tmp_path / "compare")

    wrapping = run_map_distance(runner, WRAPPING_EDGE)
    flat = run_map_distance(runner, FLAT_EDGE)

    assert wrapping.complete
    assert not wrapping.passed
    assert flat.passed
