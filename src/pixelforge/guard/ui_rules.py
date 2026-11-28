"""Deterministic UI quality guards for contrast, 9-slice integrity, and cursor hotspots."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

import numpy as np

from pixelforge.core.prefabs.ui.palette import UiPalette
from pixelforge.core.types import TRANSPARENT_INDEX, AssetSpec, StylePack, hex_luminance
from pixelforge.export.bundle import AssetModule, RenderedFrame
from pixelforge.guard.types import GuardSeverity, GuardViolation

UI_RULE_NAMES: Final[frozenset[str]] = frozenset(
    {
        "ui-contrast",
        "ui-nine-slice",
        "ui-cursor-hotspot",
    }
)

# INVARIANT: Minimum 0..255 sRGB luminance delta matching UiPalette.from_style() text selection.
MIN_UI_CONTRAST_LUMINANCE: Final[float] = 40.0


def _is_ui_asset(spec: AssetSpec, frames: Sequence[RenderedFrame]) -> bool:
    if spec.nine_slice is not None or spec.font is not None:
        return True
    for frame in frames:
        if any(a.kind == "ui_hotspot" or a.name == "hotspot" for a in frame.anchors):
            return True
        if any(hb.kind is not None and hb.kind.startswith("ui_") for hb in frame.hitboxes):
            return True
    return False


def _check_ui_contrast(
    spec: AssetSpec,
    frames: Sequence[RenderedFrame],
    style: StylePack,
    *,
    file_path: str,
) -> list[GuardViolation]:
    by_index = {entry.index: entry for entry in style.palette}
    pal = UiPalette.from_style(style)
    text_entry = by_index[pal.text]
    bg_entry = by_index[pal.bg]
    text_lum = hex_luminance(text_entry.hex)
    bg_lum = hex_luminance(bg_entry.hex)
    contrast = abs(text_lum - bg_lum)

    violations: list[GuardViolation] = []
    if contrast < MIN_UI_CONTRAST_LUMINANCE:
        violations.append(
            GuardViolation(
                file=file_path,
                line=1,
                col=0,
                rule="ui-contrast",
                detail=(
                    f"UI text/surface luminance contrast {contrast:.1f} < "
                    f"{MIN_UI_CONTRAST_LUMINANCE:.1f} between {text_entry.name!r} and "
                    f"{bg_entry.name!r} in style {style.id!r}"
                ),
            )
        )

    if spec.font is not None:
        for frame in frames:
            fg_pixels = frame.surface.data[frame.surface.data != TRANSPARENT_INDEX]
            if fg_pixels.size == 0:
                continue
            counts = np.bincount(fg_pixels.astype(np.int64), minlength=256)
            fg_idx = int(np.argmax(counts))
            if fg_idx == pal.text or fg_idx not in by_index:
                continue
            fg_entry = by_index[fg_idx]
            fg_contrast = abs(hex_luminance(fg_entry.hex) - bg_lum)
            if fg_contrast < MIN_UI_CONTRAST_LUMINANCE:
                violations.append(
                    GuardViolation(
                        file=file_path,
                        line=1,
                        col=0,
                        rule="ui-contrast",
                        detail=(
                            f"Font glyph color {fg_entry.name!r} has low contrast "
                            f"({fg_contrast:.1f} < {MIN_UI_CONTRAST_LUMINANCE:.1f}) against "
                            f"surface {bg_entry.name!r} in ({frame.state!r}, frame={frame.frame})"
                        ),
                    )
                )
    return violations


def _check_nine_slice_integrity(
    spec: AssetSpec,
    frames: Sequence[RenderedFrame],
    style: StylePack,
    *,
    file_path: str,
) -> list[GuardViolation]:
    ns = spec.nine_slice
    if ns is None:
        return []

    core_w = spec.width - ns.left - ns.right
    core_h = spec.height - ns.top - ns.bottom
    if core_w < 1 or core_h < 1:
        return [
            GuardViolation(
                file=file_path,
                line=1,
                col=0,
                rule="ui-nine-slice",
                detail=(
                    f"9-slice margins (left={ns.left}, right={ns.right}, top={ns.top}, "
                    f"bottom={ns.bottom}) leave non-positive stretchable core {core_w}x{core_h} "
                    f"on {spec.width}x{spec.height} canvas"
                ),
            )
        ]

    x0, x1 = ns.left, spec.width - ns.right
    y0, y1 = ns.top, spec.height - ns.bottom
    violations: list[GuardViolation] = []
    outline_span_frames: list[str] = []

    for frame in frames:
        label = f"({frame.state!r}, frame={frame.frame})"
        core = frame.surface.data[y0:y1, x0:x1]
        if bool(np.all(core == TRANSPARENT_INDEX)):
            violations.append(
                GuardViolation(
                    file=file_path,
                    line=1,
                    col=0,
                    rule="ui-nine-slice",
                    detail=(
                        f"9-slice stretchable core ({x0},{y0})..({x1},{y1}) is completely "
                        f"transparent in {label}"
                    ),
                )
            )
            continue

        # INVARIANT: Transparent pixels inside the stretchable core indicate chamfered corners
        # or outer canvas padding were sliced into the stretchable center.
        if bool(np.any(core == TRANSPARENT_INDEX)):
            violations.append(
                GuardViolation(
                    file=file_path,
                    line=1,
                    col=0,
                    rule="ui-nine-slice",
                    detail=(
                        f"9-slice stretchable core ({x0},{y0})..({x1},{y1}) contains transparent "
                        f"pixels (sliced chamfer/outer padding) in {label}"
                    ),
                )
            )
            continue

        outline_mask = core == style.outline_index
        is_uniform_core = int(np.unique(core).size) <= 1
        if not is_uniform_core:
            has_h_outline = bool(np.any(np.all(outline_mask, axis=1)))
            has_boundary_v_outline = bool(np.all(outline_mask[:, 0]) or np.all(outline_mask[:, -1]))
            if has_h_outline or has_boundary_v_outline:
                outline_span_frames.append(label)

    if outline_span_frames:
        all_bad = len(outline_span_frames) == len(frames)
        severity: GuardSeverity = "error" if all_bad else "warning"
        sample = ", ".join(outline_span_frames[:3])
        suffix = "..." if len(outline_span_frames) > 3 else ""
        violations.append(
            GuardViolation(
                file=file_path,
                line=1,
                col=0,
                rule="ui-nine-slice",
                detail=(
                    f"9-slice stretchable core ({x0},{y0})..({x1},{y1}) slices across an "
                    f"outline/title-bar span in {sample}{suffix}"
                ),
                severity=severity,
            )
        )
    return violations


def _has_opaque_neighbor(frame: RenderedFrame, x: int, y: int) -> bool:
    data = frame.surface.data
    h, w = data.shape
    y0, y1 = max(0, y - 1), min(h, y + 2)
    x0, x1 = max(0, x - 1), min(w, x + 2)
    return bool(np.any(data[y0:y1, x0:x1] != TRANSPARENT_INDEX))


def _check_cursor_hotspot(
    spec: AssetSpec,
    frames: Sequence[RenderedFrame],
    *,
    file_path: str,
) -> list[GuardViolation]:
    violations: list[GuardViolation] = []
    for frame in frames:
        label = f"({frame.state!r}, frame={frame.frame})"
        hotspots = [a for a in frame.anchors if a.kind == "ui_hotspot" or a.name == "hotspot"]
        if not hotspots:
            continue
        ys, xs = np.nonzero(frame.surface.data != TRANSPARENT_INDEX)
        has_opaque = xs.size > 0
        min_x = int(xs.min()) if has_opaque else 0
        max_x = int(xs.max()) if has_opaque else -1
        min_y = int(ys.min()) if has_opaque else 0
        max_y = int(ys.max()) if has_opaque else -1

        for anchor in hotspots:
            if not (0 <= anchor.x < spec.width and 0 <= anchor.y < spec.height):
                violations.append(
                    GuardViolation(
                        file=file_path,
                        line=1,
                        col=0,
                        rule="ui-cursor-hotspot",
                        detail=(
                            f"Cursor hotspot {anchor.name!r} ({anchor.x}, {anchor.y}) out of "
                            f"pixel bounds [0..{spec.width - 1}]x[0..{spec.height - 1}] in {label}"
                        ),
                    )
                )
                continue
            if has_opaque and not (min_x <= anchor.x <= max_x and min_y <= anchor.y <= max_y):
                violations.append(
                    GuardViolation(
                        file=file_path,
                        line=1,
                        col=0,
                        rule="ui-cursor-hotspot",
                        detail=(
                            f"Cursor hotspot {anchor.name!r} ({anchor.x}, {anchor.y}) outside "
                            f"opaque cursor bounds [{min_x}..{max_x}]x[{min_y}..{max_y}] in {label}"
                        ),
                    )
                )
                continue
            if has_opaque and not _has_opaque_neighbor(frame, anchor.x, anchor.y):
                violations.append(
                    GuardViolation(
                        file=file_path,
                        line=1,
                        col=0,
                        rule="ui-cursor-hotspot",
                        detail=(
                            f"Cursor hotspot {anchor.name!r} ({anchor.x}, {anchor.y}) has no "
                            f"adjacent opaque cursor pixel in {label}"
                        ),
                        severity="warning",
                    )
                )
    return violations


def check_asset_ui(
    asset: AssetModule,
    frames: Sequence[RenderedFrame],
    style: StylePack,
    *,
    file_path: str = "<asset>",
) -> list[GuardViolation]:
    """Run deterministic UI quality guards (contrast, 9-slice margins, cursor hotspots)."""
    spec = asset.SPEC
    if not _is_ui_asset(spec, frames):
        return []

    violations: list[GuardViolation] = []
    violations.extend(_check_ui_contrast(spec, frames, style, file_path=file_path))
    violations.extend(_check_nine_slice_integrity(spec, frames, style, file_path=file_path))
    violations.extend(_check_cursor_hotspot(spec, frames, file_path=file_path))
    return violations
