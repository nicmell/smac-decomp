"""Load of an external Alien Crossfire save through the game's own load_daemon.

The guest starts from a cold image: the sections of terranx.exe at their
virtual addresses, with the two pieces of startup state that guest_memory
adds. The C runtime calls of the load path are host adapters with one contract
here, in the x86 oracle, and in runner/load.c, with the lifted code. Every
other routine that runs is original code.
"""

import struct
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from unicorn import UC_ARCH_X86, UC_HOOK_BLOCK, UC_HOOK_CODE, UC_MODE_32, Uc, UcError
from unicorn import x86_const as x86

from smac_port.comparison import ComparisonError, Execute
from smac_port.experiments import ABS, Function
from smac_port.pe import IMAGE_BASE, Image

# Guest layout, shared with runner/load.c.
STACK_BASE = 0x00300000
STACK_TOP = 0x003F0000
RUNTIME_BASE = 0x00A0C000
PATH_ADDRESS = RUNTIME_BASE
FILE_ADDRESS = RUNTIME_BASE + 0x100
EMPTY_LABEL = RUNTIME_BASE + 0x200
YEAR_BUFFER = RUNTIME_BASE + 0x300
LABEL_ENTRIES = RUNTIME_BASE + 0x1000
LABEL_COUNT = 1024
WINDOWS = 0x00A10000
WINDOW_SIZE = 0x1E000
HEAP_BASE = 0x00B00000
HEAP_END = 0x02B00000
RETURN_ADDRESS = 0xDEAD0000
PAGE = 0x1000
BLOCK_HEADER = 16
# The path that load_daemon receives. A path that contains "multi" selects the
# multiplayer branch of load_daemon, which calls a GUI object.
GUEST_PATH = b"external.SAV"

# Startup state that the cold image lacks. The game loads its label table
# (0x009B90F8, strings through the table object at 0x009B90D8) from its text
# files; the load reads one label to name the map file at 0x0094A2BC.
LABEL_STRINGS = 0x009B90D8
LABEL_TABLE = 0x009B90F8
# The game creates eight map windows at startup. The load reads their redraw
# flag at +0x1DD74 without a null check (0x00471240) and fills six of their
# fields, up to +0x1DDA0, from the save (0x005A6890).
WINDOW_SLOTS = range(0x007D3C3C, 0x007D3C5C, 4)


def _sub(start: int, end: int, *, noreturn_tail: bool = False) -> Function:
    return Function(f"sub_{start:08X}", start, end, noreturn_tail=noreturn_tail)


LOAD_DAEMON = Function("load_daemon", 0x005A9760, 0x005A9B19)
# Appends TurnCurrentNum + StartingMissionYear to a string: the year of the
# Load Game popup (0x005AAAB0).
YEAR_TEXT = _sub(0x005C89B0, 0x005C89E4)
IS_KNOWN = Function("is_known", 0x00579840, 0x00579896)
VEH_AT = Function("veh_at", 0x005BFE90, 0x005BFF9E)
# load_daemon, the game routines in its pcrecomp closure without those in
# UNREACHED, and YEAR_TEXT.
LOAD_LIFTED = (
    LOAD_DAEMON,
    _sub(0x0057D1F0, 0x0057D235),
    _sub(0x005A6AC0, 0x005A9279),
    _sub(0x005A66E0, 0x005A67A8),
    _sub(0x005A67B0, 0x005A6886),
    _sub(0x0050BA30, 0x0050BA4E),
    _sub(0x005910B0, 0x00591125),
    _sub(0x00591130, 0x00591208),
    _sub(0x00590ED0, 0x00591036),
    _sub(0x006169A0, 0x006169BB),
    _sub(0x006290E0, 0x00629109),
    _sub(0x00471240, 0x00471293),
    _sub(0x004711A0, 0x0047123B),
    _sub(0x00592940, 0x00592A74),
    _sub(0x0057DF00, 0x0057DF2F),
    _sub(0x005B38D0, 0x005B3919),
    _sub(0x00476B30, 0x00476B61),
    _sub(0x005A6890, 0x005A6AC0),
    _sub(0x00401100, 0x00401513),
    _sub(0x005D4680, 0x005D47CB, noreturn_tail=True),
    _sub(0x00600840, 0x00600859),
    _sub(0x005D4510, 0x005D453C),
    _sub(0x0059A220, 0x0059A2C3),
    _sub(0x005B9F20, 0x005B9F89),
    _sub(0x00532A90, 0x00532B63),
    _sub(0x00532B70, 0x00532C2B),
    ABS,
    YEAR_TEXT,
    IS_KNOWN,
    VEH_AT,
)

