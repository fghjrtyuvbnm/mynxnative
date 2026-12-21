"""Restore the game's native picture in the pinned 1.9.0 capture."""
from pathlib import Path

MAIN_BUILD = "cd57b23fa4bbad65803d9788c01821ee"
FIRST_ASPECT_CUT = 0xC61EF4
LAST_ASPECT_CUT = 0xF75BA4
NATIVE_720_HEIGHT = 0x1266124
ASPECT_CUT_COUNT = 38


def restore_native_picture(patched: Path) -> None:
    fixups = patched / "main.fixups.tsv"
    build = fixups.read_text(encoding="utf-8")
    assert f"# BUILD_ID\t{MAIN_BUILD}" in build

    cuts = patched / "main.cuts.tsv"
    lines = cuts.read_text(encoding="utf-8").splitlines()
    offsets = [line.partition("\t")[0] for line in lines]
    start = offsets.index(hex(FIRST_ASPECT_CUT))
    end = offsets.index(hex(LAST_ASPECT_CUT)) + 1
    assert end - start == ASPECT_CUT_COUNT
    assert "screen copy into a 16:9 picture" in lines[end - 1]

    binary = patched / "main.patched.bin"
    image = bytearray(binary.read_bytes())
    for row in lines[start:end]:
        addr, native, hooked, _ = row.split("\t", 3)
        pos, native, hooked = int(addr, 16), bytes.fromhex(native), bytes.fromhex(hooked)
        assert len(native) == len(hooked) == 4 and image[pos:pos + 4] == hooked, addr
        image[pos:pos + 4] = native

    assert image[NATIVE_720_HEIGHT:NATIVE_720_HEIGHT + 4] == bytes.fromhex("085ac0f2")
    binary.write_bytes(image)
    cuts.write_text("\n".join(lines[:start] + lines[end:]) + "\n", encoding="utf-8")
    remaining = [row for row in build.splitlines() if not row.startswith("# SCREEN_ASPECT\t")]
    fixups.write_text("\n".join(remaining) + "\n", encoding="utf-8")
    print(f"Restored {ASPECT_CUT_COUNT} native 16:9 display instructions.", flush=True)
