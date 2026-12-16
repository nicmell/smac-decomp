import subprocess
from pathlib import Path

import pytest

from smac_port import build, report, saveload
from smac_port.pe import IMAGE_BASE

USAGE = 2
FATAL = 3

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


# Fake lifted load path: load_daemon(path, 0) is replaced by a routine that calls
# the runner adapters through the guest stack, as the lifted code does.
FAKE_LOAD = """
#include <stddef.h>
#include <stdint.h>
#include <string.h>
typedef void (*recomp_func_t)(void);
extern uint32_t g_eax, g_esp;
extern ptrdiff_t g_mem_base;
recomp_func_t recomp_lookup(uint32_t va);
void sub_00634BB0(void);
void sub_00646178(void);
void sub_00645598(void);
void sub_00646950(void);
void sub_0064603F(void);
static uint32_t *at(uint32_t address) {
  return (uint32_t *)(g_mem_base + (ptrdiff_t)address);
}
static uint32_t call(void (*function)(void), uint32_t a, uint32_t b,
                     uint32_t c, uint32_t d) {
  g_esp -= 20;
  at(g_esp)[0] = 0xDEAD0000u;
  at(g_esp)[1] = a;
  at(g_esp)[2] = b;
  at(g_esp)[3] = c;
  at(g_esp)[4] = d;
  function();
  g_esp += 16;
  return g_eax;
}
void sub_005A9760(void) {
  uint32_t path = at(g_esp)[1];
  memcpy((char *)(g_mem_base + 0x00300100), "rb", 3);
  uint32_t stream = call(sub_00634BB0, path, 0x00300100u, 0, 0);
  g_eax = BODY;
  g_esp += 4;
}
void sub_005C89B0(void) { g_esp += 4; }
IS_KNOWN
void sub_005BFE90(void) { g_eax = 7; g_esp += 4; }
"""
# Two records of 4 bytes from the save, then the count that fread returned.
READ_TWO_RECORDS = "call(sub_00646178, 0x00300200u, 4, 2, stream)"
REMOVE_PATH = "call(sub_00646950, path, 0, 0, 0)"
UNRESOLVED_CALL = "recomp_lookup(0x00401000u) == NULL ? 0u : 1u"
FWRITE = "call(sub_0064603F, 0x00300200u, 4, 1, stream)"
CLEAN_IS_KNOWN = "void sub_00579840(void) { g_eax = 1; g_esp += 4; }"


def build_fake_load(tmp_path: Path, body: str, is_known: str = CLEAN_IS_KNOWN) -> Path:
    lifted = tmp_path / "load_lifted.c"
    lifted.write_text(FAKE_LOAD.replace("BODY", body).replace("IS_KNOWN", is_known))
    return build.build_load_runner(lifted, tmp_path / "load")


def run_load(
    runner: Path, guest: Path, save: bytes, workdir: Path, arguments: tuple[str, ...] = ()
) -> tuple[str, int]:
    result = subprocess.run(
        [runner, guest, *arguments], input=save, capture_output=True, cwd=workdir, check=False
    )
    return result.stdout.decode(), result.returncode


def zero_guest(tmp_path: Path, size: int = saveload.HEAP_BASE - IMAGE_BASE) -> Path:
    """Zeroed guest memory with the guest path at PATH_ADDRESS."""
    memory = bytearray(size)
    path = saveload.PATH_ADDRESS - IMAGE_BASE
    memory[path : path + len(saveload.GUEST_PATH)] = saveload.GUEST_PATH
    guest = tmp_path / "guest.bin"
    guest.write_bytes(memory[:size])
    return guest


def test_save_shorter_than_read_reports_short_count(tmp_path: Path) -> None:
    runner = build_fake_load(tmp_path, READ_TWO_RECORDS)

    output, returncode = run_load(runner, zero_guest(tmp_path), b"123456", tmp_path)

    assert returncode == 0
    assert "status 1\n" in output
    assert "input 6 bytes, read 6\n" in output