# C runtime routines of terranx.exe that host adapters replace, and the game's
# file open, which searches the install directories with FindFirstFileA.
ADAPTERS = {
    0x00634BB0: "open_game_file",
    0x00646855: "fgetc",
    0x00646178: "fread",
    0x00645598: "fclose",
    0x00645660: "strcmp",
    0x006468D0: "strstr",
    0x00646950: "remove",
    0x00645930: "memcpy",
    0x006465F0: "memset",
    0x00645460: "strcpy",
    0x00645470: "strcat",
    0x006453E0: "strlen",
    0x006470A6: "malloc",
    0x00644EF2: "free",
    0x00647132: "realloc",
    0x0064FC88: "itoa",
}
# Callees that a cold single-player load does not reach. A call stops the run.
UNREACHED = {
    0x00470F70: "the redraw of a window",
    0x00538FB0: "the seed of an iron-man save",
    0x005C5AE0: "the display after a load",
    0x0051E110: "the setup of several human players",
    0x0064603F: "fwrite",
    0x00644DFF: "exit",
    0x006262F0: "the log of a vehicle bit error",
}

# Fields that the Load Game popup reads after load_daemon returns.
TURN = 0x009A64D4
MISSION_YEAR = 0x009A64D8
STARTING_YEAR = 0x0094B4D0
DIFFICULTY = 0x009A64C4
PLAYER = 0x00939284
PLAYERS = 0x00946A50
PLAYER_SIZE = 1436
PLAYER_COUNT = 8
# Map and object arrays of OpenSMACX: MapLongitudeBounds and MapLatitudeBounds,
# Vehs[2049] and VehCurrentCount, Bases[512] and BaseCurrentCount. The unit
# array ends at 0x0096C85C, where the next global starts.
# Set once veh_at has shown its vehicle bit error; while it is 0, the error
# path of veh_at reaches 0x006262F0 first.
VEHICLE_ERROR_SHOWN = 0x009B228C
MAP_LIMIT = 512
MAP_WIDTH = 0x00949870
MAP_HEIGHT = 0x00949874
UNITS = 0x00952828
UNIT_SIZE = 52
UNIT_LIMIT = 2048
UNIT_COUNT = 0x009A64C8
BASES = 0x0097D040
BASE_SIZE = 308
BASE_LIMIT = 512
BASE_COUNT = 0x009A64CC
NAME_FIELDS = (("leader-name", 0x34), ("leader-title", 0x4C), ("faction-noun", 0x2E4))
NAME_LENGTH = 24

# Bytes that a report shows as they are; it shows the others as \\xHH.
PRINTED = frozenset(range(0x20, 0x7F)) - {ord("\\")}
FNV_OFFSET = 0xCBF29CE484222325
FNV_PRIME = 0x100000001B3
WORD_MASK = 0xFFFFFFFFFFFFFFFF
PRESERVED = {
    x86.UC_X86_REG_EBX: 0x11111111,
    x86.UC_X86_REG_EBP: 0x22222222,
    x86.UC_X86_REG_ESI: 0x33333333,
    x86.UC_X86_REG_EDI: 0x44444444,
}


