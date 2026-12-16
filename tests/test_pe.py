import struct
from pathlib import Path

import pytest

from smac_port import pe


def write_pe_with_terranx_layout(path: Path) -> None:
    """Write a PE32 whose headers and section table match terranx.exe, with zeroed contents."""
    sections = pe.EXPECTED_SECTIONS
    header_size = 0x1000
    pe_offset = 0x80
    optional_size = 0xE0
    file_size = max(section.raw_offset + section.raw_size for section in sections)
    image = bytearray(file_size)
    image[0:2] = b"MZ"
    struct.pack_into("<I", image, 0x3C, pe_offset)
    image[pe_offset : pe_offset + 4] = b"PE\0\0"
    struct.pack_into("<HH", image, pe_offset + 4, 0x14C, len(sections))
    struct.pack_into("<H", image, pe_offset + 20, optional_size)
    optional = pe_offset + 24
    struct.pack_into("<H", image, optional, 0x10B)
    struct.pack_into("<I", image, optional + 28, pe.IMAGE_BASE)
    struct.pack_into("<I", image, optional + 56, 0x60C000)
    struct.pack_into("<I", image, optional + 60, header_size)
    table = optional + optional_size
    for index, section in enumerate(sections):
        struct.pack_into(
            "<8sIIII",
            image,
            table + 40 * index,
            section.name.encode(),
            section.virtual_size,
            section.virtual_address,
            section.raw_size,
            section.raw_offset,
        )
    path.write_bytes(bytes(image))


def test_other_revision_with_terranx_layout_is_rejected(tmp_path: Path) -> None:
    other_revision = tmp_path / "terranx.exe"
    write_pe_with_terranx_layout(other_revision)

    with pytest.raises(pe.RevisionError):
        pe.load_terranx(other_revision)
