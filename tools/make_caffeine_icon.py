#!/usr/bin/env python3
"""Generate an 80x80 frosted-white PS Vita Quick Menu coffee cup icon.

Visual proportions and shading follow Sony's Quick Menu icons (Brightness, Music,
Microphone), PSVshellPlus' tex_icon_impose.png, and vitaQmBTLite's bt.png:
  - 80x80 RGBA canvas, glyph centered within ~44x44 safe bounds (~[18..62]);
  - frosted white body (255 -> 246 top-to-bottom, alpha 230/255) over a subtle
    PS Vita Quick Menu drop shadow;
  - 8x8 supersampled anti-aliasing with zero third-party dependencies.
"""

from __future__ import annotations

import math
import struct
import sys
import zlib

SIZE = 80
DESIGN_SIZE = 80.0

BODY_ALPHA = 230.0 / 255.0
SHADOW_ALPHA = 0.34
SHADOW_OFFSET_X = 1.0
SHADOW_OFFSET_Y = 1.8
SHADOW_SIGMA = 1.25

SUPERSAMPLE = 8


def sd_rounded_box(
    px: float,
    py: float,
    cx: float,
    cy: float,
    hx: float,
    hy: float,
    r_top: float,
    r_bot: float,
) -> float:
    """Signed distance to an axis-aligned box with separate top/bottom corner radii."""
    dx = abs(px - cx)
    dy = py - cy
    r = r_top if dy < 0.0 else r_bot
    qx = dx - (hx - r)
    qy = abs(dy) - (hy - r)
    outside = math.hypot(max(qx, 0.0), max(qy, 0.0))
    inside = min(max(qx, qy), 0.0)
    return outside + inside - r


def sd_capsule(
    px: float,
    py: float,
    ax: float,
    ay: float,
    bx: float,
    by: float,
    radius: float,
) -> float:
    """Signed distance to a line segment with round caps."""
    pax = px - ax
    pay = py - ay
    bax = bx - ax
    bay = by - ay
    denom = bax * bax + bay * bay
    h = 0.0 if denom <= 1e-9 else max(0.0, min(1.0, (pax * bax + pay * bay) / denom))
    return math.hypot(pax - bax * h, pay - bay * h) - radius


def sd_ring_right_arc(
    px: float,
    py: float,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    half_thick: float,
) -> float:
    """Approximate signed distance to the right-side C-shaped cup handle."""
    # Evaluate distance to an elliptical ring clipped to x >= cx - 1.5.
    dx = px - cx
    dy = py - cy
    if dx < -1.5:
        return 1e6
    norm = math.hypot(dx / rx, dy / ry)
    if norm < 1e-6:
        return min(rx, ry)
    # Approximate radial distance in pixel space.
    radial = (norm - 1.0) * (0.5 * (rx + ry))
    return abs(radial) - half_thick


def steam_wisp_sd(px: float, py: float, base_x: float, y_top: float, y_bot: float) -> float:
    """Signed distance to a gentle S-curved steam wisp sampled as short capsules."""
    # 5 control points forming a crisp, subtle wave.
    amp = 1.65
    radius = 1.55
    steps = 8
    best = 1e6
    prev_x = base_x
    prev_y = y_bot
    for i in range(1, steps + 1):
        t = i / steps
        cy = y_bot + (y_top - y_bot) * t
        # Gentle sinusoidal wave: curves right then left.
        cx = base_x + amp * math.sin(t * math.pi * 1.65 - 0.35)
        d = sd_capsule(px, py, prev_x, prev_y, cx, cy, radius)
        if d < best:
            best = d
        prev_x, prev_y = cx, cy
    return best


def inside_glyph(x: float, y: float) -> bool:
    """Return True if point (x, y) in 80x80 design space lies inside the coffee cup icon."""
    # Optical horizontal centering: cup body sits slightly left of center so cup + handle
    # balances visually around x = 40.0.
    cup_cx = 36.5
    cup_cy = 44.5
    cup_hx = 13.5  # width = 27.0 (x = 23.0 .. 50.0)
    cup_hy = 11.5  # height = 23.0 (y = 33.0 .. 56.0)

    # 1. Cup body: flat-ish rim (r_top=2.2), smooth rounded mug bottom (r_bot=8.5).
    d_cup = sd_rounded_box(x, y, cup_cx, cup_cy, cup_hx, cup_hy, r_top=2.2, r_bot=8.5)
    if d_cup <= 0.0:
        return True

    # 2. C-shaped handle on the right of the cup (outer edge reaches x ~ 59.5).
    # Connected seamlessly into the cup right wall (x = 50.0).
    d_handle = sd_ring_right_arc(
        x, y, cx=49.2, cy=43.2, rx=8.2, ry=6.8, half_thick=2.35
    )
    if d_handle <= 0.0 and x >= 47.0:
        return True

    # 3. Clean thin saucer bar beneath the cup (x = 21.0 .. 52.0, y = 60.5).
    d_saucer = sd_capsule(x, y, 22.0, 60.5, 51.0, 60.5, radius=1.9)
    if d_saucer <= 0.0:
        return True

    # 4. Two balanced minimal steam wisps rising above the rim (y = 18.5 .. 28.0).
    if steam_wisp_sd(x, y, base_x=31.0, y_top=18.8, y_bot=27.8) <= 0.0:
        return True
    if steam_wisp_sd(x, y, base_x=42.0, y_top=18.8, y_bot=27.8) <= 0.0:
        return True

    return False