class GuestError(Exception):
    """The guest left the load path or broke the contract of an adapter."""


def guest_memory(image: Image) -> bytes:
    """Return guest memory from the image base to the heap, before the load.

    Every section is at its virtual address. The runtime area after the image
    holds the guest path, empty labels for the label table, and one zeroed
    stand-in object per map window.
    """
    memory = bytearray(HEAP_BASE - IMAGE_BASE)
    for section in image.sections:
        data = image.mapped(section)
        memory[section.virtual_address : section.virtual_address + len(data)] = data

    def put(address: int, *values: int) -> None:
        struct.pack_into(f"<{len(values)}I", memory, address - IMAGE_BASE, *values)

    memory[PATH_ADDRESS - IMAGE_BASE : PATH_ADDRESS - IMAGE_BASE + len(GUEST_PATH)] = GUEST_PATH
    put(LABEL_ENTRIES, *[EMPTY_LABEL] * LABEL_COUNT)
    put(LABEL_STRINGS + 4, EMPTY_LABEL, 0, 1)
    put(LABEL_TABLE, LABEL_ENTRIES)
    for index, slot in enumerate(WINDOW_SLOTS):
        put(slot, WINDOWS + WINDOW_SIZE * index)
    return bytes(memory)


def digest(data: bytes) -> int:
    """Return FNV-1a over the little-endian 64-bit words of data, as runner/load.c does."""
    value = FNV_OFFSET
    for (word,) in struct.iter_unpack("<Q", data):
        value = ((value ^ word) * FNV_PRIME) & WORD_MASK
    return value


def _text(raw: bytes) -> str:
    end = raw.find(b"\0")
    kept = raw if end < 0 else raw[:end]
    return "".join(chr(b) if b in PRINTED else f"\\x{b:02X}" for b in kept)


@dataclass(frozen=True)
class Read:
    """One transfer from the save into guest memory."""

    offset: int
    length: int
    destination: int


@dataclass(frozen=True)
class Outcome:
    """The report of a load, with the reads that the oracle traced."""

    report: str
    reads: tuple[Read, ...]


@dataclass
class _File:
    data: bytes
    position: int = 0
    open: bool = False
    reads: list[Read] = field(default_factory=list)


