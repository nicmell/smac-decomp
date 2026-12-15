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
