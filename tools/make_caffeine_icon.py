#!/usr/bin/env python3
"""Generate an 80x80 PS Vita Quick Menu frosted-glass coffee cup icon.

Matches Sony's native impose_plugin Quick Menu icons (Volume, Music, Microphone,
Headset):
  - 80x80 RGBA canvas, glyph centered within ~44x46 safe bounds (~[18..64]);
  - translucent frosted-white core with crisp inner-edge specular bevel highlights
    (brightest along top/bottom rims and curved glass facets) so it blends natively
    with Sony's 3D frosted-acrylic Quick Menu iconography;
  - tight subtle drop shadow and 4x4 supersampled anti-aliasing with zero third-party
    dependencies.
"""

from __future__ import annotations

import math
import struct
import sys
import zlib

SIZE = 80
DESIGN_SIZE = 80.0

SHADOW_ALPHA = 0.30
SHADOW_OFFSET_X = 0.7
SHADOW_OFFSET_Y = 1.5
SHADOW_SIGMA = 1.15

SUPERSAMPLE = 4


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 == edge0:
        return 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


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


def sd_handle(px: float, py: float) -> float:
    """Signed distance to the right-side C-shaped cup handle."""
    cx, cy = 49.0, 43.2
    rx, ry = 8.1, 6.6
    half_thick = 2.35
    dx = px - cx
    dy = py - cy
    # Clip smoothly to the right of the cup wall (x >= 47.0).
    d_clip = 47.0 - px
    norm = math.hypot(dx / rx, dy / ry)
    if norm < 1e-6:
        d_ring = min(rx, ry) - half_thick
    else:
        radial = (norm - 1.0) * (0.5 * (rx + ry))
        d_ring = abs(radial) - half_thick
    return max(d_ring, d_clip)


def sd_steam_wisp(px: float, py: float, base_x: float, y_top: float, y_bot: float) -> float:
    """Signed distance to a gentle S-curved steam wisp."""
    amp = 1.60
    radius = 1.60
    steps = 8
    best = 1e6
    prev_x = base_x
    prev_y = y_bot
    for i in range(1, steps + 1):
        t = i / steps
        cy = y_bot + (y_top - y_bot) * t
        cx = base_x + amp * math.sin(t * math.pi * 1.65 - 0.35)
        d = sd_capsule(px, py, prev_x, prev_y, cx, cy, radius)
        if d < best:
            best = d
        prev_x, prev_y = cx, cy
    return best


def glyph_parts_sd(x: float, y: float) -> tuple[float, int]:
    """Return (signed_distance, part_id) in 80x80 design space.

    part_id: 0 = cup body, 1 = handle, 2 = saucer, 3 = steam.
    """
    # Cup body + handle merged cleanly as one solid silhouette for seamless inner beveling.
    d_cup = sd_rounded_box(x, y, 36.5, 44.5, 13.5, 11.2, r_top=2.2, r_bot=8.4)
    d_hdl = sd_handle(x, y)
    d_mug = min(d_cup, d_hdl)

    d_saucer = sd_capsule(x, y, 22.0, 59.6, 51.0, 59.6, radius=1.95)

    d_s1 = sd_steam_wisp(x, y, base_x=31.0, y_top=19.6, y_bot=28.4)
    d_s2 = sd_steam_wisp(x, y, base_x=42.0, y_top=19.6, y_bot=28.4)
    d_steam = min(d_s1, d_s2)

    d = d_mug
    part = 0 if d_cup <= d_hdl else 1
    if d_saucer < d:
        d = d_saucer
        part = 2
    if d_steam < d:
        d = d_steam
        part = 3
    return d, part


def glyph_sd(x: float, y: float) -> float:
    return glyph_parts_sd(x, y)[0]


