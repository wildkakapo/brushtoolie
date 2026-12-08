"""Readers for Project Zomboid .pack (texture packs) and .tiles (tile definitions)."""
import io
import struct

PNG_SIG = b"\x89PNG\r\n\x1a\n"


class _Reader:
    def __init__(self, f):
        self.f = f

    def int(self):
        b = self.f.read(4)
        if len(b) < 4:
            raise EOFError
        return struct.unpack("<i", b)[0]

    def str(self):
        n = self.int()
        return self.f.read(n).decode("utf-8", "replace")


def iter_pack_pages(path):
    """Yield (page_name, entries, png_bytes) for each page in a .pack file.

    entries: list of dicts {name, x, y, w, h, ox, oy, fw, fh}
    Supports v0 (no header, PNG terminated by 0xDEADBEEF) and v1 ("PZPK", length-prefixed PNG).
    """
    with open(path, "rb") as f:
        r = _Reader(f)
        magic = f.read(4)
        if magic == b"PZPK":
            version = r.int()
        else:
            f.seek(0)
            version = 0
        num_pages = r.int()
        for _ in range(num_pages):
            page_name = r.str()
            num_entries = r.int()
            _mask = r.int()
            entries = []
            for _ in range(num_entries):
                name = r.str()
                x, y, w, h, ox, oy, fw, fh = struct.unpack("<8i", f.read(32))
                entries.append(dict(name=name, x=x, y=y, w=w, h=h, ox=ox, oy=oy, fw=fw, fh=fh))
            if version >= 1:
                n = r.int()
                png = f.read(n)
            else:
                png = _read_png_v0(f)
            yield page_name, entries, png


def _read_png_v0(f):
    """v0 pages: raw PNG followed by the 0xDEADBEEF terminator. Read chunk by chunk."""
    buf = io.BytesIO()
    sig = f.read(8)
    buf.write(sig)
    while True:
        hdr = f.read(8)
        buf.write(hdr)
        length, ctype = struct.unpack(">I4s", hdr)
        buf.write(f.read(length + 4))
        if ctype == b"IEND":
            break
    term = f.read(4)
    if term != b"\xef\xbe\xad\xde":
        f.seek(-4, 1)
    return buf.getvalue()


def read_tiles(path):
    """Parse a .tiles file. Returns list of sheets:
    {name, image, cols, rows, tileset, tiles: [ {prop: value, ...}, ... ]}
    """
    sheets = []
    with open(path, "rb") as f:
        data = f.read()
    pos = 0

    def rint():
        nonlocal pos
        v = struct.unpack_from("<i", data, pos)[0]
        pos += 4
        return v

    def rline():
        nonlocal pos
        end = data.index(b"\n", pos)
        s = data[pos:end].decode("utf-8", "replace").rstrip("\r")
        pos = end + 1
        return s

    if data[:4] == b"tdef":
        pos = 4
        version = rint()
    else:
        version = 0
    num_sheets = rint()
    for _ in range(num_sheets):
        name = rline()
        image = rline()
        cols = rint()
        rows = rint()
        tileset = rint()
        ntiles = rint()
        tiles = []
        for _ in range(ntiles):
            nprops = rint()
            props = {}
            for _ in range(nprops):
                k = rline()
                v = rline()
                props[k] = v
            tiles.append(props)
        sheets.append(dict(name=name, image=image, cols=cols, rows=rows, tileset=tileset, tiles=tiles, version=version))
    return sheets
