import struct

import pytest

from smac_port import saveload
from smac_port.saveload import Read


def test_turn_offset_follows_last_read_into_turn() -> None:
    reads = (
        Read(offset=0x10, length=0x100, destination=saveload.TURN - 0x20),
        Read(offset=0x400, length=8, destination=saveload.TURN - 4),
        Read(offset=0x800, length=4, destination=saveload.TURN + 0x40),
    )

    assert saveload.turn_offset(reads) == 0x404


def test_turn_offset_refuses_read_that_fills_part_of_turn() -> None:
    reads = (Read(offset=0x400, length=2, destination=saveload.TURN + 2),)

    with pytest.raises(saveload.GuestError):
        saveload.turn_offset(reads)


START = saveload.MAP_WIDTH


def zeroed() -> bytearray:
    """Guest memory from the map size to the base count."""
    return bytearray(saveload.BASE_COUNT + 4 - START)


def put(memory: bytearray, address: int, fmt: str, *values: int) -> None:
    struct.pack_into(fmt, memory, address - START, *values)


def summary(memory: bytearray, player: int) -> list[str]:
    return saveload.map_summary(
        lambda address, length: bytes(memory[address - START : address - START + length]), player
    )


def test_map_summary_lists_only_units_and_bases_of_player() -> None:
    memory = zeroed()
    put(memory, saveload.MAP_WIDTH, "<2i", 48, 48)
    put(memory, saveload.UNIT_COUNT, "<2i", 2, 2)
    put(memory, saveload.UNITS, "<hh6xh2xB", 32, 20, 2, 1)
    put(memory, saveload.UNITS + saveload.UNIT_SIZE, "<hh6xh2xB", 5, 7, 9, 3)
    put(memory, saveload.BASES, "<hhB", 32, 20, 1)
    put(memory, saveload.BASES + saveload.BASE_SIZE, "<hhB", 1, 1, 0)

    lines = summary(memory, player=1)

    assert lines == ["map 48x48", "own-bases 1 of 2: 0(32,20)", "own-units 1 of 2: 0(32,20)p2"]


def test_map_summary_refuses_counts_beyond_arrays() -> None:
    memory = zeroed()
    put(memory, saveload.UNIT_COUNT, "<2i", saveload.UNIT_LIMIT + 1, saveload.BASE_LIMIT + 1)

    lines = summary(memory, player=1)

    assert lines[1:] == [
        f"bases invalid count {saveload.BASE_LIMIT + 1}",
        f"units invalid count {saveload.UNIT_LIMIT + 1}",
    ]
