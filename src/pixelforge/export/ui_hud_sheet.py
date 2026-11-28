"""Diagnostic contact sheet rendering for `.ui.py` HUD/viewport compositions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

import numpy as np
from numpy.typing import NDArray

from pixelforge.core.types import StylePack
from pixelforge.export._canvas import Rgb, composite_rgba, draw_checkerboard
from pixelforge.export._font import draw_bitmap_text, fill_rgba_rect, measure_text
from pixelforge.export.png import rgba_to_png, surface_to_rgba
from pixelforge.export.ui_hud_models import (
    HudCompositionResult,
    HudSheetResult,
    UiElementPlacement,
)

_BG_MAIN: Final[Rgb] = (18, 22, 29)
_BG_HEADER: Final[Rgb] = (28, 34, 45)
_BORDER_SUBTLE: Final[Rgb] = (48, 56, 70)
_TEXT_LIGHT: Final[Rgb] = (230, 237, 243)
_TEXT_MUTED: Final[Rgb] = (139, 148, 158)
_TEXT_WARN: Final[Rgb] = (248, 189, 73)
_TEXT_ERR: Final[Rgb] = (255, 123, 114)
_TEXT_OK: Final[Rgb] = (86, 211, 100)
_RULER_COLOR: Final[Rgb] = (121, 192, 255)
_CHECK_DARK_A: Final[Rgb] = (13, 17, 23)
_CHECK_DARK_B: Final[Rgb] = (24, 30, 40)


def _choose_hud_zoom(vw: int, vh: int) -> int:
    max_dim = max(vw, vh)
    if max_dim <= 160:
        return 3
    if max_dim <= 400:
        return 2
    return 1


def _draw_rect_outline(
    canvas: NDArray[np.uint8],
    x: int,
    y: int,
    w: int,
    h: int,
    rgb: Rgb,
) -> None:
    if w <= 0 or h <= 0:
        return
    ch, cw, _ = canvas.shape
    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(cw - 1, x + w - 1)
    y1 = min(ch - 1, y + h - 1)
    if x0 > x1 or y0 > y1:
        return
    if 0 <= y < ch:
        canvas[y, x0 : x1 + 1] = (*rgb, 255)
    if 0 <= y + h - 1 < ch:
        canvas[y + h - 1, x0 : x1 + 1] = (*rgb, 255)
    if 0 <= x < cw:
        canvas[y0 : y1 + 1, x] = (*rgb, 255)
    if 0 <= x + w - 1 < cw:
        canvas[y0 : y1 + 1, x + w - 1] = (*rgb, 255)


def _format_element_line(p: UiElementPlacement) -> str:
    status = "OK" if p.in_bounds else f"CLIP({p.clipped_pixels}px)"
    contrast = f" c={p.text_contrast:.0f}" if p.text_contrast is not None else ""
    lc = " [LOW_CONTRAST]" if p.low_contrast else ""
    ov = f" [OV:{','.join(p.overlaps)}]" if p.overlaps else ""
    return (
        f"{p.element_id} [{p.role}] {p.anchor} -> ({p.dest_x},{p.dest_y}) "
        f"{p.width}x{p.height} z={p.z_index} [{status}]{contrast}{lc}{ov}"
    )


@dataclass(frozen=True)
class _HudSheetLayout:
    pad: int
    header_h: int
    zoom_val: int
    zoom_x: int
    zoom_y: int
    zoomed_w: int
    zoomed_h: int
    native_x: int
    native_y: int
    table_y: int
    canvas_w: int
    canvas_h: int
    title_line: str
    summary_line: str
    summary_color: Rgb
    element_lines: list[str]


def _compute_hud_sheet_layout(
    result: HudCompositionResult,
    zoom: int | None,
) -> _HudSheetLayout:
    pad = 16
    header_h = 38
    vw, vh = result.viewport_width, result.viewport_height
    zoom_val = zoom if zoom is not None and zoom > 0 else _choose_hud_zoom(vw, vh)
    zoomed_w = vw * zoom_val
    zoomed_h = vh * zoom_val

    zoom_x = pad + 26
    zoom_y = header_h + pad + 14
    native_x = zoom_x + zoomed_w + 20
    native_y = header_h + pad

    element_lines = [_format_element_line(p) for p in result.placements] or ["(no HUD elements)"]
    max_line_w = max(measure_text(line)[0] for line in element_lines)

    backdrop_label = result.backdrop_scene_id or "none"
    title_line = f"HUD: {result.ui_id}  style={result.style_id}  backdrop={backdrop_label}"
    hud_pct = result.hud_coverage_ratio * 100.0
    summary_line = (
        f"viewport={vw}x{vh}  zoom={zoom_val}x  hud_ratio={hud_pct:.1f}%  "
        f"elements={len(result.placements)}  oob={result.out_of_bounds_count}  "
        f"overlaps={result.overlap_count}  low_contrast={result.low_contrast_count}"
    )
    has_err = result.out_of_bounds_count > 0 or result.low_contrast_count > 0
    has_warn = result.overlap_count > 0 or hud_pct > 40.0
    summary_color = _TEXT_ERR if has_err else (_TEXT_WARN if has_warn else _TEXT_OK)

    right_col_w = max(vw + 16, 180)
    table_y = max(zoom_y + zoomed_h + 18, native_y + vh + 32)
    table_h = 18 + len(element_lines) * 12

    canvas_w = max(
        native_x + right_col_w + pad,
        pad + max_line_w + pad,
        pad + max(measure_text(title_line)[0], measure_text(summary_line)[0]) + pad,
    )
    canvas_h = table_y + table_h + pad
    return _HudSheetLayout(
        pad=pad,
        header_h=header_h,
        zoom_val=zoom_val,
        zoom_x=zoom_x,
        zoom_y=zoom_y,
        zoomed_w=zoomed_w,
        zoomed_h=zoomed_h,
        native_x=native_x,
        native_y=native_y,
        table_y=table_y,
        canvas_w=canvas_w,
        canvas_h=canvas_h,
        title_line=title_line,
        summary_line=summary_line,
        summary_color=summary_color,
        element_lines=element_lines,
    )


def generate_hud_sheet(
    result: HudCompositionResult,
    style: StylePack,
    *,
    variant: str | None = None,
    zoom: int | None = None,
) -> HudSheetResult:
    """Render a diagnostic HUD viewport contact sheet with 1x preview, ruler, and bounds."""
    layout = _compute_hud_sheet_layout(result, zoom)
    canvas = np.empty((layout.canvas_h, layout.canvas_w, 4), dtype=np.uint8)
    canvas[:, :] = (*_BG_MAIN, 255)
    fill_rgba_rect(canvas, 0, 0, layout.canvas_w, layout.header_h, _BG_HEADER)
    fill_rgba_rect(canvas, 0, layout.header_h, layout.canvas_w, 1, _BORDER_SUBTLE)

    draw_bitmap_text(canvas, layout.title_line, layout.pad, 8, _TEXT_LIGHT)
    draw_bitmap_text(canvas, layout.summary_line, layout.pad, 22, layout.summary_color)

    rgba_1x = surface_to_rgba(result.surface, style, variant=variant)
    zoom_val = layout.zoom_val
    zoomed_rgba = np.repeat(np.repeat(rgba_1x, zoom_val, axis=0), zoom_val, axis=1)

    draw_checkerboard(
        canvas,
        layout.zoom_x,
        layout.zoom_y,
        layout.zoomed_w,
        layout.zoomed_h,
        _CHECK_DARK_A,
        _CHECK_DARK_B,
        8,
    )
    composite_rgba(canvas, zoomed_rgba, layout.zoom_x, layout.zoom_y)
    _draw_rect_outline(
        canvas,
        layout.zoom_x - 1,
        layout.zoom_y - 1,
        layout.zoomed_w + 2,
        layout.zoomed_h + 2,
        _BORDER_SUBTLE,
    )

    vw, vh = result.viewport_width, result.viewport_height
    tick_step = 32 if max(vw, vh) >= 160 else 16
    for x in range(0, vw + 1, tick_step):
        px = layout.zoom_x + x * zoom_val
        fill_rgba_rect(canvas, px, layout.zoom_y - 3, 1, 3, _RULER_COLOR)
        if x < vw:
            draw_bitmap_text(canvas, str(x), px, layout.zoom_y - 11, _RULER_COLOR)
    for y in range(0, vh + 1, tick_step):
        py = layout.zoom_y + y * zoom_val
        fill_rgba_rect(canvas, layout.zoom_x - 3, py, 3, 1, _RULER_COLOR)
        if y < vh:
            label = str(y)
            tw, _ = measure_text(label)
            draw_bitmap_text(canvas, label, max(4, layout.zoom_x - 5 - tw), py, _RULER_COLOR)

    for p in result.placements:
        has_warn = p.low_contrast or bool(p.overlaps)
        color = _TEXT_ERR if not p.in_bounds else (_TEXT_WARN if has_warn else _TEXT_OK)
        rx = layout.zoom_x + p.dest_x * zoom_val
        ry = layout.zoom_y + p.dest_y * zoom_val
        _draw_rect_outline(canvas, rx, ry, p.width * zoom_val, p.height * zoom_val, color)
        draw_bitmap_text(canvas, p.element_id, rx + 2, max(layout.zoom_y, ry - 8), color)

    draw_bitmap_text(canvas, "1X NATIVE VIEWPORT", layout.native_x, layout.native_y, _TEXT_MUTED)
    draw_checkerboard(
        canvas,
        layout.native_x,
        layout.native_y + 10,
        vw,
        vh,
        _CHECK_DARK_A,
        _CHECK_DARK_B,
        4,
    )
    composite_rgba(canvas, rgba_1x, layout.native_x, layout.native_y + 10)
    _draw_rect_outline(
        canvas,
        layout.native_x - 1,
        layout.native_y + 9,
        vw + 2,
        vh + 2,
        _BORDER_SUBTLE,
    )

    draw_bitmap_text(canvas, "HUD ELEMENTS", layout.pad, layout.table_y, _TEXT_LIGHT)
    for idx, line in enumerate(layout.element_lines):
        if idx < len(result.placements):
            pl = result.placements[idx]
            has_row_warn = pl.low_contrast or bool(pl.overlaps)
            row_col = (
                _TEXT_ERR if not pl.in_bounds else (_TEXT_WARN if has_row_warn else _TEXT_MUTED)
            )
        else:
            row_col = _TEXT_MUTED
        draw_bitmap_text(canvas, line, layout.pad, layout.table_y + 14 + idx * 12, row_col)

    return HudSheetResult(
        width=layout.canvas_w,
        height=layout.canvas_h,
        rgba=canvas,
        png=rgba_to_png(canvas),
    )


__all__ = ["generate_hud_sheet"]
