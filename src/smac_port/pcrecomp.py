"""The pinned revision of pcrecomp, and the lift of routines of terranx.exe to C with it."""

import hashlib
import importlib.util
import re
import shutil
import tarfile
import tempfile
import urllib.request
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

from capstone import CS_ARCH_X86, CS_MODE_32, Cs

from smac_port.experiments import Function
from smac_port.pe import IMAGE_BASE, Image

COMMIT = "904ac3129d0c9d05efbeec19a1dce6abbe7f5d26"
ARCHIVE_URL = f"https://codeload.github.com/sp00nznet/pcrecomp/tar.gz/{COMMIT}"
ARCHIVE_SHA256 = "02c667cda7e77e282b77bb9a91d944073de1a046c5e659c682746166371a4d14"
RUNTIME_HEADER = Path("runtime") / "recomp32" / "recomp_types.h"
SYMBOL = re.compile(r"\bsub_[0-9A-F]{8}\b")


class DependencyError(Exception):
    """The pcrecomp archive is missing, altered or unusable."""


def fetch(deps: Path) -> Path:
    """Return the pcrecomp tree under deps, downloading and checking its archive when absent."""
    tree = deps / f"pcrecomp-{COMMIT}"
    if (tree / RUNTIME_HEADER).is_file():
        return tree
    deps.mkdir(parents=True, exist_ok=True)
    archive = deps / f"pcrecomp-{COMMIT}.tar.gz"
    if not archive.is_file():
        with urllib.request.urlopen(ARCHIVE_URL, timeout=60) as response:
            archive.write_bytes(response.read())
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if digest != ARCHIVE_SHA256:
        archive.unlink()
        message = f"pcrecomp archive SHA-256 {digest}, expected {ARCHIVE_SHA256}"
        raise DependencyError(message)
    with tempfile.TemporaryDirectory(dir=deps) as staging, tarfile.open(archive) as bundle:
        bundle.extractall(staging, filter="data")
        shutil.move(Path(staging) / tree.name, tree)
    return tree


def _generate_module(tree: Path) -> ModuleType:
    path = tree / "tools" / "lift" / "generate.py"
    spec = importlib.util.spec_from_file_location("pcrecomp_generate", path)
    if spec is None or spec.loader is None:
        message = f"cannot load {path}"
        raise DependencyError(message)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _lift_one(generate: ModuleType, image: Image, function: Function) -> str:
    text = image.section_at(function.start)
    if image.section_at(function.end - 1) != text or text.name != ".text":
        message = f"{function.name} is not inside .text"
        raise DependencyError(message)
    disassembler = Cs(CS_ARCH_X86, CS_MODE_32)
    disassembler.detail = True
    instructions, leaders = generate.linear_disassemble_function(
        disassembler,
        image.mapped(text),
        IMAGE_BASE + text.virtual_address,
        function.start,
        function.end,
    )
    covered = sum(instruction.size for instruction in instructions)
    last = instructions[-1]
    ends = last.mnemonic == "call" if function.noreturn_tail else last.is_ret
    if covered != function.end - function.start or not ends:
        message = f"{function.name}: decoded {covered} bytes not ending in ret"
        raise DependencyError(message)
    lifter = generate.Lifter(iat_map={})
    code = generate.lift_function_linear(
        lifter, function.symbol, instructions, leaders, function.start
    )
    if not isinstance(code, str):
        message = f"{function.name}: pcrecomp returned {type(code).__name__}"
        raise DependencyError(message)
    return code


def lift(tree: Path, image: Image, functions: Sequence[Function]) -> str:
    """Return one C translation unit with the lifted functions.

    The unit declares every routine that it defines or calls, so the routines
    can come in any order and the callees that it does not define can come
    from the runner.
    """
    generate = _generate_module(tree)
    bodies = [_lift_one(generate, image, function) for function in functions]
    symbols = sorted({symbol for body in bodies for symbol in SYMBOL.findall(body)})
    prelude = (
        f"/* Generated from terranx.exe by pcrecomp {COMMIT[:7]}. Do not edit. */\n"
        "#define RECOMP_GENERATED_CODE\n"
        '#include "recomp_types.h"\n\n'
    )
    declarations = "".join(f"void {symbol}(void);\n" for symbol in symbols)
    return prelude + declarations + "\n" + "\n\n".join(bodies) + "\n"
