"""Results of the original x86 routines, executed with Unicorn from the loaded image."""

import hashlib
import struct
from collections.abc import Iterable

from unicorn import UC_ARCH_X86, UC_MODE_32, Uc
from unicorn import x86_const as x86

from smac_port import experiments
from smac_port.pe import IMAGE_BASE, Image

PAGE = 0x1000
STACK_BASE = 0x00300000
STACK_TOP = 0x00310000
RETURN_ADDRESS = 0xDEAD0000
PRESERVED = {
    x86.UC_X86_REG_EBX: 0x11111111,
    x86.UC_X86_REG_EBP: 0x22222222,
    x86.UC_X86_REG_ESI: 0x33333333,
    x86.UC_X86_REG_EDI: 0x44444444,
}


class OracleError(Exception):
    """The original routine broke the calling convention."""


def _page_up(size: int) -> int:
    return (size + PAGE - 1) & ~(PAGE - 1)


class Machine:
    """An i386 machine with the sections of terranx.exe at their virtual addresses."""

    def __init__(self, image: Image) -> None:
        """Map the image, a stack below it, and the page of the return address."""
        self.unicorn = Uc(UC_ARCH_X86, UC_MODE_32)
        self.unicorn.mem_map(IMAGE_BASE, _page_up(image.size_of_image))
        for section in image.sections:
            self.unicorn.mem_write(IMAGE_BASE + section.virtual_address, image.mapped(section))
        self.unicorn.mem_map(STACK_BASE, STACK_TOP - STACK_BASE)
        self.unicorn.mem_map(RETURN_ADDRESS, PAGE)

    def write32(self, address: int, value: int) -> None:
        """Store a 32-bit little-endian value in guest memory."""
        self.unicorn.mem_write(address, struct.pack("<I", value & 0xFFFFFFFF))

    def call(self, function: experiments.Function, arguments: Iterable[int]) -> int:
        """Run a cdecl routine to its return and give EAX as a signed value."""
        values = list(arguments)
        entry = STACK_TOP - 4 * (len(values) + 1)
        self.unicorn.mem_write(entry, struct.pack(f"<I{len(values)}i", RETURN_ADDRESS, *values))
        self.unicorn.reg_write(x86.UC_X86_REG_ESP, entry)
        for register, value in PRESERVED.items():
            self.unicorn.reg_write(register, value)
        self.unicorn.emu_start(function.start, RETURN_ADDRESS)
        returned_to = self.unicorn.reg_read(x86.UC_X86_REG_EIP)
        stack = self.unicorn.reg_read(x86.UC_X86_REG_ESP)
        kept = all(self.unicorn.reg_read(reg) == value for reg, value in PRESERVED.items())
        if returned_to != RETURN_ADDRESS or stack != entry + 4 or not kept:
            message = f"{function.name}{tuple(values)}: returned without its cdecl state"
            raise OracleError(message)
        eax = self.unicorn.reg_read(x86.UC_X86_REG_EAX)
        return int(struct.unpack("<i", struct.pack("<I", eax))[0])


def vector_rows(machine: Machine) -> Iterable[tuple[int, ...]]:
    """Yield dx, dy and the result of vector_dist."""
    for dx, dy in experiments.vector_cases():
        yield dx, dy, machine.call(experiments.VECTOR_DIST, (dx, dy))


def map_rows(machine: Machine) -> Iterable[tuple[int, ...]]:
    """Yield the map shape, the two tiles and the result of the map distance."""
    for width, flat, x1, y1, x2, y2 in experiments.map_cases():
        machine.write32(experiments.MAP_WIDTH, width)
        machine.write32(experiments.MAP_HALF_WIDTH, width // 2)
        machine.write32(experiments.MAP_IS_FLAT, flat)
        result = machine.call(experiments.MAP_DISTANCE, (x1, y1, x2, y2))
        yield width, flat, x1, y1, x2, y2, result


def csv_text(experiment: experiments.Experiment, image: Image) -> str:
    """Return the CSV of every case, with CRLF line ends, as recorded in ANALISI.md."""
    machine = Machine(image)
    rows = vector_rows(machine) if experiment is experiments.VECTOR else map_rows(machine)
    lines = [experiment.header, *(",".join(str(value) for value in row) for row in rows)]
    if len(lines) - 1 != experiment.cases:
        message = f"{experiment.name}: {len(lines) - 1} rows, expected {experiment.cases}"
        raise OracleError(message)
    text = "\r\n".join(lines) + "\r\n"
    digest = hashlib.sha256(text.encode()).hexdigest()
    if digest != experiment.csv_sha256:
        message = f"{experiment.name}: CSV SHA-256 {digest}, expected {experiment.csv_sha256}"
        raise OracleError(message)
    return text