def shade_subpixel(x: float, y: float) -> tuple[float, float, float, float]:
    """Return (r, g, b, a) in [0, 1] for one subpixel of the frosted-glass glyph."""
    d, part = glyph_parts_sd(x, y)
    if d > 0.0:
        return 0.0, 0.0, 0.0, 0.0

    depth = -d  # pixels inward from the silhouette edge

    # Outward unit normal via central differences on the SDF.
    eps = 0.35
    gx = glyph_sd(x + eps, y) - glyph_sd(x - eps, y)
    gy = glyph_sd(x, y + eps) - glyph_sd(x, y - eps)
    glen = math.hypot(gx, gy)
    if glen > 1e-6:
        nx, ny = gx / glen, gy / glen
    else:
        nx, ny = 0.0, -1.0

    # --- Sony PS Vita frosted-acrylic Quick Menu lighting model ---
    # 1. Translucent frosted-silver interior core (slightly recessed, like Music/Mic/Headset).
    t_vert = max(0.0, min(1.0, (y - 19.0) / 44.0))
    core_lum = 0.84 - 0.08 * t_vert
    core_alpha = 0.78

    # 2. Inner bevel rim highlight along the silhouette edge (strongest at top & bottom rims,
    #    matching Sony's bright white perimeter catchlight).
    rim_band = math.exp(-((depth - 0.75) / 1.35) ** 2)
    # Top-lit directional bias + subtle bottom bounce catchlight (very characteristic of Vita icons).
    top_light = max(0.0, -ny * 0.85 - nx * 0.35)
    bot_bounce = max(0.0, ny * 0.75 + nx * 0.20)
    rim_strength = rim_band * (0.52 + 0.48 * top_light + 0.36 * bot_bounce)

    # 3. Subtle inner recessed groove just behind the rim on larger shapes (cup body)
    #    for crisp embossed frosted-glass depth.
    groove = 0.0
    if part == 0:
        groove = math.exp(-((depth - 3.1) / 1.55) ** 2) * 0.10

    # 4. Soft glossy glass sheen across the upper-left curve of the mug body + top rim catchlight.
    spec = 0.0
    if part == 0:
        # Subtle curved cylindrical highlight on the left-front of the cup.
        u = (x - 31.5) / 6.5
        v = (y - 40.5) / 8.5
        sheen = math.exp(-(u * u * 1.35 + v * v * 0.85)) * smoothstep(1.5, 4.0, depth)
        # Extra crisp top lip highlight across the cup rim.
        lip = math.exp(-((y - 34.0) / 1.25) ** 2) * smoothstep(23.5, 26.0, x) * smoothstep(49.5, 46.5, x)
        # Soft lower-curve glass caustic reflection inside the rounded bottom.
        caustic = math.exp(-((y - 53.5) / 1.8) ** 2) * math.exp(-((x - 36.5) / 8.5) ** 2)
        spec = 0.14 * sheen + 0.18 * lip + 0.14 * caustic
    elif part == 1:
        # Top curve of handle catches light.
        spec = 0.12 * max(0.0, -ny)
    elif part == 2:
        # Crisp bright specular line along the top edge of the saucer.
        spec = 0.16 * max(0.0, -ny)
    elif part == 3:
        # Subtle glowy sheen on the thin steam wisps.
        core_alpha = 0.80
        spec = 0.10 * max(0.0, -ny * 0.7 - nx * 0.5)

    lum = core_lum - groove + 0.24 * rim_strength + spec
    alpha = core_alpha + 0.21 * rim_strength + 0.10 * spec

    lum = max(0.0, min(1.0, lum))
    alpha = max(0.0, min(0.98, alpha))
    return lum, lum, lum, alpha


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
    scale_to_design = DESIGN_SIZE / size
    scale_from_design = size / DESIGN_SIZE
    step = 1.0 / SUPERSAMPLE
    offset = step * 0.5
    inv_samples = 1.0 / (SUPERSAMPLE * SUPERSAMPLE)

    fg_r = [0.0] * (size * size)
    fg_g = [0.0] * (size * size)
    fg_b = [0.0] * (size * size)
    fg_a = [0.0] * (size * size)
    fg_cov = [0.0] * (size * size)

    for row in range(size):
        row_base = row * size
        for col in range(size):
            # Fast bounding-box reject outside glyph + margin.
            cx = (col + 0.5) * scale_to_design
            cy = (row + 0.5) * scale_to_design
            if cx < 15.0 or cx > 65.0 or cy < 15.0 or cy > 66.0:
                continue

            pr = pg = pb = pa = cov = 0.0
            for sy in range(SUPERSAMPLE):
                y = (row + offset + sy * step) * scale_to_design
                for sx in range(SUPERSAMPLE):
                    x = (col + offset + sx * step) * scale_to_design
                    r, g, b, a = shade_subpixel(x, y)
                    if a > 0.0:
                        # Premultiplied accumulation for clean anti-aliased edges.
                        pr += r * a
                        pg += g * a
                        pb += b * a
                        pa += a
                        cov += 1.0

            idx = row_base + col
            fg_r[idx] = pr * inv_samples
            fg_g[idx] = pg * inv_samples
            fg_b[idx] = pb * inv_samples
            fg_a[idx] = pa * inv_samples
            fg_cov[idx] = cov * inv_samples

    # Tight soft drop shadow beneath the frosted glyph.
    dx = SHADOW_OFFSET_X * scale_from_design
    dy = SHADOW_OFFSET_Y * scale_from_design
    shifted = [0.0] * (size * size)
    for y in range(size):
        for x in range(size):
            shifted[y * size + x] = sample_bilinear(fg_cov, size, x - dx, y - dy)
    shadow_cov = gaussian_blur(shifted, size, SHADOW_SIGMA * scale_from_design)

    pixels = bytearray(size * size * 4)
    for idx in range(size * size):
        a_fg = fg_a[idx]
        a_sh = shadow_cov[idx] * SHADOW_ALPHA
        a_out = a_fg + a_sh * (1.0 - a_fg)
        if a_out <= 1e-6:
            continue

        # Porter-Duff "premultiplied foreground over black shadow" -> straight RGBA.
        r_out = fg_r[idx] / a_out
        g_out = fg_g[idx] / a_out
        b_out = fg_b[idx] / a_out

        base = idx * 4
        pixels[base + 0] = int(round(min(255.0, max(0.0, r_out * 255.0))))
        pixels[base + 1] = int(round(min(255.0, max(0.0, g_out * 255.0))))
        pixels[base + 2] = int(round(min(255.0, max(0.0, b_out * 255.0))))
        pixels[base + 3] = int(round(min(255.0, max(0.0, a_out * 255.0))))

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