def sample_coverage(size: int) -> list[float]:
    """Supersampled anti-aliased glyph coverage in [0.0, 1.0]."""
    scale = DESIGN_SIZE / size
    coverage = [0.0] * (size * size)
    step = 1.0 / SUPERSAMPLE
    offset = step * 0.5
    inv_samples = 1.0 / (SUPERSAMPLE * SUPERSAMPLE)

    for row in range(size):
        for col in range(size):
            covered = 0
            for sy in range(SUPERSAMPLE):
                y = (row + offset + sy * step) * scale
                for sx in range(SUPERSAMPLE):
                    x = (col + offset + sx * step) * scale
                    if inside_glyph(x, y):
                        covered += 1
            coverage[row * size + col] = covered * inv_samples

    return coverage


def sample_bilinear(grid: list[float], size: int, x: float, y: float) -> float:
    x0 = math.floor(x)
    y0 = math.floor(y)
    fx = x - x0
    fy = y - y0

    def at(ix: int, iy: int) -> float:
        if 0 <= ix < size and 0 <= iy < size:
            return grid[iy * size + ix]
        return 0.0

    top = at(x0, y0) * (1.0 - fx) + at(x0 + 1, y0) * fx
    bottom = at(x0, y0 + 1) * (1.0 - fx) + at(x0 + 1, y0 + 1) * fx
    return top * (1.0 - fy) + bottom * fy


def gaussian_blur(grid: list[float], size: int, sigma: float) -> list[float]:
    if sigma <= 0.0:
        return list(grid)
    radius = max(1, int(math.ceil(sigma * 3.0)))
    kernel = [math.exp(-(i * i) / (2.0 * sigma * sigma)) for i in range(-radius, radius + 1)]
    norm = 1.0 / sum(kernel)
    kernel = [w * norm for w in kernel]

    temp = [0.0] * (size * size)
    for y in range(size):
        row_base = y * size
        for x in range(size):
            acc = 0.0
            for k_idx, weight in enumerate(kernel):
                sx = x + k_idx - radius
                if 0 <= sx < size:
                    acc += grid[row_base + sx] * weight
            temp[row_base + x] = acc

    out = [0.0] * (size * size)
    for y in range(size):
        row_base = y * size
        for x in range(size):
            acc = 0.0
            for k_idx, weight in enumerate(kernel):
                sy = y + k_idx - radius
                if 0 <= sy < size:
                    acc += temp[sy * size + x] * weight
            out[row_base + x] = acc

    return out


def render(size: int) -> bytes:
    scale = size / DESIGN_SIZE
    fg_cov = sample_coverage(size)

    dx = SHADOW_OFFSET_X * scale
    dy = SHADOW_OFFSET_Y * scale
    shifted = [0.0] * (size * size)
    for y in range(size):
        for x in range(size):
            shifted[y * size + x] = sample_bilinear(fg_cov, size, x - dx, y - dy)
    shadow_cov = gaussian_blur(shifted, size, SHADOW_SIGMA * scale)

    top_y = 18.0 * scale
    span_y = max(1.0, 45.0 * scale)

    pixels = bytearray(size * size * 4)
    for y in range(size):
        t = min(1.0, max(0.0, (y - top_y) / span_y))
        fg_rgb = 255.0 - 9.0 * t
        row_base = y * size
        for x in range(size):
            idx = row_base + x
            a_fg = fg_cov[idx] * BODY_ALPHA
            a_sh = shadow_cov[idx] * SHADOW_ALPHA

            a_out = a_fg + a_sh * (1.0 - a_fg)
            if a_out <= 1e-6:
                continue

            rgb_out = (fg_rgb * a_fg) / a_out
            base = idx * 4
            val = int(round(min(255.0, max(0.0, rgb_out))))
            alpha = int(round(min(255.0, max(0.0, a_out * 255.0))))
            pixels[base + 0] = val
            pixels[base + 1] = val
            pixels[base + 2] = val
            pixels[base + 3] = alpha

    return bytes(pixels)


def png(size: int, rgba: bytes) -> bytes:
    def chunk(tag: bytes, payload: bytes) -> bytes:
        return (
            struct.pack(">I", len(payload))
            + tag
            + payload
            + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)
        )

    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    raw = bytearray()
    stride = size * 4
    for row in range(size):
        raw.append(0)
        raw += rgba[row * stride : (row + 1) * stride]

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(f"usage: {argv[0]} <output png> [size]", file=sys.stderr)
        return 2

    size = int(argv[2]) if len(argv) > 2 else SIZE
    data = png(size, render(size))
    with open(argv[1], "wb") as handle:
        handle.write(data)
    print(f"wrote {argv[1]} ({len(data)} bytes, {size}x{size})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
