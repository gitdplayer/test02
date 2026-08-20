#!/usr/bin/env python3
"""B-02: minimal IL disassembler for HotFix.decrypted.dll via dnfile.

Parses the method header, decodes IL, and resolves member tokens to names so
the chapter/monster/stat formulas can be read from the hotfix assembly.
"""
from __future__ import annotations

import sys

import dnfile

OP = {}
_raw = [
    (0x00, "nop", 0), (0x02, "ldarg.0", 0), (0x03, "ldarg.1", 0), (0x04, "ldarg.2", 0),
    (0x05, "ldarg.3", 0), (0x06, "ldloc.0", 0), (0x07, "ldloc.1", 0), (0x08, "ldloc.2", 0),
    (0x09, "ldloc.3", 0), (0x0A, "stloc.0", 0), (0x0B, "stloc.1", 0), (0x0C, "stloc.2", 0),
    (0x0D, "stloc.3", 0), (0x0E, "ldarg.s", 1), (0x0F, "ldarga.s", 1), (0x10, "starg.s", 1),
    (0x11, "ldloc.s", 1), (0x12, "ldloca.s", 1), (0x13, "stloc.s", 1), (0x14, "ldnull", 0),
    (0x15, "ldc.i4.m1", 0), (0x16, "ldc.i4.0", 0), (0x17, "ldc.i4.1", 0), (0x18, "ldc.i4.2", 0),
    (0x19, "ldc.i4.3", 0), (0x1A, "ldc.i4.4", 0), (0x1B, "ldc.i4.5", 0), (0x1C, "ldc.i4.6", 0),
    (0x1D, "ldc.i4.7", 0), (0x1E, "ldc.i4.8", 0), (0x1F, "ldc.i4.s", 1), (0x20, "ldc.i4", 4),
    (0x21, "ldc.i8", 8), (0x22, "ldc.r4", 4), (0x23, "ldc.r8", 8), (0x25, "dup", 0),
    (0x26, "pop", 0), (0x27, "jmp", 4), (0x28, "call", 4), (0x29, "calli", 4), (0x2A, "ret", 0),
    (0x2B, "br.s", 1), (0x2C, "brfalse.s", 1), (0x2D, "brtrue.s", 1), (0x2E, "beq.s", 1),
    (0x2F, "bge.s", 1), (0x30, "bgt.s", 1), (0x31, "ble.s", 1), (0x32, "blt.s", 1),
    (0x33, "bne.un.s", 1), (0x34, "bge.un.s", 1), (0x35, "bgt.un.s", 1), (0x36, "ble.un.s", 1),
    (0x37, "blt.un.s", 1), (0x38, "br", 4), (0x39, "brfalse", 4), (0x3A, "brtrue", 4),
    (0x3B, "beq", 4), (0x3C, "bge", 4), (0x3D, "bgt", 4), (0x3E, "ble", 4), (0x3F, "blt", 4),
    (0x40, "bne.un", 4), (0x41, "bge.un", 4), (0x42, "bgt.un", 4), (0x43, "ble.un", 4),
    (0x44, "blt.un", 4), (0x45, "leave", 4), (0x46, "leave.s", 1), (0x4B, "stind.i1", 0),
    (0x4C, "stind.i2", 0), (0x4D, "stind.i4", 0), (0x4E, "stind.i8", 0), (0x4F, "stind.r4", 0),
    (0x50, "stind.r8", 0), (0x51, "stind.ref", 0), (0x56, "add", 0), (0x57, "sub", 0),
    (0x58, "mul", 0), (0x59, "div", 0), (0x5A, "div.un", 0), (0x5B, "rem", 0), (0x5D, "and", 0),
    (0x5E, "or", 0), (0x5F, "xor", 0), (0x62, "neg", 0), (0x63, "not", 0), (0x6F, "callvirt", 4),
    (0x70, "cpobj", 4), (0x71, "ldobj", 4), (0x72, "ldstr", 4), (0x73, "newobj", 4),
    (0x74, "castclass", 4), (0x75, "isinst", 4), (0x76, "conv.r.un", 0), (0x7B, "ldfld", 4),
    (0x7C, "ldflda", 4), (0x7D, "stfld", 4), (0x7E, "ldsfld", 4), (0x7F, "ldsflda", 4),
    (0x80, "stsfld", 4), (0x81, "stobj", 4), (0x8A, "callvirt", 4), (0x8B, "box", 4),
    (0x8C, "newarr", 4), (0x8D, "ldlen", 0), (0x8E, "ldelema", 4), (0x8F, "ldelem.i1", 0),
    (0x90, "ldelem.u1", 0), (0x91, "ldelem.i2", 0), (0x92, "ldelem.u2", 0), (0x93, "ldelem.i4", 0),
    (0x94, "ldelem.u4", 0), (0x95, "ldelem.i8", 0), (0x96, "ldelem.i", 0), (0x97, "ldelem.r4", 0),
    (0x98, "ldelem.r8", 0), (0x99, "ldelem.ref", 0), (0x9A, "stelem.i", 0), (0x9B, "stelem.i1", 0),
    (0x9C, "stelem.i2", 0), (0x9D, "stelem.i4", 0), (0x9E, "stelem.i8", 0), (0x9F, "stelem.r4", 0),
    (0xA0, "stelem.ref", 0), (0xA1, "ldelem.any", 4), (0xA2, "stelem.any", 4), (0xA3, "unbox.any", 4),
    (0xA4, "conv.ovf.i1", 0), (0xA5, "conv.ovf.u1", 0), (0xA6, "conv.ovf.i2", 0), (0xA7, "conv.ovf.u2", 0),
    (0xA8, "conv.ovf.i4", 0), (0xA9, "conv.ovf.u4", 0), (0xAA, "conv.ovf.i8", 0), (0xAB, "conv.ovf.u8", 0),
    (0xB3, "conv.r4", 0), (0xB4, "conv.r8", 0), (0xB5, "conv.u4", 0), (0xB6, "conv.i8", 0),
    (0xB7, "conv.i", 0), (0xB8, "conv.ovf.i", 0), (0xC2, "conv.ovf.u", 0), (0xC6, "ldarg", 2),
    (0xD0, "ldelem.any", 4), (0xD6, "ldarg", 2), (0xD7, "ldarga", 2), (0xD8, "starg", 2),
    (0xD9, "ldloc", 2), (0xDA, "ldloca", 2), (0xDB, "stloc", 2), (0xDC, "ldloc", 2),
    (0xDD, "ldloca", 2), (0xDE, "stloc", 2), (0xFE, "prefix", 0),
]
for o, n, s in _raw:
    OP[o] = (n, s)