class LoadMachine:
    """The original x86 load path under Unicorn, with the adapters of ADAPTERS."""

    def __init__(self, guest: bytes, save: bytes) -> None:
        """Map stack and guest memory up to the heap end, and hook adapters and stray code."""
        if len(guest) != HEAP_BASE - IMAGE_BASE:
            message = f"guest memory has {len(guest)} bytes, expected {HEAP_BASE - IMAGE_BASE}"
            raise GuestError(message)
        self.uc = Uc(UC_ARCH_X86, UC_MODE_32)
        self.uc.mem_map(STACK_BASE, HEAP_END - STACK_BASE)
        self.uc.mem_map(RETURN_ADDRESS, PAGE)
        self.uc.mem_write(IMAGE_BASE, guest)
        self.file = _File(save)
        self.heap_top = HEAP_BASE
        self.refused_removes = 0
        self.error: str | None = None
        self.ranges = [(function.start, function.end) for function in LOAD_LIFTED]
        self.uc.hook_add(UC_HOOK_BLOCK, self._on_block)
        for address, name in ADAPTERS.items():
            handler = getattr(self, f"_{name}")
            self.uc.hook_add(UC_HOOK_CODE, self._adapter(handler), begin=address, end=address)

    def _fail(self, message: str) -> None:
        if self.error is None:
            self.error = message
        self.uc.emu_stop()

    def _on_block(self, _uc: Uc, address: int, _size: int, _data: object) -> None:
        if address in ADAPTERS or address == RETURN_ADDRESS:
            return
        if address in UNREACHED:
            self._fail(f"called {UNREACHED[address]} at 0x{address:08X}")
        elif not any(start <= address < end for start, end in self.ranges):
            self._fail(f"executed 0x{address:08X}, outside the load path")

    def _adapter(
        self, handler: Callable[[list[int]], int]
    ) -> Callable[[Uc, int, int, object], None]:
        def hook(uc: Uc, _address: int, _size: int, _data: object) -> None:
            esp = uc.reg_read(x86.UC_X86_REG_ESP)
            returned_to, *arguments = struct.unpack("<5I", uc.mem_read(esp, 20))
            try:
                result = handler(arguments)
            except GuestError as error:
                self._fail(str(error))
                return
            uc.reg_write(x86.UC_X86_REG_EAX, result & 0xFFFFFFFF)
            uc.reg_write(x86.UC_X86_REG_ESP, esp + 4)
            uc.reg_write(x86.UC_X86_REG_EIP, returned_to)

        return hook

    def read(self, address: int, length: int) -> bytes:
        """Return guest memory."""
        return bytes(self.uc.mem_read(address, length))

    def _string(self, address: int) -> bytes:
        value = bytearray()
        while (byte := self.read(address + len(value), 1)) != b"\0":
            value += byte
        return bytes(value)

    def _stream(self, address: int) -> None:
        if address != FILE_ADDRESS or not self.file.open:
            message = f"stream 0x{address:08X} is not the open save"
            raise GuestError(message)

    def _open_game_file(self, arguments: list[int]) -> int:
        if self._string(arguments[1]) != b"rb" or self.file.open:
            message = "open_game_file: only one open for reading is supported"
            raise GuestError(message)
        self.file.open = True
        return FILE_ADDRESS

    def _fgetc(self, arguments: list[int]) -> int:
        self._stream(arguments[0])
        if self.file.position >= len(self.file.data):
            return -1
        self.file.position += 1
        return self.file.data[self.file.position - 1]

    def _fread(self, arguments: list[int]) -> int:
        buffer, size, count, stream = arguments
        self._stream(stream)
        if size == 0 or count == 0:
            return 0
        length = min(size * count, len(self.file.data) - self.file.position)
        self.uc.mem_write(buffer, self.file.data[self.file.position : self.file.position + length])
        self.file.reads.append(Read(self.file.position, length, buffer))
        self.file.position += length
        return length // size

    def _fclose(self, arguments: list[int]) -> int:
        self._stream(arguments[0])
        self.file.open = False
        return 0

    def _strcmp(self, arguments: list[int]) -> int:
        left, right = self._string(arguments[0]), self._string(arguments[1])
        return (left > right) - (left < right)

    def _strstr(self, arguments: list[int]) -> int:
        found = self._string(arguments[0]).find(self._string(arguments[1]))
        return 0 if found < 0 else arguments[0] + found

    def _remove(self, _arguments: list[int]) -> int:
        self.refused_removes += 1
        return -1

    def _memcpy(self, arguments: list[int]) -> int:
        destination, source, length = arguments[:3]
        self.uc.mem_write(destination, self.read(source, length))
        return destination

    def _memset(self, arguments: list[int]) -> int:
        destination, value, length = arguments[:3]
        self.uc.mem_write(destination, bytes([value & 0xFF]) * length)
        return destination

    def _strcpy(self, arguments: list[int]) -> int:
        self.uc.mem_write(arguments[0], self._string(arguments[1]) + b"\0")
        return arguments[0]

    def _strcat(self, arguments: list[int]) -> int:
        end = arguments[0] + len(self._string(arguments[0]))
        self.uc.mem_write(end, self._string(arguments[1]) + b"\0")
        return arguments[0]

    def _strlen(self, arguments: list[int]) -> int:
        return len(self._string(arguments[0]))

    def _malloc(self, arguments: list[int]) -> int:
        size = arguments[0]
        block = self.heap_top + BLOCK_HEADER
        top = (block + size + BLOCK_HEADER - 1) & ~(BLOCK_HEADER - 1)
        if top > HEAP_END:
            return 0
        self.uc.mem_write(self.heap_top, struct.pack("<I", size))
        self.heap_top = top
        return block

    def _check_block(self, block: int) -> None:
        if not HEAP_BASE + BLOCK_HEADER <= block < self.heap_top:
            message = f"free or realloc of 0x{block:08X}, not a heap block"
            raise GuestError(message)

    def _free(self, arguments: list[int]) -> int:
        if arguments[0] != 0:
            self._check_block(arguments[0])
        return 0

    def _realloc(self, arguments: list[int]) -> int:
        block, size = arguments[:2]
        if block == 0:
            return self._malloc([size])
        self._check_block(block)
        if size == 0:
            return 0
        old = struct.unpack("<I", self.read(block - BLOCK_HEADER, 4))[0]
        moved = self._malloc([size])
        if moved != 0:
            self.uc.mem_write(moved, self.read(block, min(old, size)))
        return moved

    def _itoa(self, arguments: list[int]) -> int:
        value, buffer, radix = arguments[:3]
        if radix != 10:  # noqa: PLR2004
            message = f"itoa with radix {radix}"
            raise GuestError(message)
        signed = struct.unpack("<i", struct.pack("<I", value))[0]
        self.uc.mem_write(buffer, str(signed).encode() + b"\0")
        return buffer

    def _call(self, function: Function, arguments: tuple[int, ...]) -> tuple[int, bool]:
        entry = STACK_TOP - 4 * (len(arguments) + 1)
        values = (RETURN_ADDRESS, *arguments)
        self.uc.mem_write(entry, struct.pack(f"<{len(values)}I", *values))
        self.uc.reg_write(x86.UC_X86_REG_ESP, entry)
        for register, value in PRESERVED.items():
            self.uc.reg_write(register, value)
        try:
            self.uc.emu_start(function.start, RETURN_ADDRESS)
        except UcError as error:
            eip = self.uc.reg_read(x86.UC_X86_REG_EIP)
            self._fail(f"{error} at 0x{eip:08X}")
        if self.error is not None:
            raise GuestError(self.error)
        clean = self.uc.reg_read(x86.UC_X86_REG_ESP) == entry + 4 and all(
            self.uc.reg_read(register) == value for register, value in PRESERVED.items()
        )
        return self.uc.reg_read(x86.UC_X86_REG_EAX), clean

    def _i32(self, address: int) -> int:
        return int(struct.unpack("<i", self.read(address, 4))[0])

    def _report(self, status: int, *, clean: bool) -> list[str]:
        """Return the report up to the year line, in the format of runner/load.c."""
        memory = self.read
        lines = [
            f"status {status}",
            f"returned {'clean' if clean else 'dirty'}",
            f"input {len(self.file.data)} bytes, read {self.file.position}",
            f"remove refused {self.refused_removes}",
            f"heap 0x{HEAP_BASE:08X}-0x{self.heap_top:08X}",
            f"digest memory {digest(memory(IMAGE_BASE, HEAP_BASE - IMAGE_BASE)):016x}",
            f"digest heap {digest(memory(HEAP_BASE, self.heap_top - HEAP_BASE)):016x}",
            f"turn {self._i32(TURN)}",
            f"starting-year {self._i32(STARTING_YEAR)}",
            f"mission-year {self._i32(MISSION_YEAR)}",
            f"difficulty {self._i32(DIFFICULTY)}",
        ]
        player = self._i32(PLAYER)
        lines.append(f"player {player}")
        if 0 <= player < PLAYER_COUNT:
            record = PLAYERS + PLAYER_SIZE * player
            lines += [
                f"{name} {_text(memory(record + offset, NAME_LENGTH))}"
                for name, offset in NAME_FIELDS
            ]
            if status == 0:
                lines += map_summary(memory, player)
        return lines

    def selection(self, player: int, tiles: Sequence[tuple[int, int]]) -> list[str]:
        """Return the lines of is_known on every tile and of is_known and veh_at on tiles.

        A tile off the map or with x + y odd is not passed to the guest.
        """
        width, height = self._i32(MAP_WIDTH), self._i32(MAP_HEIGHT)
        if not (0 < width <= MAP_LIMIT and 0 < height <= MAP_LIMIT) or self._i32(
            VEHICLE_ERROR_SHOWN
        ):
            return ["selection refused"]

        def call(function: Function, arguments: tuple[int, ...]) -> int:
            result, clean = self._call(function, arguments)
            if not clean:
                message = f"{function.name}{arguments} returned dirty"
                raise GuestError(message)
            return int(struct.unpack("<i", struct.pack("<I", result))[0])

        valid = [(x, y) for y in range(height) for x in range(y % 2, width, 2)]
        known = sum(call(IS_KNOWN, (x, y, player)) != 0 for x, y in valid)
        lines = [f"known-tiles {known} of {len(valid)}"]
        for x, y in tiles:
            if not (0 <= x < width and 0 <= y < height) or (x + y) % 2:
                lines.append(f"tile {x},{y} invalid")
                continue
            is_known = call(IS_KNOWN, (x, y, player))
            vehicle = call(VEH_AT, (x, y))
            lines.append(f"tile {x},{y} is_known {is_known} veh_at {vehicle}")
        return lines

    def load(self, tiles: Sequence[tuple[int, int]] = ()) -> Outcome:
        """Call load_daemon(GUEST_PATH, 0), then YEAR_TEXT, and report the outcome.

        After a successful load, the report ends with the lines of selection.
        """
        status, clean = self._call(LOAD_DAEMON, (PATH_ADDRESS, 0))
        lines = self._report(status, clean=clean)
        _, year_clean = self._call(YEAR_TEXT, (YEAR_BUFFER,))
        lines.append(f"popup-year {_text(self.read(YEAR_BUFFER, 16))}")
        lines.append(f"year-call {'clean' if year_clean else 'dirty'}")
        player = self._i32(PLAYER)
        if status == 0 and 0 <= player < PLAYER_COUNT:
            lines += self.selection(player, tiles)
        return Outcome("\n".join(lines) + "\n", tuple(self.file.reads))


