"""ELF ABI gate for X5 (armv7 hard-float, glibc 2.23).

Parses a .so/.o without external tools and reports:
  * class / machine / ABI flags (must be ELF32, EM_ARM, EABI5 + hard-float)
  * DT_NEEDED sonames
  * required GLIBC_*/GLIBCXX_*/CXXABI_* symbol versions (from .gnu.version_r)
  * whether any version exceeds the device ceiling

Usage:
    python elfcheck.py <file.so> [--device-glibc 2.23] [--max-glibc 2.17] [--json]

Exit code 0 = pass, 1 = ABI violation, 2 = unreadable file.
"""
from __future__ import annotations

import json
import struct
import sys

EM_ARM = 40
EF_ARM_ABI_FLOAT_HARD = 0x400

SHT_DYNAMIC = 6
SHT_DYNSYM = 11
SHT_GNU_VERNEED = 0x6FFFFFFE
DT_NEEDED = 1

GLIBC_PREFIXES = ("GLIBC_", "GLIBCXX_", "CXXABI_", "GCC_")


def _ver_tuple(text: str) -> tuple[int, ...]:
    parts = text.split("_", 1)[-1].split(".")
    out = []
    for p in parts:
        try:
            out.append(int(p))
        except ValueError:
            break
    return tuple(out)


def parse(path: str) -> dict:
    with open(path, "rb") as fh:
        data = fh.read()

    if data[:4] != b"\x7fELF":
        raise ValueError("not an ELF file")
    ei_class, ei_data = data[4], data[5]
    if ei_class != 1:
        raise ValueError("not ELF32 (ei_class=%d)" % ei_class)
    if ei_data != 1:
        raise ValueError("not little-endian (ei_data=%d)" % ei_data)

    (e_type, e_machine, _e_version, _e_entry, _e_phoff, e_shoff, e_flags,
     _e_ehsize, _e_phentsize, _e_phnum, e_shentsize, e_shnum,
     _e_shstrndx) = struct.unpack_from("<HHIIIIIHHHHHH", data, 16)

    sections = []
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        (sh_name, sh_type, _flags, _addr, sh_offset, sh_size, sh_link, _info,
         _align, sh_entsize) = struct.unpack_from("<IIIIIIIIII", data, off)
        sections.append({"name_off": sh_name, "type": sh_type, "offset": sh_offset,
                         "size": sh_size, "link": sh_link,
                         "entsize": sh_entsize})

    needed = []
    dyn = next((s for s in sections if s["type"] == SHT_DYNAMIC), None)
    if dyn:
        dstr = sections[dyn["link"]]
        n = dyn["size"] // 8
        for i in range(n):
            tag, val = struct.unpack_from("<iI", data, dyn["offset"] + i * 8)
            if tag == 0:  # DT_NULL
                break
            if tag == DT_NEEDED:
                start = dstr["offset"] + val
                end = data.find(b"\x00", start)
                needed.append(data[start:end].decode("latin1"))

    required = []
    verneed = next((s for s in sections if s["type"] == SHT_GNU_VERNEED), None)
    if verneed:
        dstr = sections[verneed["link"]]
        pos = verneed["offset"]
        while True:
            vn_version, vn_cnt, _vn_file, vn_aux, vn_next = struct.unpack_from(
                "<HHIII", data, pos)
            aux = pos + vn_aux
            for _ in range(vn_cnt):
                _hash, _flags, _other, vna_name, vna_next = struct.unpack_from(
                    "<IHHII", data, aux)
                start = dstr["offset"] + vna_name
                end = data.find(b"\x00", start)
                required.append(data[start:end].decode("latin1"))
                if vna_next == 0:
                    break
                aux += vna_next
            if vn_next == 0:
                break
            pos += vn_next
            if vn_version == 0:
                break

    required = sorted(set(required))
    dyn_syms = 0
    dsym = next((s for s in sections if s["type"] == SHT_DYNSYM), None)
    if dsym:
        dyn_syms = dsym["size"] // 16

    return {
        "path": path,
        "class": "ELF32" if ei_class == 1 else "ELF%d" % ei_class,
        "machine": "ARM" if e_machine == EM_ARM else "machine_%d" % e_machine,
        "machine_id": e_machine,
        "type": e_type,
        "flags": "0x%x" % e_flags,
        "abi_float_hard": bool(e_flags & EF_ARM_ABI_FLOAT_HARD),
        "needed": needed,
        "required_versions": required,
        "dynsym_count": dyn_syms,
    }


def check(info: dict, device_glibc: str = "2.23", max_glibc: str = "2.17") -> list[str]:
    errors = []
    if info["type"] != 3 or int(info["flags"], 16) >> 24 != 5 or not info["dynsym_count"]:
        errors.append("expected EABI5 dynamic module with symbols")
    if info["machine_id"] != EM_ARM:
        errors.append("machine is %s, expected ARM (armv7)" % info["machine"])
    if not info["abi_float_hard"]:
        errors.append("EABI float ABI is soft/unknown, expected hard-float")
    ceil = _ver_tuple("GLIBC_" + device_glibc)
    cap = _ver_tuple("GLIBC_" + max_glibc)
    for v in info["required_versions"]:
        if v.startswith("GLIBC_"):
            if _ver_tuple(v) > ceil:
                errors.append("%s exceeds device glibc %s" % (v, device_glibc))
            elif _ver_tuple(v) > cap:
                errors.append("%s exceeds project gate %s (toolchain newer than "
                              "device; rebuild with an older target)"
                              % (v, max_glibc))
        elif v.startswith("GLIBCXX_"):
            # device libstdc++ is 6.0.22 -> GLIBCXX_3.4.22; link C++ statically
            if _ver_tuple(v) > (3, 4, 22):
                errors.append("%s needs newer libstdc++ than device 6.0.22 "
                              "(link with -static-libstdc++)" % v)
    return errors


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    path = argv[1]
    device_glibc, max_glibc, as_json = "2.23", "2.17", "--json" in argv
    for i, a in enumerate(argv):
        if a == "--device-glibc" and i + 1 < len(argv):
            device_glibc = argv[i + 1]
        if a == "--max-glibc" and i + 1 < len(argv):
            max_glibc = argv[i + 1]
    try:
        info = parse(path)
    except (OSError, ValueError, struct.error) as exc:
        print("cannot read %s: %s" % (path, exc))
        return 2

    errors = check(info, device_glibc, max_glibc)
    info["errors"] = errors
    info["ok"] = not errors
    if as_json:
        print(json.dumps(info, ensure_ascii=False, indent=2))
    else:
        print("file        : %s" % info["path"])
        print("class       : %s / %s / flags %s (hard-float=%s)"
              % (info["class"], info["machine"], info["flags"],
                 info["abi_float_hard"]))
        print("needed      : %s" % (", ".join(info["needed"]) or "-"))
        print("versions    : %s" % (", ".join(info["required_versions"]) or "-"))
        print("dynsym      : %d entries" % info["dynsym_count"])
        print("verdict     : %s" % ("PASS" if info["ok"] else "FAIL"))
        for e in errors:
            print("  ! %s" % e)
    return 0 if info["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
