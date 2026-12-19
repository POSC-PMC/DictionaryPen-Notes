"""Dump dynamic symbols of an ELF32 file (no external tools required).

    python dynsyms.py <file.so> [--undefined] [--defined] [--grep TEXT] [--json]

Undefined symbols (st_shndx == 0) are what the file expects the host process /
its dependencies to export; defined ones are what it provides to the host.
"""
from __future__ import annotations

import json
import struct
import sys

SHT_DYNSYM = 11
STB_GLOBAL, STB_WEAK = 1, 2


def sections(data: bytes) -> list[dict]:
    (_t, _m, _v, _e, _ph, e_shoff, _f, _eh, _pe, _pn, e_shentsize, e_shnum,
     _shstr) = struct.unpack_from("<HHIIIIIHHHHHH", data, 16)
    out = []
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        (name, stype, flags, addr, sh_offset, sh_size, link, info, align,
         entsize) = struct.unpack_from("<IIIIIIIIII", data, off)
        out.append({"name_off": name, "type": stype, "flags": flags,
                    "addr": addr, "offset": sh_offset, "size": sh_size,
                    "link": link, "info": info, "align": align,
                    "entsize": entsize})
    return out


def dynsyms(path: str) -> list[dict]:
    data = open(path, "rb").read()
    if data[:4] != b"\x7fELF" or data[4] != 1:
        raise ValueError("need a 32-bit ELF")
    secs = sections(data)
    sym = next((s for s in secs if s["type"] == SHT_DYNSYM), None)
    if not sym:
        return []
    strtab = secs[sym["link"]]
    out = []
    count = sym["size"] // 16
    for i in range(count):
        off = sym["offset"] + i * 16
        st_name, st_value, st_size, st_info, st_other, st_shndx = struct.unpack_from(
            "<IIIBBH", data, off)
        if st_name == 0:
            continue
        start = strtab["offset"] + st_name
        name = data[start:data.find(b"\x00", start)].decode("latin1")
        out.append({"name": name, "value": st_value, "size": st_size,
                    "bind": st_info >> 4, "type": st_info & 0xF,
                    "shndx": st_shndx, "index": i})
    return out


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    path = argv[1]
    want_undef = "--undefined" in argv
    want_def = "--defined" in argv
    grep = None
    for i, a in enumerate(argv):
        if a == "--grep" and i + 1 < len(argv):
            grep = argv[i + 1].lower()
    try:
        syms = dynsyms(path)
    except (OSError, ValueError, struct.error) as exc:
        print("cannot read %s: %s" % (path, exc))
        return 2

    rows = []
    for s in syms:
        if want_undef and s["shndx"] != 0:
            continue
        if want_def and s["shndx"] == 0:
            continue
        if grep and grep not in s["name"].lower():
            continue
        rows.append(s)

    if "--json" in argv:
        print(json.dumps([{"name": r["name"], "undefined": r["shndx"] == 0,
                           "bind": r["bind"]} for r in rows], indent=2))
    else:
        for r in rows:
            print("%s %s" % ("U" if r["shndx"] == 0 else "D", r["name"]))
    print("# %d symbol(s) shown, %d total" % (len(rows), len(syms)), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