SUMMARY_KEYS = (
    "map ",
    "own-bases ",
    "own-units ",
    "bases invalid",
    "units invalid",
    "known-tiles ",
    "tile ",
    "selection refused",
)


def map_summary(memory: Callable[[int, int], bytes], player: int) -> list[str]:
    """Return the map size and the bases and units of player, as runner/load.c prints them.

    Each item is its array index and tile; a unit also has its prototype. A
    count outside its array gives one invalid line and no item.
    """

    def i32(address: int) -> int:
        return int(struct.unpack("<i", memory(address, 4))[0])

    lines = [f"map {i32(MAP_WIDTH)}x{i32(MAP_HEIGHT)}"]
    base_count = i32(BASE_COUNT)
    if 0 <= base_count <= BASE_LIMIT:
        own = []
        for index in range(base_count):
            x, y, faction = struct.unpack("<hhB", memory(BASES + BASE_SIZE * index, 5))
            if faction == player:
                own.append(f"{index}({x},{y})")
        lines.append(f"own-bases {len(own)} of {base_count}: {' '.join(own)}".rstrip())
    else:
        lines.append(f"bases invalid count {base_count}")
    unit_count = i32(UNIT_COUNT)
    if 0 <= unit_count <= UNIT_LIMIT:
        own = []
        for index in range(unit_count):
            record = memory(UNITS + UNIT_SIZE * index, 15)
            x, y, prototype, faction = struct.unpack("<hh6xh2xB", record)
            if faction == player:
                own.append(f"{index}({x},{y})p{prototype}")
        lines.append(f"own-units {len(own)} of {unit_count}: {' '.join(own)}".rstrip())
    else:
        lines.append(f"units invalid count {unit_count}")
    return lines