def test_remove_asked_by_load_keeps_file_of_guest_path(tmp_path: Path) -> None:
    runner = build_fake_load(tmp_path, REMOVE_PATH)
    kept = tmp_path / saveload.GUEST_PATH.decode()
    kept.write_bytes(b"kept")

    output, returncode = run_load(runner, zero_guest(tmp_path), b"save", tmp_path)

    assert returncode == 0
    assert "remove refused 1\n" in output
    assert kept.read_bytes() == b"kept"


@pytest.mark.parametrize("body", [UNRESOLVED_CALL, FWRITE])
def test_call_outside_load_path_stops_without_report(tmp_path: Path, body: str) -> None:
    runner = build_fake_load(tmp_path, body)

    output, returncode = run_load(runner, zero_guest(tmp_path), b"save", tmp_path)

    assert returncode == FATAL
    assert "status" not in output


def test_short_guest_memory_is_refused(tmp_path: Path) -> None:
    runner = build_fake_load(tmp_path, "0")

    output, returncode = run_load(runner, zero_guest(tmp_path, size=4096), b"save", tmp_path)

    assert returncode == USAGE
    assert "status" not in output


# A loaded map 4 wide and 2 high for player 1. The fake is_known gives 1 and
# the fake veh_at gives 7 for every tile.
SMALL_MAP_LOADED = "(*at(0x00949870) = 4, *at(0x00949874) = 2, *at(0x00939284) = 1, 0u)"


def test_tile_off_map_or_off_parity_never_reaches_guest(tmp_path: Path) -> None:
    runner = build_fake_load(tmp_path, SMALL_MAP_LOADED)
    tiles = ("2", "0", "1", "0", "4", "0", "-1", "1", "513", "1")

    output, returncode = run_load(runner, zero_guest(tmp_path), b"save", tmp_path, tiles)

    assert returncode == 0
    assert "known-tiles 4 of 4\n" in output
    assert "tile 2,0 is_known 1 veh_at 7\n" in output
    for invalid in ("1,0", "4,0", "-1,1", "513,1"):
        assert f"tile {invalid} invalid\n" in output


def test_map_csv_lists_every_tile_of_the_grid_and_nothing_else(tmp_path: Path) -> None:
    runner = build_fake_load(tmp_path, SMALL_MAP_LOADED)

    output, returncode = run_load(runner, zero_guest(tmp_path), b"save", tmp_path, ("--map-csv",))

    assert returncode == 0
    assert output == "x,y,is_known,veh_at\n0,0,1,7\n2,0,1,7\n1,1,1,7\n3,1,1,7\n"


@pytest.mark.parametrize(
    "body",
    [
        SMALL_MAP_LOADED.replace("0u)", "1u)"),
        "0",
        SMALL_MAP_LOADED.replace("0u)", "*at(0x009B228C) = 1, 0u)"),
    ],
    ids=["load-status-1", "map-0x0", "vehicle-error-shown"],
)
def test_map_csv_without_a_scannable_map_prints_no_csv(tmp_path: Path, body: str) -> None:
    runner = build_fake_load(tmp_path, body)

    output, returncode = run_load(runner, zero_guest(tmp_path), b"save", tmp_path, ("--map-csv",))

    assert returncode == USAGE
    assert output == ""


# is_known leaves one word on the guest stack on row 1, after row 0 returned clean.
DIRTY_ON_ROW_1 = "void sub_00579840(void) { g_eax = 1; g_esp += at(g_esp)[2] == 1u ? 8u : 4u; }"


def test_map_csv_stopped_mid_scan_prints_no_partial_csv(tmp_path: Path) -> None:
    runner = build_fake_load(tmp_path, SMALL_MAP_LOADED, DIRTY_ON_ROW_1)

    output, returncode = run_load(runner, zero_guest(tmp_path), b"save", tmp_path, ("--map-csv",))

    assert returncode == FATAL
    assert output == ""
