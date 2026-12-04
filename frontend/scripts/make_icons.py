"""Generate Briefline raster icons (no dependencies). Run from the frontend folder:

    python scripts/make_icons.py

Writes app/favicon.ico, app/apple-icon.png, public/icon-192.png and public/icon-512.png.
The geometry matches components/Logo.tsx and app/icon.svg (64 x 64 grid of axis-aligned rectangles).
"""
import struct
import sys
import zlib
from pathlib import Path

INK = (0x15, 0x15, 0x13)
PAPER = (0xF1, 0xEE, 0xE8)
RED = (0xC8, 0x19, 0x2F)

BARS = [(22, 10, 20, 6), (36, 10, 6, 22), (22, 29, 26, 6), (42, 32, 6, 22), (22, 48, 26, 6)]
LINE = (16, 10, 6, 44)  # the red spine


def render(size):
    """Ink tile with a paper 'B' and a red middle bar, anti-aliased by exact rectangle coverage."""
    s = size / 64
    px = [[list(map(float, INK)) for _ in range(size)] for _ in range(size)]

    def paint(rect, color):
        x, y, w, h = (v * s for v in rect)
        for j in range(max(0, int(y)), min(size, int(y + h) + 1)):
            cy = max(0.0, min(j + 1, y + h) - max(j, y))
            for i in range(max(0, int(x)), min(size, int(x + w) + 1)):
                cx = max(0.0, min(i + 1, x + w) - max(i, x))
                cov = cx * cy
                if cov > 0:
                    p = px[j][i]
                    for c in range(3):
                        p[c] = p[c] * (1 - cov) + color[c] * cov

    for bar in BARS:
        paint(bar, PAPER)
    paint(LINE, RED)
    return [[tuple(round(v) for v in p) for p in row] for row in px]


def png_bytes(size):
    rows = render(size)
    # RGBA (alpha 255): the ICO decoder in Next.js requires PNG payloads in RGBA format
    raw = b"".join(b"\x00" + b"".join(bytes(p) + b"\xff" for p in row) for row in rows)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)  # 8-bit RGBA
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def ico_bytes(sizes):
    images = [png_bytes(n) for n in sizes]
    out = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    for n, img in zip(sizes, images):
        out += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(img), offset)
        offset += len(img)
    return out + b"".join(images)


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
    (root / "app").mkdir(exist_ok=True)
    (root / "public").mkdir(exist_ok=True)
    (root / "app" / "favicon.ico").write_bytes(ico_bytes([16, 32, 48]))
    (root / "app" / "apple-icon.png").write_bytes(png_bytes(180))
    (root / "public" / "icon-192.png").write_bytes(png_bytes(192))
    (root / "public" / "icon-512.png").write_bytes(png_bytes(512))
    print("icons written")


if __name__ == "__main__":
    main()
