#!/usr/bin/env python3
"""Generate animated Plymouth sprite assets and keyframe previews for BANYUX OS.

Uses canonical logo.png together with Cairo and Pango (Inter Display) at 4x
supersampling so every lockup sprite shares an identical height and baseline.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import Sequence

import cairo
import gi
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo  # noqa: E402


REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT_DIR = REPO_ROOT / "configs" / "plymouth" / "banyux-os"

# Shared lockup geometry at 1x resolution. All lockup sprites use ROW_H so
# splash.script can align them on a single lockup_y coordinate.
ROW_H = 116
BASELINE_Y = 92
LOGO_TARGET_H = 55

# Exact spacing constants shared with splash.script math.
GAP_B_ANYUX = 2
GAP_ANYUX_OS = 18

# Canonical BANYUX splash palette (matches splash.script background).
BG_RGB = (14, 24, 48)
TEXT_ANYUX_RGB = (242, 247, 255)
OS_GRAD_STOPS = (
    (0.0, (125, 216, 255)),  # #7DD8FF luminous cyan highlight
    (0.48, (34, 148, 255)),  # #2294FF vibrant sapphire
    (1.0, (14, 96, 245)),    # #0E60F5 rich cobalt
)

# Loader capsule dimensions and padding for soft bloom.
TRACK_W = 280
TRACK_H = 6
PILL_CORE_W = 92
PILL_CORE_H = 6
PILL_PAD_X = 12
PILL_PAD_Y = 10


def _render_logo_b(logo_path: Path, out_path: Path) -> Image.Image:
    """Strip low-alpha halo residue, crop to opaque bounds, and align to BASELINE_Y."""
    src = Image.open(logo_path).convert("RGBA")
    arr = np.array(src, dtype=np.uint8)
    # Remove invisible background-cutout residue (alpha 1..15) so bbox reflects visible glyph ink.
    arr[..., 3] = np.where(arr[..., 3] < 16, 0, arr[..., 3])
    cleaned = Image.fromarray(arr, mode="RGBA")
    bbox = cleaned.getbbox()
    if bbox is None:
        raise ValueError(f"Logo image has no opaque pixels: {logo_path}")

    cropped = cleaned.crop(bbox)
    cw, ch = cropped.size
    target_w = max(1, round(cw * LOGO_TARGET_H / ch))

    # Supersample downscale cleanly; leave 1px side margin for anti-aliased edges.
    resized = cropped.resize((target_w, LOGO_TARGET_H), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (target_w + 2, ROW_H), (0, 0, 0, 0))
    paste_y = BASELINE_Y + 1 - LOGO_TARGET_H
    canvas.alpha_composite(resized, (1, paste_y))
    canvas.save(out_path, optimize=True)
    return canvas


def _render_glow(out_path: Path, size: int = 340) -> Image.Image:
    """Render soft sapphire ambient glow sprite centered behind the B emblem."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    half = (size - 1) / 2.0
    dist = np.hypot(xx - half, yy - half) / half
    falloff = np.clip(1.0 - dist, 0.0, 1.0)
    # Double smoothstep curve guarantees zero visible box boundary on dark slate.
    smooth = (falloff ** 2.4) * 0.28

    rgba = np.zeros((size, size, 4), dtype=np.uint8)
    # Blend subtly from bright cyan core to deep sapphire outer halo.
    core_mix = np.clip(1.0 - dist * 1.4, 0.0, 1.0)
    rgba[..., 0] = np.clip(24 + 52 * core_mix, 0, 255).astype(np.uint8)
    rgba[..., 1] = np.clip(112 + 88 * core_mix, 0, 255).astype(np.uint8)
    rgba[..., 2] = np.clip(246 + 9 * core_mix, 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(smooth * 255.0, 0, 255).astype(np.uint8)

    img = Image.fromarray(rgba, mode="RGBA")
    img.save(out_path, optimize=True)
    return img


def _pango_text_alpha(
    text: str,
    font_desc: str,
    scale: int = 4,
    letter_spacing_pt: float = 0.0,
) -> tuple[Image.Image, int, int]:
    """Rasterize text alpha mask via PangoCairo at 4x scale with baseline info."""
    surf_w = 2400
    surf_h = ROW_H * scale
    surf = cairo.ImageSurface(cairo.FORMAT_A8, surf_w, surf_h)
    ctx = cairo.Context(surf)

    layout = PangoCairo.create_layout(ctx)
    desc = Pango.FontDescription.from_string(font_desc)
    layout.set_font_description(desc)
    layout.set_text(text, -1)

    if letter_spacing_pt != 0.0:
        attrs = Pango.AttrList()
        attrs.insert(Pango.attr_letter_spacing_new(int(letter_spacing_pt * Pango.SCALE)))
        layout.set_attributes(attrs)

    ink_rect, _ = layout.get_pixel_extents()
    baseline_layout = layout.get_baseline() / Pango.SCALE
    draw_x = max(16, -ink_rect.x + 16)
    draw_y = (BASELINE_Y * scale) - baseline_layout

    ctx.move_to(draw_x, draw_y)
    PangoCairo.show_layout(ctx, layout)
    surf.flush()

    stride = surf.get_stride()
    buf = np.frombuffer(surf.get_data(), dtype=np.uint8).reshape((surf_h, stride))
    alpha_arr = buf[:, :surf_w].copy()

    mask_4x = Image.fromarray(alpha_arr, mode="L")
    bbox = mask_4x.getbbox()
    if bbox is None:
        raise ValueError(f"Rendered text produced empty mask: {text!r}")

    pad = 2 * scale
    x0 = max(0, bbox[0] - pad)
    x1 = min(surf_w, bbox[2] + pad)
    crop_w_1x = max(1, round((x1 - x0) / scale))
    cropped = mask_4x.crop((x0, 0, x1, surf_h))
    final_mask = cropped.resize((crop_w_1x, ROW_H), Image.Resampling.LANCZOS)
    return final_mask, crop_w_1x, ROW_H


def _render_solid_text(mask: Image.Image, rgb: tuple[int, int, int], out_path: Path) -> Image.Image:
    """Apply straight RGB color onto an antialiased alpha mask."""
    img = Image.new("RGBA", mask.size, rgb + (0,))
    img.putalpha(mask)
    img.save(out_path, optimize=True)
    return img


def _render_gradient_text(
    mask: Image.Image,
    stops: Sequence[tuple[float, tuple[int, int, int]]],
    out_path: Path,
) -> Image.Image:
    """Apply diagonal BANYUX sapphire gradient inside the text ink bounding box."""
    w, h = mask.size
    bbox = mask.getbbox() or (0, 0, w, h)
    bx0, by0, bx1, by1 = bbox
    bw = max(1, bx1 - bx0)
    bh = max(1, by1 - by0)

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    tx = np.clip((xx - bx0) / bw, 0.0, 1.0)
    ty = np.clip((yy - by0) / bh, 0.0, 1.0)
    t = 0.40 * tx + 0.60 * ty

    rgb = np.zeros((h, w, 3), dtype=np.float32)
    for idx in range(len(stops) - 1):
        t0, c0 = stops[idx]
        t1, c1 = stops[idx + 1]
        local = np.clip((t - t0) / max(1e-5, t1 - t0), 0.0, 1.0)
        weight = (t >= t0) & (t <= t1 if idx == len(stops) - 2 else t < t1)
        for ch in range(3):
            grad = c0[ch] + (c1[ch] - c0[ch]) * local
            rgb[..., ch] = np.where(weight, grad, rgb[..., ch])

    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    rgba[..., 3] = np.array(mask, dtype=np.uint8)

    img = Image.fromarray(rgba, mode="RGBA")
    img.save(out_path, optimize=True)
    return img


def _render_loader_track(out_path: Path) -> Image.Image:
    """Render recessed dark glass pill track for bottom loading bar."""
    scale = 4
    w, h = TRACK_W * scale, TRACK_H * scale
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    r = h // 2
    draw.rounded_rectangle((0, 0, w - 1, h - 1), radius=r, fill=(195, 222, 255, 42))
    draw.rounded_rectangle(
        (scale // 2, scale // 2, w - 1 - scale // 2, h - 1 - scale // 2),
        radius=max(1, r - scale // 2),
        outline=(140, 200, 255, 50),
        width=max(1, scale // 2),
    )
    final = img.resize((TRACK_W, TRACK_H), Image.Resampling.LANCZOS)
    final.save(out_path, optimize=True)
    return final


def _render_loader_pill(out_path: Path) -> Image.Image:
    """Render glowing sapphire-cyan sliding pill sprite."""
    total_w = PILL_CORE_W + PILL_PAD_X * 2
    total_h = PILL_CORE_H + PILL_PAD_Y * 2

    # Soft halo layer blurred at 1x around core capsule.
    halo = Image.new("RGBA", (total_w, total_h), (0, 0, 0, 0))
    halo_draw = ImageDraw.Draw(halo)
    halo_draw.rounded_rectangle(
        (PILL_PAD_X, PILL_PAD_Y, PILL_PAD_X + PILL_CORE_W - 1, PILL_PAD_Y + PILL_CORE_H - 1),
        radius=PILL_CORE_H // 2,
        fill=(48, 174, 255, 165),
    )
    halo = halo.filter(ImageFilter.GaussianBlur(radius=4.5))

    # Crisp 4x supersampled core capsule with horizontal sapphire-cyan-ice gradient.
    scale = 4
    core_w4 = PILL_CORE_W * scale
    core_h4 = PILL_CORE_H * scale
    xx = np.linspace(0.0, 1.0, core_w4, dtype=np.float32)[None, :]
    mid_cyan = np.sin(np.pi * xx)
    r = np.clip(18 + 115 * mid_cyan, 0, 255)
    g = np.clip(112 + 122 * mid_cyan, 0, 255)
    b = np.clip(248 + 7 * mid_cyan, 0, 255)
    grad = np.zeros((core_h4, core_w4, 4), dtype=np.uint8)
    grad[..., 0] = r.astype(np.uint8)
    grad[..., 1] = g.astype(np.uint8)
    grad[..., 2] = b.astype(np.uint8)
    grad[..., 3] = 255

    mask = Image.new("L", (core_w4, core_h4), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle((0, 0, core_w4 - 1, core_h4 - 1), radius=core_h4 // 2, fill=255)
    core_img = Image.fromarray(grad, mode="RGBA")
    core_img.putalpha(mask)
    core_1x = core_img.resize((PILL_CORE_W, PILL_CORE_H), Image.Resampling.LANCZOS)

    halo.alpha_composite(core_1x, (PILL_PAD_X, PILL_PAD_Y))
    halo.save(out_path, optimize=True)
    return halo


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def _ease_out_quart(t: float) -> float:
    u = 1.0 - _clamp01(t)
    return 1.0 - u * u * u * u


def _ease_in_out_cubic(t: float) -> float:
    x = _clamp01(t)
    if x < 0.5:
        return 4.0 * x * x * x
    return 1.0 - ((-2.0 * x + 2.0) ** 3) / 2.0


def _scale_alpha(img: Image.Image, alpha: float) -> Image.Image:
    if alpha >= 0.999:
        return img
    if alpha <= 0.001:
        return Image.new("RGBA", img.size, (0, 0, 0, 0))
    copy = img.copy()
    a = copy.getchannel("A").point(lambda v: round(v * alpha))
    copy.putalpha(a)
    return copy


def _render_frame(
    tick: int,
    width: int,
    height: int,
    assets: dict[str, Image.Image],
) -> Image.Image:
    """Simulate splash.script exact 50 FPS state for keyframe/GIF preview."""
    frame = Image.new("RGBA", (width, height), BG_RGB + (255,))
    logo_b = assets["logo_b"]
    glow = assets["b_glow"]
    anyux = assets["text_anyux"]
    os_img = assets["text_os"]
    track = assets["loader_track"]
    pill = assets["loader_pill"]

    b_w, row_h = logo_b.size
    a_w, _ = anyux.size
    o_w, _ = os_img.size

    total_w = b_w + GAP_B_ANYUX + a_w + GAP_ANYUX_OS + o_w
    center_x = width / 2.0
    lockup_y = round(height * 0.45 - row_h / 2.0)

    b_start_x = center_x - b_w / 2.0
    b_target_x = center_x - total_w / 2.0
    anyux_target_x = b_target_x + b_w + GAP_B_ANYUX
    os_target_x = anyux_target_x + a_w + GAP_ANYUX_OS

    glow_fade = 0.35 + 0.65 * _ease_in_out_cubic(tick / 18.0)
    slide_t = _ease_out_quart((tick - 42) / 36.0)
    b_x = round(b_start_x + (b_target_x - b_start_x) * slide_t)

    a_t = (tick - 50) / 34.0
    a_ease = _ease_out_quart(a_t)
    a_alpha = _ease_in_out_cubic(min(1.0, max(0.0, a_t * 1.45)))
    a_x = max(b_x + b_w + GAP_B_ANYUX, round(anyux_target_x + 44.0 * (1.0 - a_ease)))

    o_t = (tick - 56) / 34.0
    o_ease = _ease_out_quart(o_t)
    o_alpha = _ease_in_out_cubic(min(1.0, max(0.0, o_t * 1.45)))
    o_x = max(a_x + a_w + GAP_ANYUX_OS, round(os_target_x + 56.0 * (1.0 - o_ease)))

    glow_alpha = glow_fade * (0.78 + 0.22 * math.sin(tick * 0.08))
    glow_x = round(b_x + b_w / 2.0 - glow.width / 2.0)
    glow_y = round(lockup_y + BASELINE_Y - LOGO_TARGET_H / 2.0 - glow.height / 2.0)

    frame.alpha_composite(_scale_alpha(glow, glow_alpha), (glow_x, glow_y))
    if a_alpha > 0.01:
        frame.alpha_composite(_scale_alpha(anyux, a_alpha), (a_x, lockup_y))
    if o_alpha > 0.01:
        frame.alpha_composite(_scale_alpha(os_img, o_alpha), (o_x, lockup_y))
    frame.alpha_composite(logo_b, (b_x, lockup_y))

    loader_alpha = _ease_in_out_cubic((tick - 86) / 16.0)
    if loader_alpha > 0.01:
        track_x = round(center_x - track.width / 2.0)
        track_y = round(lockup_y + row_h + 18)
        frame.alpha_composite(_scale_alpha(track, loader_alpha), (track_x, track_y))

        phase_ticks = max(0, tick - 86)
        pos = 0.5 - 0.5 * math.cos(phase_ticks * math.pi / 75.0)
        travel = TRACK_W - PILL_CORE_W
        pill_x = round(track_x - PILL_PAD_X + travel * pos)
        pill_y = round(track_y - PILL_PAD_Y)
        frame.alpha_composite(_scale_alpha(pill, loader_alpha), (pill_x, pill_y))

    return frame.convert("RGB")


def _write_previews(preview_dir: Path, assets: dict[str, Image.Image]) -> None:
    """Create contact sheet PNG and animated GIF preview in preview_dir."""
    preview_dir.mkdir(parents=True, exist_ok=True)

    keyframes = [
        (24, "0.48s: Solo B Centered"),
        (42, "0.84s: Transition Starts"),
        (58, "1.16s: B Slides Left + anyux"),
        (70, "1.40s: OS Follows Smoothly"),
        (92, "1.84s: Banyux OS Settled"),
        (128, "2.56s: Loader Active"),
    ]

    tile_w, tile_h = 640, 360
    sheet_cols, sheet_rows = 2, 3
    sheet = Image.new("RGB", (tile_w * sheet_cols + 30, tile_h * sheet_rows + 40), (8, 14, 28))
    draw = ImageDraw.Draw(sheet)

    for idx, (tick, caption) in enumerate(keyframes):
        full = _render_frame(tick, 1280, 720, assets)
        thumb = full.resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        col = idx % sheet_cols
        row = idx // sheet_cols
        ox = 10 + col * (tile_w + 10)
        oy = 10 + row * (tile_h + 10)
        sheet.paste(thumb, (ox, oy))
        draw.rectangle((ox, oy, ox + tile_w - 1, oy + tile_h - 1), outline=(35, 65, 118), width=1)
        draw.rectangle((ox + 12, oy + 12, ox + 260, oy + 38), fill=(12, 22, 46))
        draw.text((ox + 20, oy + 18), caption, fill=(140, 210, 255))

    sheet_path = preview_dir / "banyux-plymouth-keyframes.png"
    sheet.save(sheet_path, optimize=True)

    gif_frames: list[Image.Image] = []
    for tick in range(0, 190, 2):
        full = _render_frame(tick, 1280, 720, assets)
        gif_frames.append(full.resize((640, 360), Image.Resampling.BILINEAR))

    gif_path = preview_dir / "banyux-plymouth-preview.gif"
    gif_frames[0].save(
        gif_path,
        save_all=True,
        append_images=gif_frames[1:],
        duration=40,
        loop=0,
        optimize=False,
    )
    print(f"Wrote preview sheet: {sheet_path}")
    print(f"Wrote preview GIF:   {gif_path}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate BANYUX OS Plymouth splash sprites.")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--preview-dir", type=Path, default=None)
    args = parser.parse_args()

    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    logo_src = out_dir / "logo.png"
    if not logo_src.is_file():
        raise FileNotFoundError(f"Canonical logo.png not found at {logo_src}")

    logo_b = _render_logo_b(logo_src, out_dir / "logo_b.png")
    b_glow = _render_glow(out_dir / "b_glow.png")

    anyux_mask, a_w, a_h = _pango_text_alpha(
        "anyux",
        "Inter Display Bold, DejaVu Sans Bold 260px",
        scale=4,
        letter_spacing_pt=-1.0,
    )
    text_anyux = _render_solid_text(anyux_mask, TEXT_ANYUX_RGB, out_dir / "text_anyux.png")

    os_mask, o_w, o_h = _pango_text_alpha(
        "OS",
        "Inter Display ExtraBold, DejaVu Sans Bold 278px",
        scale=4,
        letter_spacing_pt=0.5,
    )
    text_os = _render_gradient_text(os_mask, OS_GRAD_STOPS, out_dir / "text_os.png")

    loader_track = _render_loader_track(out_dir / "loader_track.png")
    loader_pill = _render_loader_pill(out_dir / "loader_pill.png")

    print(
        f"Generated sprites in {out_dir}:\n"
        f"  logo_b.png      {logo_b.size}\n"
        f"  b_glow.png      {b_glow.size}\n"
        f"  text_anyux.png  ({a_w}, {a_h})\n"
        f"  text_os.png     ({o_w}, {o_h})\n"
        f"  loader_track    {loader_track.size}\n"
        f"  loader_pill     {loader_pill.size}"
    )

    if args.preview_dir is not None:
        _write_previews(
            args.preview_dir,
            {
                "logo_b": logo_b,
                "b_glow": b_glow,
                "text_anyux": text_anyux,
                "text_os": text_os,
                "loader_track": loader_track,
                "loader_pill": loader_pill,
            },
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
