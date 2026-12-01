#!/usr/bin/env python3
"""Export the avatar-ready vector mark as a dependency-free PNG."""

from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path


SIZE = 512
ROOT = Path(__file__).resolve().parents[1]


def pixel_buffer() -> bytearray:
    """Build a midnight radial field as opaque RGB pixels."""
    out = bytearray(SIZE * SIZE * 3)
    for y in range(SIZE):
        for x in range(SIZE):
            radius = min(1.0, math.hypot(x - 188, y - 143) / 500)
            t = radius ** 1.35
            color = tuple(round(a * (1 - t) + b * t) for a, b in ((16, 3), (38, 6), (64, 13)))
            offset = (y * SIZE + x) * 3
            out[offset:offset + 3] = bytes(color)
    return out


def blend_disc(pixels: bytearray, cx: float, cy: float, radius: float, color: tuple[int, ...]) -> None:
    channels = len(pixels) // (SIZE * SIZE)
    left, right = max(0, int(cx - radius - 1)), min(SIZE, int(cx + radius + 2))
    top, bottom = max(0, int(cy - radius - 1)), min(SIZE, int(cy + radius + 2))
    r2 = radius * radius
    for y in range(top, bottom):
        for x in range(left, right):
            if (x - cx) ** 2 + (y - cy) ** 2 <= r2:
                offset = (y * SIZE + x) * channels
                pixels[offset:offset + channels] = bytes(color)


def stroke(pixels: bytearray, points: list[tuple[float, float]], color: tuple[int, ...], width: float) -> None:
    radius = width / 2
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        steps = max(1, math.ceil(math.hypot(x2 - x1, y2 - y1) * 1.25))
        for i in range(steps + 1):
            t = i / steps
            blend_disc(pixels, x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, radius, color)


def fill_polygon(pixels: bytearray, points: list[tuple[float, float]], color: tuple[int, ...]) -> None:
    channels = len(pixels) // (SIZE * SIZE)
    ymin = max(0, math.floor(min(y for _, y in points)))
    ymax = min(SIZE - 1, math.ceil(max(y for _, y in points)))
    for y in range(ymin, ymax + 1):
        scan_y = y + 0.5
        intersections = []
        for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
            if (y1 <= scan_y < y2) or (y2 <= scan_y < y1):
                intersections.append(x1 + (scan_y - y1) * (x2 - x1) / (y2 - y1))
        intersections.sort()
        for start, end in zip(intersections[::2], intersections[1::2]):
            left, right = max(0, math.ceil(start - 0.5)), min(SIZE, math.ceil(end - 0.5))
            for x in range(left, right):
                offset = (y * SIZE + x) * channels
                pixels[offset:offset + channels] = bytes(color)


def cubic(p0, p1, p2, p3, samples=180):
    result = []
    for i in range(samples + 1):
        t = i / samples
        u = 1 - t
        result.append((u**3*p0[0] + 3*u*u*t*p1[0] + 3*u*t*t*p2[0] + t**3*p3[0],
                       u**3*p0[1] + 3*u*u*t*p1[1] + 3*u*t*t*p2[1] + t**3*p3[1]))
    return result


def png_chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)


def encode_png(rgb: bytearray, channels: int = 3) -> bytes:
    rows = b"".join(b"\x00" + rgb[y * SIZE * channels:(y + 1) * SIZE * channels] for y in range(SIZE))
    header = struct.pack(">2I5B", SIZE, SIZE, 8, 2 if channels == 3 else 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", header) + png_chunk(b"IDAT", zlib.compress(rows, 9)) + png_chunk(b"IEND", b"")


def main() -> None:
    pixels = pixel_buffer()
    # Quiet boundary ring: it holds the square mark together at avatar size.
    ring = []
    for i in range(361):
        angle = math.radians(i)
        ring.append((256 + 206 * math.cos(angle), 256 + 206 * math.sin(angle)))
    stroke(pixels, ring, (42, 70, 92), 2)
    # One open orbital trajectory, tangent to the discovery point.
    orbit = cubic((83, 302), (134, 129), (295, 67), (424, 165))
    orbit += cubic((424, 165), (465, 196), (441, 253), (397, 285))[1:]
    stroke(pixels, orbit, (112, 223, 243), 6)
    # Bespoke angular M silhouette.
    fill_polygon(pixels, [(140, 380), (140, 146), (256, 287), (372, 146), (372, 380),
                          (318, 380), (318, 252), (256, 329), (194, 252), (194, 380)], (238, 245, 255))
    # Single four point discovery mark.
    fill_polygon(pixels, [(410, 111), (419, 133), (441, 142), (419, 151), (410, 173),
                          (401, 151), (379, 142), (401, 133)], (161, 139, 234))
    output = ROOT / "assets" / "logos" / "avatar-ready.png"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(encode_png(pixels))

    # Transparent primary export for banners and documents.
    transparent = bytearray(SIZE * SIZE * 4)
    orbit = cubic((83, 302), (134, 129), (295, 67), (424, 165))
    orbit += cubic((424, 165), (465, 196), (441, 253), (397, 285))[1:]
    stroke(transparent, orbit, (112, 223, 243, 255), 6)
    fill_polygon(transparent, [(140, 380), (140, 146), (256, 287), (372, 146), (372, 380),
                               (318, 380), (318, 252), (256, 329), (194, 252), (194, 380)], (238, 245, 255, 255))
    fill_polygon(transparent, [(410, 111), (419, 133), (441, 142), (419, 151), (410, 173),
                               (401, 151), (379, 142), (401, 133)], (161, 139, 234, 255))
    primary = ROOT / "assets" / "logos" / "primary.png"
    primary.write_bytes(encode_png(transparent, 4))
    print(f"Wrote {output.relative_to(ROOT)} and {primary.relative_to(ROOT)} ({SIZE}x{SIZE})")


if __name__ == "__main__":
    main()
