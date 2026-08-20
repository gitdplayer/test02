#!/usr/bin/env python3
"""B-01: Parse ELF dynamic symbols from an .so (arm64) without external deps."""
import struct
import sys


def read_cstr(data, off):
    end = data.find(b"\x00", off)
    return data[off:end].decode("ascii", "replace") if end > 0 else ""


def dynsym(path, filter_fn=None, cap=20000):
    d = open(path, "rb").read()
    assert d[:4] == b"\x7fELF"
    is64 = d[4] == 2
    if is64:
        e_phoff = struct.unpack("<Q", d[0x20:0x28])[0]
        e_phentsize = struct.unpack("<H", d[0x36:0x38])[0]
        e_phnum = struct.unpack("<H", d[0x38:0x3A])[0]
        phdr = lambda po: struct.unpack("<IIQQQQQQ", d[po:po + 56])
    else:
        e_phoff = struct.unpack("<I", d[0x1C:0x20])[0]
        e_phentsize = struct.unpack("<H", d[0x2A:0x2C])[0]
        e_phnum = struct.unpack("<H", d[0x2C:0x2E])[0]
        phdr = lambda po: struct.unpack("<IIIIIIII", d[po:po + 32])

    dyn = {}
    for i in range(e_phnum):
        po = e_phoff + i * e_phentsize
        p_type, = struct.unpack("<I", d[po:po + 4])
        if p_type != 2:  # PT_DYNAMIC
            continue
        if is64:
            doff, = struct.unpack("<Q", d[po + 8:po + 16])
            dsz, = struct.unpack("<Q", d[po + 32:po + 40])
        else:
            doff, = struct.unpack("<I", d[po + 4:po + 8])
            dsz, = struct.unpack("<I", d[po + 16:po + 20])
        if is64:
            for j in range(0, dsz, 16):
                tag, = struct.unpack("<q", d[doff + j:doff + j + 8])
                val, = struct.unpack("<Q", d[doff + j + 8:doff + j + 16])
                dyn[tag] = val
        else:
            for j in range(0, dsz, 8):
                tag, = struct.unpack("<i", d[doff + j:doff + j + 4])
                val, = struct.unpack("<I", d[doff + j + 4:doff + j + 8])
                dyn[tag] = val

    strtab = dyn.get(5)
    symtab = dyn.get(6)
    syment = dyn.get(11) or 24
    strsz = dyn.get(10, 0)
    if strtab is None or symtab is None:
        print("no dynsym/dynstr in PT_DYNAMIC tags; tags present:", sorted(dyn))
        return []

    syms = []
    i = 0
    while len(syms) < cap:
        st = symtab + i * syment
        if st + 16 > len(d):
            break
        nst, = struct.unpack("<I", d[st:st + 4])
        i += 1
        if nst == 0 or nst >= strsz:
            continue
        if strtab + nst >= len(d):
            break
        nm = read_cstr(d, strtab + nst)
        if not nm:
            break
        if filter_fn is None or filter_fn(nm):
            syms.append(nm)
    return syms


if __name__ == "__main__":
    path = sys.argv[1]
    kind = sys.argv[2] if len(sys.argv) > 2 else "all"
    if kind == "jni":
        f = lambda n: n.startswith("Java_") or n.startswith("JNI_")
    elif kind == "cpp":
        f = lambda n: n.startswith("_Z")
    elif kind == "mx":
        f = lambda n: "mx" in n.lower() or "acc" in n.lower()
    else:
        f = lambda n: n and not n.startswith("__")
    for s in dynsym(path, f):
        print(s[:160])
