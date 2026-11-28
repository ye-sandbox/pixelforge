"""Comparative candidate `.candidates.contact.png` generator for visual selection."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import numpy as np
from numpy.typing import NDArray

from pixelforge.core.surface import orphan_pixel_mask
from pixelforge.core.types import TRANSPARENT_INDEX, AssetSpec, StylePack
from pixelforge.export._canvas import Rgb, composite_rgba, draw_checkerboard
from pixelforge.export._font import draw_bitmap_text, fill_rgba_rect, measure_text
from pixelforge.export.bundle import RenderedFrame
from pixelforge.export.contact_sheet import choose_zoom
from pixelforge.export.png import rgba_to_png, surface_to_rgba
from pixelforge.guard.critic import CriticVerdict
from pixelforge.guard.types import GuardViolation

_BG_MAIN: Final[Rgb] = (18, 22, 29)
_BG_HEADER: Final[Rgb] = (28, 34, 45)
_BG_CARD: Final[Rgb] = (22, 27, 36)
_BG_BADGE: Final[Rgb] = (15, 20, 28)
_BORDER_SUBTLE: Final[Rgb] = (48, 56, 70)
_TEXT_LIGHT: Final[Rgb] = (230, 237, 243)
_TEXT_MUTED: Final[Rgb] = (139, 148, 158)
_TEXT_OK: Final[Rgb] = (86, 211, 100)
_TEXT_WARN: Final[Rgb] = (248, 189, 73)
_TEXT_ERR: Final[Rgb] = (248, 81, 73)
_TEXT_ACCENT: Final[Rgb] = (121, 192, 255)
_CHECK_DARK_A: Final[Rgb] = (13, 17, 23)
_CHECK_DARK_B: Final[Rgb] = (24, 30, 40)
_CHECK_LIGHT_A: Final[Rgb] = (230, 237, 243)
_CHECK_LIGHT_B: Final[Rgb] = (208, 215, 222)


@dataclass(frozen=True)
class CandidateSheetEntry:
    """Single evaluated candidate variant rendered into a comparative contact sheet."""

    variant_name: str
    spec: AssetSpec
    style: StylePack
    frames: tuple[RenderedFrame, ...]
    verdict: CriticVerdict
    violations: tuple[GuardViolation, ...] = ()
    source_path: Path | None = None


@dataclass(frozen=True)
class CandidateSheetOptions:
    """Configuration options for `generate_candidate_sheet`."""

    group: str = "candidates"
    variant: str | None = None
    scale: int | None = None
    columns: int | None = None
    title: str | None = None


@dataclass(frozen=True)
class CandidateMetrics:
    """Compact deterministic craft and pixel metrics for one candidate."""

    index: int
    variant_name: str
    id: str
    style_id: str
    width: int
    height: int
    score: int
    passed: bool
    coverage_pct: float
    color_count: int
    orphan_pixels: int
    craft_rules: tuple[str, ...]
    error_count: int
    warning_count: int


@dataclass(frozen=True)
class CandidateSheetResult:
    """Generated comparative candidate sheet RGBA buffer, PNG bytes, and per-card metrics."""

    width: int
    height: int
    rgba: NDArray[np.uint8]
    png: bytes
    candidates: tuple[CandidateMetrics, ...]


def compute_candidate_metrics(
    entry: CandidateSheetEntry,
    *,
    index: int,
) -> CandidateMetrics:
    """Compute compact coverage, color count, orphan, and craft-rule metrics for a candidate."""
    primary = entry.frames[0]
    surf = primary.surface
    opaque = surf.data != TRANSPARENT_INDEX
    opaque_count = int(np.count_nonzero(opaque))
    total_pixels = surf.width * surf.height
    coverage_pct = round((opaque_count / total_pixels) * 100.0, 1) if total_pixels > 0 else 0.0
    orphan_count = int(np.count_nonzero(orphan_pixel_mask(surf)))

    used_indices: set[int] = set()
    for item in entry.frames:
        for val in np.unique(item.surface.data).tolist():
            if val != TRANSPARENT_INDEX:
                used_indices.add(int(val))

    craft_rules = tuple(sorted({v.rule for v in entry.violations}))
    errors = sum(1 for v in entry.violations if v.severity == "error")
    warnings = sum(1 for v in entry.violations if v.severity == "warning")

    return CandidateMetrics(
        index=index,
        variant_name=entry.variant_name,
        id=entry.spec.id,
        style_id=entry.style.id,
        width=entry.spec.width,
        height=entry.spec.height,
        score=entry.verdict.score,
        passed=entry.verdict.passed and errors == 0,
        coverage_pct=coverage_pct,
        color_count=len(used_indices),
        orphan_pixels=orphan_count,
        craft_rules=craft_rules,
        error_count=errors,
        warning_count=warnings,
    )


def _choose_grid_columns(count: int, override: int | None) -> int:
    if override is not None:
        return max(1, min(count, override))
    if count <= 3:
        return max(1, count)
    if count == 4:
        return 2
    if count <= 9:
        return 3
    if count <= 16:
        return 4
    return min(6, math.ceil(math.sqrt(count)))


def _score_color(score: int, errors: int) -> Rgb:
    if errors > 0 or score < 70:
        return _TEXT_ERR
    if score < 85:
        return _TEXT_WARN
    return _TEXT_OK


def _format_card_header(entry: CandidateSheetEntry, metrics: CandidateMetrics) -> str:
    label = (
        entry.variant_name
        if entry.variant_name == entry.spec.id
        else f"{entry.variant_name} ({entry.spec.id})"
    )
    return f"[{metrics.index}] {label}"


def _format_rule_line(metrics: CandidateMetrics) -> str:
    if not metrics.craft_rules:
        return "CRAFT: CLEAN"
    return f"RULES: {', '.join(metrics.craft_rules)}"


def _wrap_text(text: str, max_width: int) -> list[str]:
    if measure_text(text)[0] <= max_width:
        return [text]
    words = text.split(" ")
    lines: list[str] = []
    current = ""
    for word in words:
        trial = word if not current else f"{current} {word}"
        if measure_text(trial)[0] <= max_width or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


@dataclass(frozen=True)
class _CandidateLayout:
    pad: int
    header_h: int
    card_pad: int
    card_gap: int
    slot_gap: int
    cols: int
    rows: int
    zoom: int
    max_w: int
    max_h: int
    zoom_w: int
    zoom_h: int
    preview_row_h: int
    has_strip: bool
    strip_scale: int
    strip_cell_w: int
    strip_cell_h: int
    strip_cols: int
    strip_rows: int
    strip_h: int
    card_w: int
    card_h: int
    canvas_w: int
    canvas_h: int
    title_line: str
    subtitle_line: str


def _compute_candidate_layout(
    entries: Sequence[CandidateSheetEntry],
    metrics_list: Sequence[CandidateMetrics],
    opts: CandidateSheetOptions,
) -> _CandidateLayout:
    pad = 14
    card_pad = 10
    card_gap = 12
    slot_gap = 8
    cols = _choose_grid_columns(len(entries), opts.columns)
    rows = math.ceil(len(entries) / cols)

    max_w = max(e.spec.width for e in entries)
    max_h = max(e.spec.height for e in entries)
    zoom = max(1, opts.scale) if opts.scale is not None else choose_zoom(max_w, max_h)
    zoom_w = max_w * zoom
    zoom_h = max_h * zoom

    one_x_col_w = max(max_w, measure_text("1X L")[0])
    preview_w = one_x_col_w * 2 + slot_gap * 2 + zoom_w
    preview_row_h = max(max_h + 10, zoom_h + 10)

    sample_headers = [_format_card_header(e, m) for e, m in zip(entries, metrics_list, strict=True)]
    sample_badges = [
        (
            f"SCORE:{m.score}/100  COV:{m.coverage_pct:.0f}%  "
            f"COL:{m.color_count}  ORPH:{m.orphan_pixels}"
        )
        for m in metrics_list
    ]
    min_text_w = max(
        *(measure_text(h)[0] + 64 for h in sample_headers),
        *(measure_text(b)[0] for b in sample_badges),
        220,
    )
    inner_w = max(preview_w, min_text_w)
    card_w = inner_w + card_pad * 2

    max_frames = max(len(e.frames) for e in entries)
    has_strip = any(len(e.spec.states) > 1 or e.spec.frames > 1 for e in entries)
    strip_scale = 2 if max(max_w, max_h) <= 24 else 1
    strip_labels = [
        (rf.state if e.spec.frames == 1 else f"{rf.state}:f{rf.frame}")[:8]
        for e in entries
        for rf in e.frames
    ]
    max_strip_lbl_w = max((measure_text(lbl)[0] for lbl in strip_labels), default=24)
    strip_cell_w = max(max_w * strip_scale, max_strip_lbl_w + 6, 32)
    strip_cell_h = max_h * strip_scale + 10
    if has_strip:
        strip_cols = max(1, (inner_w + 4) // (strip_cell_w + 4))
        strip_rows = math.ceil(max_frames / strip_cols)
        strip_h = 12 + strip_rows * (strip_cell_h + 4)
    else:
        strip_cols = 1
        strip_rows = 0
        strip_h = 0

    rule_line_counts = [len(_wrap_text(_format_rule_line(m), inner_w - 8)) for m in metrics_list]
    max_rule_lines = max(rule_line_counts, default=1)
    badge_h = 14 + max_rule_lines * 9 + 6

    # Card vertical budget: header(12) + dims(10) + gap(6) + preview + strip + badge
    card_h = (
        card_pad * 2 + 12 + 10 + 6 + preview_row_h + (8 + strip_h if has_strip else 0) + 8 + badge_h
    )

    best_idx = max(range(len(metrics_list)), key=lambda i: (metrics_list[i].score, -i))
    best_m = metrics_list[best_idx]
    group_label = opts.title or f"CANDIDATES: {opts.group.upper()}"
    title_line = (
        f"{group_label} | {len(entries)} VARIANTS | "
        f"TOP: #{best_m.index} {best_m.variant_name} ({best_m.score}/100)"
    )
    subtitle_line = f"1X DARK/LIGHT | ZOOM {zoom}X | MULTI-STATE/FRAME STRIPS | OFFLINE CRAFT SCORE"

    header_min_w = max(measure_text(title_line)[0], measure_text(subtitle_line)[0]) + pad * 2
    grid_w = cols * card_w + (cols - 1) * card_gap
    grid_h = rows * card_h + (rows - 1) * card_gap
    header_h = 38
    canvas_w = max(grid_w + pad * 2, header_min_w)
    canvas_h = header_h + pad + grid_h + pad

    return _CandidateLayout(
        pad=pad,
        header_h=header_h,
        card_pad=card_pad,
        card_gap=card_gap,
        slot_gap=slot_gap,
        cols=cols,
        rows=rows,
        zoom=zoom,
        max_w=max_w,
        max_h=max_h,
        zoom_w=zoom_w,
        zoom_h=zoom_h,
        preview_row_h=preview_row_h,
        has_strip=has_strip,
        strip_scale=strip_scale,
        strip_cell_w=strip_cell_w,
        strip_cell_h=strip_cell_h,
        strip_cols=strip_cols,
        strip_rows=strip_rows,
        strip_h=strip_h,
        card_w=card_w,
        card_h=card_h,
        canvas_w=canvas_w,
        canvas_h=canvas_h,
        title_line=title_line,
        subtitle_line=subtitle_line,
    )


def _render_candidate_card(
    canvas: NDArray[np.uint8],
    entry: CandidateSheetEntry,
    metrics: CandidateMetrics,
    cx: int,
    cy: int,
    layout: _CandidateLayout,
    variant: str | None,
) -> None:
    fill_rgba_rect(canvas, cx, cy, layout.card_w, layout.card_h, _BORDER_SUBTLE)
    fill_rgba_rect(canvas, cx + 1, cy + 1, layout.card_w - 2, layout.card_h - 2, _BG_CARD)

    ix = cx + layout.card_pad
    iy = cy + layout.card_pad
    inner_w = layout.card_w - layout.card_pad * 2

    header_txt = _format_card_header(entry, metrics)
    score_txt = f"{metrics.score}/100"
    score_w, _ = measure_text(score_txt)
    draw_bitmap_text(canvas, header_txt, ix, iy, _TEXT_LIGHT)
    draw_bitmap_text(
        canvas,
        score_txt,
        ix + inner_w - score_w,
        iy,
        _score_color(metrics.score, metrics.error_count),
    )

    dims_txt = (
        f"{entry.spec.width}x{entry.spec.height}  style:{entry.style.id}  "
        f"states:{len(entry.spec.states)}  frames:{entry.spec.frames}"
    )
    draw_bitmap_text(canvas, dims_txt, ix, iy + 11, _TEXT_MUTED)

    preview_y = iy + 28
    one_x_col_w = max(layout.max_w, measure_text("1X L")[0])
    dark_x = ix
    light_x = ix + one_x_col_w + layout.slot_gap
    zoom_x = light_x + one_x_col_w + layout.slot_gap

    primary = entry.frames[0]
    rgba_1x = surface_to_rgba(primary.surface, entry.style, variant=variant, scale=1)
    rgba_zoom = surface_to_rgba(primary.surface, entry.style, variant=variant, scale=layout.zoom)

    draw_bitmap_text(canvas, "1X D", dark_x, preview_y, _TEXT_MUTED)
    draw_checkerboard(
        canvas,
        dark_x,
        preview_y + 10,
        entry.spec.width,
        entry.spec.height,
        _CHECK_DARK_A,
        _CHECK_DARK_B,
        4,
    )
    composite_rgba(canvas, rgba_1x, dark_x, preview_y + 10)

    draw_bitmap_text(canvas, "1X L", light_x, preview_y, _TEXT_MUTED)
    draw_checkerboard(
        canvas,
        light_x,
        preview_y + 10,
        entry.spec.width,
        entry.spec.height,
        _CHECK_LIGHT_A,
        _CHECK_LIGHT_B,
        4,
    )
    composite_rgba(canvas, rgba_1x, light_x, preview_y + 10)

    draw_bitmap_text(canvas, f"{layout.zoom}X", zoom_x, preview_y, _TEXT_ACCENT)
    draw_checkerboard(
        canvas,
        zoom_x,
        preview_y + 10,
        entry.spec.width * layout.zoom,
        entry.spec.height * layout.zoom,
        _CHECK_DARK_A,
        _CHECK_DARK_B,
        max(4, layout.zoom),
    )
    composite_rgba(canvas, rgba_zoom, zoom_x, preview_y + 10)

    cursor_y = preview_y + layout.preview_row_h + 8
    if layout.has_strip:
        draw_bitmap_text(canvas, "states / frames", ix, cursor_y, _TEXT_MUTED)
        strip_y0 = cursor_y + 11
        sprite_w = entry.spec.width * layout.strip_scale
        sprite_h = entry.spec.height * layout.strip_scale
        for idx, rf in enumerate(entry.frames):
            col = idx % layout.strip_cols
            row = idx // layout.strip_cols
            sx = ix + col * (layout.strip_cell_w + 4)
            sy = strip_y0 + row * (layout.strip_cell_h + 4)
            lbl = (rf.state if entry.spec.frames == 1 else f"{rf.state}:f{rf.frame}")[:8]
            draw_bitmap_text(canvas, lbl, sx, sy, _TEXT_MUTED)
            draw_checkerboard(
                canvas, sx, sy + 9, sprite_w, sprite_h, _CHECK_DARK_A, _CHECK_DARK_B, 4
            )
            rf_rgba = surface_to_rgba(
                rf.surface, entry.style, variant=variant, scale=layout.strip_scale
            )
            composite_rgba(canvas, rf_rgba, sx, sy + 9)
        cursor_y += layout.strip_h + 8

    badge_h = cy + layout.card_h - layout.card_pad - cursor_y
    fill_rgba_rect(canvas, ix, cursor_y, inner_w, badge_h, _BORDER_SUBTLE)
    fill_rgba_rect(canvas, ix + 1, cursor_y + 1, inner_w - 2, badge_h - 2, _BG_BADGE)

    badge_line = (
        f"SCORE:{metrics.score}/100  COV:{metrics.coverage_pct:.0f}%  "
        f"COL:{metrics.color_count}  ORPH:{metrics.orphan_pixels}"
    )
    draw_bitmap_text(canvas, badge_line, ix + 5, cursor_y + 5, _TEXT_LIGHT)

    rule_lines = _wrap_text(_format_rule_line(metrics), inner_w - 10)
    rule_color = (
        _TEXT_OK
        if not metrics.craft_rules
        else (_TEXT_ERR if metrics.error_count > 0 else _TEXT_WARN)
    )
    for line_idx, line in enumerate(rule_lines):
        draw_bitmap_text(canvas, line, ix + 5, cursor_y + 15 + line_idx * 9, rule_color)


def generate_candidate_sheet(
    entries: Sequence[CandidateSheetEntry],
    options: CandidateSheetOptions | None = None,
) -> CandidateSheetResult:
    """Render a numbered comparative `.candidates.contact.png` across candidate variants."""
    if not entries:
        msg = "Cannot generate candidate contact sheet from zero entries"
        raise ValueError(msg)

    opts = options or CandidateSheetOptions()
    metrics_list = tuple(
        compute_candidate_metrics(entry, index=idx + 1) for idx, entry in enumerate(entries)
    )
    layout = _compute_candidate_layout(entries, metrics_list, opts)

    canvas = np.empty((layout.canvas_h, layout.canvas_w, 4), dtype=np.uint8)
    canvas[:, :] = (*_BG_MAIN, 255)
    fill_rgba_rect(canvas, 0, 0, layout.canvas_w, layout.header_h, _BG_HEADER)
    fill_rgba_rect(canvas, 0, layout.header_h - 1, layout.canvas_w, 1, _BORDER_SUBTLE)
    draw_bitmap_text(canvas, layout.title_line, layout.pad, 10, _TEXT_LIGHT)
    draw_bitmap_text(canvas, layout.subtitle_line, layout.pad, 22, _TEXT_MUTED)

    grid_y = layout.header_h + layout.pad
    for idx, (entry, metrics) in enumerate(zip(entries, metrics_list, strict=True)):
        row = idx // layout.cols
        col = idx % layout.cols
        cx = layout.pad + col * (layout.card_w + layout.card_gap)
        cy = grid_y + row * (layout.card_h + layout.card_gap)
        _render_candidate_card(canvas, entry, metrics, cx, cy, layout, opts.variant)

    return CandidateSheetResult(
        width=layout.canvas_w,
        height=layout.canvas_h,
        rgba=canvas,
        png=rgba_to_png(canvas),
        candidates=metrics_list,
    )
