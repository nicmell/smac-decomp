"""Identification of the Alien Crossfire executable and reads of its sections by address."""

import hashlib
import struct
from dataclasses import dataclass
from pathlib import Path

TERRANX_SHA256 = "573fd44cf18392da7cd048e2d8c24a8e130034364f374647e34e79a6c621d6f4"
IMAGE_BASE = 0x00400000
I386_MACHINE = 0x14C
PE32_MAGIC = 0x10B


@dataclass(frozen=True)
class Section:
    """One entry of the PE section table, with addresses relative to the image base."""

    name: str
    virtual_size: int
    virtual_address: int
    raw_size: int
    raw_offset: int


EXPECTED_SECTIONS = (
    Section(".text", 0x2629C5, 0x1000, 0x263000, 0x1000),
    Section(".data", 0x3401F8, 0x282000, 0x26000, 0x282000),
)


class RevisionError(Exception):
    """The file is not the revision of terranx.exe that the addresses describe."""


@dataclass(frozen=True)
class Image:
    """The verified file, with its section table."""

    data: bytes
    size_of_image: int
    sections: tuple[Section, ...]

    def section_at(self, address: int) -> Section:
        """Return the section whose virtual range holds the absolute address."""
        rva = address - IMAGE_BASE
        for section in self.sections:
            if section.virtual_address <= rva < section.virtual_address + section.virtual_size:
                return section
        message = f"0x{address:08X} is in no section"
        raise RevisionError(message)

    def read(self, start: int, end: int) -> bytes:
        """Return the file bytes for the absolute addresses [start, end) of one section."""
        section = self.section_at(start)
        offset = start - IMAGE_BASE - section.virtual_address
        if end <= start or offset + (end - start) > min(section.raw_size, section.virtual_size):
            message = f"0x{start:08X}-0x{end:08X} leaves the file data of {section.name}"
            raise RevisionError(message)
        return self.data[section.raw_offset + offset : section.raw_offset + offset + end - start]

    def mapped(self, section: Section) -> bytes:
        """Return the section as loaded: file data, then zeros up to its virtual size."""
        stored = self.data[section.raw_offset : section.raw_offset + section.raw_size]
        return stored[: section.virtual_size].ljust(section.virtual_size, b"\0")


def _parse_sections(data: bytes) -> tuple[int, tuple[Section, ...]]:
    pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
    if data[:2] != b"MZ" or data[pe_offset : pe_offset + 4] != b"PE\0\0":
        message = "not a PE file"
        raise RevisionError(message)
    machine, count = struct.unpack_from("<HH", data, pe_offset + 4)
    optional_size = struct.unpack_from("<H", data, pe_offset + 20)[0]
    optional = pe_offset + 24
    magic = struct.unpack_from("<H", data, optional)[0]
    image_base = struct.unpack_from("<I", data, optional + 28)[0]
    size_of_image = struct.unpack_from("<I", data, optional + 56)[0]
    if (machine, magic, image_base) != (I386_MACHINE, PE32_MAGIC, IMAGE_BASE):
        message = "not a PE32 i386 image based at 0x00400000"
        raise RevisionError(message)
    sections = []
    for index in range(count):
        name, *fields = struct.unpack_from("<8sIIII", data, optional + optional_size + 40 * index)
        sections.append(Section(name.rstrip(b"\0").decode("latin-1"), *fields))
    return size_of_image, tuple(sections)


def load_terranx(path: Path) -> Image:
    """Read terranx.exe and refuse any file other than the known revision."""
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != TERRANX_SHA256:
        message = f"{path}: SHA-256 {digest}, expected {TERRANX_SHA256}"
        raise RevisionError(message)
    size_of_image, sections = _parse_sections(data)
    missing = [section.name for section in EXPECTED_SECTIONS if section not in sections]
    if missing:
        message = f"{path}: section table differs from the known revision: {missing}"
        raise RevisionError(message)
    return Image(data, size_of_image, sections)
