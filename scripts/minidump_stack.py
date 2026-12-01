"""List the ck3.exe return-address candidates on the crashing thread's stack of a CK3 minidump.

The `minidump` PyPI package rejects CK3's dumps (unknown stream type 0xFFF0), so this reads just
the three streams needed: Exception (6), ThreadList (3), Memory64List (9) / MemoryList (5), ModuleList (4).
Usage: uv run scripts/minidump_stack.py <crash dir or minidump.dmp> [--depth N]
Each line: stack offset, absolute address, RVA in ck3.exe. Feed the RVA to
`objdump -M intel -d --start-address=0x14.. ck3.exe` (the image has no symbols).
"""
import struct
import sys
from pathlib import Path


def main() -> int:
    p = Path(sys.argv[1])
    p = p / "minidump.dmp" if p.is_dir() else p
    depth = int(sys.argv[sys.argv.index("--depth") + 1]) if "--depth" in sys.argv else 0x6000
    b = p.read_bytes()
    nstreams, dir_rva = struct.unpack_from("<II", b, 8)
    streams = {}
    for i in range(nstreams):
        t, size, rva = struct.unpack_from("<III", b, dir_rva + 12 * i)
        streams[t] = (size, rva)
    # modules
    base = size_ = 0
    n = struct.unpack_from("<I", b, streams[4][1])[0]
    for i in range(n):
        o = streams[4][1] + 4 + 108 * i
        mb, ms = struct.unpack_from("<QI", b, o)
        nr = struct.unpack_from("<I", b, o + 20)[0]
        nl = struct.unpack_from("<I", b, nr)[0]
        name = b[nr + 4 : nr + 4 + nl].decode("utf-16le")
        if name.lower().endswith("ck3.exe"):
            base, size_ = mb, ms
    # exception thread + rsp
    tid = struct.unpack_from("<I", b, streams[6][1])[0]
    ctx_size, ctx_rva = struct.unpack_from("<II", b, streams[6][1] + 8 + 8 + 4 + 4 + 8 * 15 + 0 - 0) if False else (0, 0)
    n = struct.unpack_from("<I", b, streams[3][1])[0]
    rsp = None
    for i in range(n):
        o = streams[3][1] + 4 + 48 * i
        t = struct.unpack_from("<I", b, o)[0]
        ctx_size, ctx_rva = struct.unpack_from("<II", b, o + 40)
        if t == tid:
            rsp = struct.unpack_from("<Q", b, ctx_rva + 0x98)[0]
    # memory
    ranges = []
    if 9 in streams:
        cnt, data_rva = struct.unpack_from("<QQ", b, streams[9][1])
        off = data_rva
        for i in range(cnt):
            a, s = struct.unpack_from("<QQ", b, streams[9][1] + 16 + 16 * i)
            ranges.append((a, s, off))
            off += s
    elif 5 in streams:
        cnt = struct.unpack_from("<I", b, streams[5][1])[0]
        for i in range(cnt):
            a, s, r = struct.unpack_from("<QII", b, streams[5][1] + 4 + 16 * i)
            ranges.append((a, s, r))
    print(f"ck3.exe base {base:#x} size {size_:#x}; crash thread {tid}; rsp {rsp:#x}")
    for a, s, off in ranges:
        if a <= rsp < a + s:
            data = b[off + (rsp - a) : off + min(s, rsp - a + depth)]
            for i in range(0, len(data) - 7, 8):
                v = struct.unpack_from("<Q", data, i)[0]
                if base <= v < base + size_:
                    print(f"  +{i:#06x}  {v:#x}  rva {v - base:#x}")
    return 0


sys.exit(main())