FE = {
    0x00: ("arglist", 0), 0x01: ("ceq", 0), 0x02: ("cgt", 0), 0x03: ("cgt.un", 0),
    0x04: ("clt", 0), 0x05: ("clt.un", 0), 0x06: ("ldftn", 4), 0x07: ("ldvirtftn", 4),
    0x09: ("ldarg", 2), 0x0A: ("ldarga", 2), 0x0B: ("starg", 2), 0x0C: ("ldloc", 2),
    0x0D: ("ldloca", 2), 0x0E: ("stloc", 2), 0x0F: ("localloc", 0), 0x11: ("endfilter", 0),
    0x12: ("unaligned", 1), 0x13: ("volatile", 0), 0x14: ("tail.", 0), 0x15: ("initobj", 4),
    0x16: ("constrained", 4), 0x17: ("cpblk", 0), 0x18: ("initblk", 0), 0x1A: ("rethrow", 0),
    0x1C: ("sizeof", 4), 0x1E: ("readonly.", 0),
}


class Decoder:
    def __init__(self, pe: dnfile.dnPE):
        self.pe = pe
        self.md = pe.net.mdtables

    def type_name(self, td) -> str:
        try:
            ns = str(td.TypeNamespace or "")
            nm = str(td.TypeName or "")
            return f"{ns}.{nm}" if ns else nm
        except Exception:
            return "?"

    def resolve(self, tok: int) -> str:
        table = tok >> 24
        idx = tok & 0xFFFFFF
        try:
            if table == 0x02:
                return f"[t] {self.type_name(self.md.TypeDef[idx])}"
            if table == 0x0A:
                m = self.md.MemberRef[idx]
                return f"[mr] {self.resolve_class(m.Class)}.{m.Name}"
            if table == 0x06:
                return f"[md] {self.md.MethodDef[idx].Name}"
            if table == 0x04:
                return f"[f] {self.md.Field[idx].Name}"
            if table == 0x01:
                return f"[tr] {self.md.TypeRef[idx].TypeName}"
            if table == 0x1B:
                return f"[us:{idx}]"
            if table == 0x0B:
                return "[mspec]"
            if table == 0x11:
                return "[tspec]"
        except Exception as e:
            return f"[tok{table:x}:{idx}]"
        return f"[tok{table:x}:{idx}]"

    def resolve_class(self, cls):
        try:
            row = getattr(cls, "row", None)
            if row is None:
                return "?"
            if isinstance(row, dnfile.mdtable.TypeDef):
                return self.type_name(row)
            if isinstance(row, dnfile.mdtable.TypeRef):
                return str(row.TypeName or "?")
            if isinstance(row, dnfile.mdtable.TypeSpec):
                return "[typespec]"
            return str(type(row).__name__)
        except Exception:
            pass
        return "?"

    def method_il(self, m):
        if not m.Rva:
            return []
        b0 = self.pe.get_data(m.Rva, 1)[0]
        if (b0 & 0x3) == 0x02:  # tiny
            size = b0 >> 2
            return self.pe.get_data(m.Rva + 1, size)
        # fat header: 12 bytes: [0:2] flags+size, [2:4] maxstack, [4:8] codesize, [8:12] localsig
        header = self.pe.get_data(m.Rva, 12)
        size = int.from_bytes(header[4:8], "little")
        return self.pe.get_data(m.Rva + 12, size)

    def decode(self, il: bytes) -> list[str]:
        lines = []
        i = 0
        n = len(il)
        while i < n:
            start = i
            b = il[i]
            i += 1
            if b == 0xFE and i < n:
                b2 = il[i]
                i += 1
                name, opsz = FE.get(b2, (f"fe_{b2:x}", 0))
            else:
                name, opsz = OP.get(b, (f"op_{b:x}", 0))
            opnd = ""
            if opsz == 1:
                opnd = str(il[i]); i += 1
            elif opsz == 2:
                opnd = str(int.from_bytes(il[i:i+2], "little")); i += 2
            elif opsz == 4:
                v = int.from_bytes(il[i:i+4], "little")
                if name in ("call", "callvirt", "newobj", "ldfld", "ldsfld", "stfld",
                            "stsfld", "ldelema", "box", "castclass", "isinst", "newarr",
                            "ldstr", "unbox.any", "initobj", "constrained", "ldftn",
                            "ldobj", "stelem.any", "ldelem.any"):
                    opnd = self.resolve(v)
                else:
                    opnd = hex(v)
                i += 4
            elif opsz == 8:
                v = int.from_bytes(il[i:i+8], "little")
                opnd = hex(v)
                i += 8
            lines.append(f"{start:04x}: {name} {opnd}".rstrip())
            if i > n:
                break
        return lines


def owner_of(pe, m) -> str:
    tds = pe.net.mdtables.TypeDef
    for td in tds:
        for mi in td.MethodList:
            if mi.row is m:
                ns = str(td.TypeNamespace or "")
                return f"{ns}.{td.TypeName}" if ns else str(td.TypeName)
    return "?"


if __name__ == "__main__":
    path, method = sys.argv[1], sys.argv[2]
    type_filter = sys.argv[3] if len(sys.argv) > 3 else None
    pe = dnfile.dnPE(path)
    d = Decoder(pe)
    for m in pe.net.mdtables.MethodDef:
        if m.Name and str(m.Name) == method and m.Rva:
            owner = owner_of(pe, m)
            if type_filter and type_filter not in owner:
                continue
            print(f"== {owner}::{method} RVA {hex(m.Rva)}")
            for line in d.decode(d.method_il(m)):
                print(line)
            break
    else:
        print("method not found")
