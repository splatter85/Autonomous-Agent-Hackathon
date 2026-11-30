"""Draw the desk launcher icon, tools/desk.ico, from plain shapes (reproducible, no outside art).

  python -B tools/make_desk_icon.py [--out tools/desk.ico]

A teal rounded square with a cream desk (top and two legs) and an amber disc above it. Every size is
rendered from the same shapes with 4x4 supersampling and stored as a PNG image inside the ICO, so the
same script always writes the same bytes.
"""
import argparse
import struct
import sys
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / 'tools' / 'desk.ico'
SIZES = (16, 32, 48, 256)
SAMPLES = 4

TEAL = (31, 95, 107)
CREAM = (244, 239, 230)
AMBER = (242, 165, 65)


def _round_square(x, y, inset=0.03, radius=0.2):
    lo, hi = inset + radius, 1 - inset - radius
    dx = max(lo - x, 0, x - hi)
    dy = max(lo - y, 0, y - hi)
    return inset <= x <= 1 - inset and inset <= y <= 1 - inset and dx * dx + dy * dy <= radius * radius


def _desk(x, y):
    top = 0.18 <= x <= 0.82 and 0.56 <= y <= 0.64
    legs = 0.64 <= y <= 0.82 and (0.24 <= x <= 0.32 or 0.68 <= x <= 0.76)
    return top or legs


def _disc(x, y):
    return (x - 0.5) ** 2 + (y - 0.36) ** 2 <= 0.14 ** 2


def colour_at(x, y):
    """RGBA of one sample point in the unit square (y grows downwards)."""
    if not _round_square(x, y):
        return (0, 0, 0, 0)
    if _disc(x, y):
        return (*AMBER, 255)
    if _desk(x, y):
        return (*CREAM, 255)
    return (*TEAL, 255)


def render(size: int) -> bytes:
    """Raw RGBA rows, top to bottom, with premultiplied averaging over SAMPLES x SAMPLES points."""
    rows = bytearray()
    n = SAMPLES * SAMPLES
    for py in range(size):
        for px in range(size):
            r = g = b = a = 0
            for sy in range(SAMPLES):
                for sx in range(SAMPLES):
                    cr, cg, cb, ca = colour_at((px + (sx + 0.5) / SAMPLES) / size, (py + (sy + 0.5) / SAMPLES) / size)
                    r, g, b, a = r + cr * ca, g + cg * ca, b + cb * ca, a + ca
            if a:
                rows += bytes((round(r / a), round(g / a), round(b / a), round(a / n)))
            else:
                rows += b'\0\0\0\0'
    return bytes(rows)


def png(size: int, rgba: bytes) -> bytes:
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xFFFFFFFF)
    stride = size * 4
    raw = b''.join(b'\0' + rgba[i * stride:(i + 1) * stride] for i in range(size))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def ico_bytes(sizes=SIZES) -> bytes:
    images = [png(size, render(size)) for size in sizes]
    head = struct.pack('<HHH', 0, 1, len(images))
    offset = len(head) + 16 * len(images)
    entries = b''
    for size, image in zip(sizes, images):
        dim = 0 if size >= 256 else size
        entries += struct.pack('<BBBBHHII', dim, dim, 0, 0, 1, 32, len(image), offset)
        offset += len(image)
    return head + entries + b''.join(images)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', default=str(OUT), help='where to write the .ico (default tools/desk.ico)')
    args = parser.parse_args(argv)
    Path(args.out).write_bytes(ico_bytes())
    print(f'wrote {Path(args.out).name} ({", ".join(str(s) for s in SIZES)} px)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