def turn_offset(reads: Sequence[Read]) -> int:
    """Return the file offset of the four bytes that the last read into TURN copied.

    The read must cover the whole field: a counterfactual that changed bytes
    which fill only part of it would not show in the turn.
    """
    for read in reversed(reads):
        if read.destination < TURN + 4 and read.destination + read.length > TURN:
            if not read.destination <= TURN <= read.destination + read.length - 4:
                message = f"read at file offset {read.offset} fills only part of the turn"
                raise GuestError(message)
            return read.offset + TURN - read.destination
    message = "no read of the save reached the turn"
    raise GuestError(message)


TURN_CHANGE = 100


@dataclass(frozen=True)
class Case:
    """One save given to the runner, with the report of the x86 oracle on it."""

    name: str
    save: bytes
    expected: str


def _field(report: str, key: str) -> str:
    values = [line[len(key) + 1 :] for line in report.splitlines() if line.startswith(f"{key} ")]
    if len(values) != 1:
        message = f"report without one {key} line:\n{report}"
        raise GuestError(message)
    return values[0]


def _require(condition: bool, what: str, report: str) -> None:  # noqa: FBT001
    if not condition:
        message = f"oracle: {what}:\n{report}"
        raise GuestError(message)


def cases(
    name: str, save: bytes, guest: bytes, tiles: Sequence[tuple[int, int]] = ()
) -> tuple[Case, Case, Case]:
    """Return the save, its first half, and the save with the turn changed, with oracle reports.

    The oracle must load the save cleanly, fail on the first half, and show
    the changed turn, which it finds through the reads that it traced.
    """
    stem = name.rsplit(".", 1)[0]
    real = LoadMachine(guest, save).load(tiles)
    for key, value in (("status", "0"), ("returned", "clean"), ("year-call", "clean")):
        _require(_field(real.report, key) == value, f"{name} gives {key} not {value}", real.report)

    truncated = save[: len(save) // 2]
    short = LoadMachine(guest, truncated).load(tiles)
    _require(_field(short.report, "status") != "0", "the first half loads", short.report)

    offset = turn_offset(real.reads)
    turn = int.from_bytes(save[offset : offset + 4], "little", signed=True)
    changed_turn = (turn + TURN_CHANGE).to_bytes(4, "little", signed=True)
    changed = save[:offset] + changed_turn + save[offset + 4 :]
    counterfactual = LoadMachine(guest, changed).load(tiles)
    _require(
        _field(counterfactual.report, "status") == "0"
        and _field(counterfactual.report, "turn") == str(turn + TURN_CHANGE),
        f"the turn at file offset {offset} does not reach the report",
        counterfactual.report,
    )
    return (
        Case(name, save, real.report),
        Case(f"{stem}-half.SAV", truncated, short.report),
        Case(f"{stem}-turn.SAV", changed, counterfactual.report),
    )


def check_all(
    cases: Sequence[Case],
    guest: str,
    tiles: Sequence[tuple[int, int]],
    execute: Execute,
    log: Callable[[str], None],
) -> None:
    """Require the runner report on every case to equal the oracle report, byte for byte."""
    for case in cases:
        argument = " ".join([guest, *(str(value) for tile in tiles for value in tile)])
        output, returncode = execute(argument, case.name)
        if returncode != 0 or output != case.expected:
            message = (
                f"{case.name}: runner (exit {returncode}) differs from the oracle.\n"
                f"runner:\n{output}oracle:\n{case.expected}"
            )
            raise ComparisonError(message)
        fields = ", ".join(
            f"{key} {_field(case.expected, key)}" for key in ("status", "turn", "popup-year")
        )
        log(f"{case.name}: same report as the oracle, {fields}")
        for line in case.expected.splitlines():
            if line.startswith(SUMMARY_KEYS):
                log(f"  {line}")
