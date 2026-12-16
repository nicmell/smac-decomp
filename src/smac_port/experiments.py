"""The routines of terranx.exe under test and the grids of inputs that exercise them."""

from collections.abc import Iterator
from dataclasses import dataclass


@dataclass(frozen=True)
class Function:
    """A routine of terranx.exe: absolute addresses [start, end) that end with its ret.

    With noreturn_tail, the range ends with a call to a routine that does not return.
    """

    name: str
    start: int
    end: int
    noreturn_tail: bool = False

    @property
    def symbol(self) -> str:
        """Return the C name that pcrecomp gives the lifted routine."""
        return f"sub_{self.start:08X}"


ABS = Function("abs", 0x00644F3A, 0x00644F45)
VECTOR_DIST = Function("vector_dist", 0x004F8090, 0x004F80CB)
MAP_DISTANCE = Function("map_distance", 0x005A5910, 0x005A5987)
LIFTED = (ABS, VECTOR_DIST, MAP_DISTANCE)

# Globals that MAP_DISTANCE reads: OpenSMACX MapIsFlat, MapLongitude and MapLongitudeBounds.
MAP_IS_FLAT = 0x0094988C
MAP_HALF_WIDTH = 0x0068FAF0
MAP_WIDTH = 0x00949870

MAP_WIDTHS = (32, 64, 80)
# Second destination row: same parity as the column, as Alien Crossfire tiles require.
MAP_FAR_ROW = 14
VECTOR_LIMIT = 64


@dataclass(frozen=True)
class Experiment:
    """A routine, the CSV of its cases, and the case count of its grid."""

    name: str
    function: Function
    header: str
    cases: int
    csv_sha256: str


VECTOR = Experiment(
    "vector-dist",
    VECTOR_DIST,
    "dx,dy,result",
    (2 * VECTOR_LIMIT + 1) ** 2,
    "f009b074fcac0f7f0ddfc92d11e363b5111327d650454a45e61161e9bad3ca09",
)
MAP = Experiment(
    "map-distance",
    MAP_DISTANCE,
    "width,flat,x1,y1,x2,y2,result",
    sum(2 * width * width * 2 for width in MAP_WIDTHS),
    "27199be688d66fdc6756bea9bd6e8bd93ca408a164e9fc439a4327bba294bb50",
)
EXPERIMENTS = (VECTOR, MAP)


def vector_cases() -> Iterator[tuple[int, int]]:
    """Yield (dx, dy) over the square from -64 to 64, edges included."""
    span = range(-VECTOR_LIMIT, VECTOR_LIMIT + 1)
    for dx in span:
        for dy in span:
            yield dx, dy


def map_cases() -> Iterator[tuple[int, int, int, int, int, int]]:
    """Yield (width, flat, x1, y1, x2, y2) for every pair of columns of each map shape."""
    for width in MAP_WIDTHS:
        for flat in (0, 1):
            for x1 in range(width):
                for x2 in range(width):
                    for y2 in (x2 % 2, MAP_FAR_ROW + x2 % 2):
                        yield width, flat, x1, x1 % 2, x2, y2
