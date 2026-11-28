"""Deterministic HUD/screen viewport composition engine for `.ui.py` modules."""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
from numpy.typing import NDArray

from pixelforge.core.builder import Asset
from pixelforge.core.font import draw_indexed_text, measure_bitmap_text
from pixelforge.core.palette import PaletteLookup, PaletteLookupError
from pixelforge.core.prefabs.ui.palette import UiPalette
from pixelforge.core.surface import IndexedSurface
from pixelforge.core.types import (
    TRANSPARENT_INDEX,
    NineSliceMargins,
    StylePack,
    hex_luminance,
)
from pixelforge.export.bundle import AssetModule
from pixelforge.export.scene import (
    LoadedScene,
    SceneCompositionError,
    compose_scene_results,
)
from pixelforge.export.ui_hud_models import (
    HudCompositionResult,
    UiAnchor,
    UiElementPlacement,
    UiElementSpec,
    UiHudCompositionError,
    UiScreenSpec,
)
from pixelforge.guard.ui_rules import MIN_UI_CONTRAST_LUMINANCE


def blit_nine_slice(
    src: IndexedSurface,
    margins: NineSliceMargins,
    target_w: int,
    target_h: int,
) -> IndexedSurface:
    """Resize a 9-slice `IndexedSurface` to `(target_w, target_h)` using integer tiling."""
    sw, sh = src.width, src.height
    core_sw = sw - margins.left - margins.right
    core_sh = sh - margins.top - margins.bottom
    if core_sw < 1 or core_sh < 1:
        msg = (
            f"9-slice margins ({margins.left}, {margins.right}, {margins.top}, {margins.bottom}) "
            f"leave non-positive source core {core_sw}x{core_sh} on {sw}x{sh}"
        )
        raise UiHudCompositionError(msg)

    min_w = margins.left + margins.right
    min_h = margins.top + margins.bottom
    if target_w < min_w or target_h < min_h:
        msg = (
            f"Target 9-slice size {target_w}x{target_h} is smaller than "
            f"minimum margin box {min_w}x{min_h}"
        )
        raise UiHudCompositionError(msg)

    sx_idx = np.empty(target_w, dtype=np.intp)
    if margins.left > 0:
        sx_idx[: margins.left] = np.arange(margins.left, dtype=np.intp)
    if margins.right > 0:
        sx_idx[target_w - margins.right :] = np.arange(sw - margins.right, sw, dtype=np.intp)
    mid_w = target_w - margins.left - margins.right
    if mid_w > 0:
        sx_idx[margins.left : target_w - margins.right] = margins.left + (
            np.arange(mid_w, dtype=np.intp) % core_sw
        )

    sy_idx = np.empty(target_h, dtype=np.intp)
    if margins.top > 0:
        sy_idx[: margins.top] = np.arange(margins.top, dtype=np.intp)
    if margins.bottom > 0:
        sy_idx[target_h - margins.bottom :] = np.arange(sh - margins.bottom, sh, dtype=np.intp)
    mid_h = target_h - margins.top - margins.bottom
    if mid_h > 0:
        sy_idx[margins.top : target_h - margins.bottom] = margins.top + (
            np.arange(mid_h, dtype=np.intp) % core_sh
        )

    # INVARIANT: Integer index mapping preserves 1px corners/borders without mixels.
    return IndexedSurface(target_w, target_h, src.data[np.ix_(sy_idx, sx_idx)])


def resolve_hud_style(
    ui_spec: UiScreenSpec,
    *,
    backdrop_id: str | None,
    assets_by_id: Mapping[str, AssetModule],
    scenes_by_id: Mapping[str, LoadedScene],
    styles: Mapping[str, StylePack],
) -> StylePack:
    """Resolve the active `StylePack` for a `.ui.py` screen."""
    style_id = ui_spec.style_id
    if style_id is None and backdrop_id is not None:
        if backdrop_id in scenes_by_id:
            scene_spec = scenes_by_id[backdrop_id].SCENE
            parent = assets_by_id.get(scene_spec.parent_id)
            style_id = scene_spec.style_id or (parent.SPEC.style_id if parent is not None else None)
        elif backdrop_id in assets_by_id:
            style_id = assets_by_id[backdrop_id].SPEC.style_id

    if style_id is None:
        msg = f"UI screen {ui_spec.id!r} must declare `style_id` or a valid `backdrop_scene_id`"
        raise UiHudCompositionError(msg)

    style = styles.get(style_id)
    if style is None:
        msg = f"Style {style_id!r} for UI screen {ui_spec.id!r} not found in styles/"
        raise UiHudCompositionError(msg)
    return style


def _render_backdrop_surface(
    backdrop_id: str,
    *,
    state: str | None,
    frame: int,
    assets_by_id: Mapping[str, AssetModule],
    scenes_by_id: Mapping[str, LoadedScene],
    style: StylePack,
    variant: str | None,
) -> IndexedSurface:
    if backdrop_id in scenes_by_id:
        scene_spec = scenes_by_id[backdrop_id].SCENE
        parent = assets_by_id.get(scene_spec.parent_id)
        if parent is None:
            msg = f"Backdrop scene {backdrop_id!r} parent {scene_spec.parent_id!r} not found"
            raise UiHudCompositionError(msg)
        try:
            _, results, _ = compose_scene_results(
                scene_spec,
                parent,
                assets_by_id,
                style,
                variant=variant,
            )
        except SceneCompositionError as exc:
            msg = f"Failed to compose backdrop scene {backdrop_id!r}: {exc}"
            raise UiHudCompositionError(msg) from exc

        for res in results:
            if (state is None or res.parent_state == state) and res.parent_frame == frame:
                return res.surface
        return results[0].surface

    asset = assets_by_id.get(backdrop_id)
    if asset is None:
        msg = f"Backdrop scene or asset {backdrop_id!r} not found under assets/"
        raise UiHudCompositionError(msg)

    target_state = state if state is not None else asset.SPEC.states[0]
    if target_state not in asset.SPEC.states:
        msg = f"Backdrop asset {backdrop_id!r} has no state {target_state!r}"
        raise UiHudCompositionError(msg)
    if frame < 0 or frame >= asset.SPEC.frames:
        msg = f"Backdrop asset {backdrop_id!r} frame {frame} out of range"
        raise UiHudCompositionError(msg)

    builder = Asset(asset.SPEC, style, state=target_state, frame=frame, variant=variant)
    asset.render(builder)
    return builder.root_surface


def _resolve_anchor_xy(
    anchor: UiAnchor,
    x: int,
    y: int,
    elem_w: int,
    elem_h: int,
    vw: int,
    vh: int,
) -> tuple[int, int]:
    if anchor.endswith("left"):
        ax = 0
    elif anchor.endswith("center") or anchor == "center":
        ax = (vw - elem_w) // 2
    else:
        ax = vw - elem_w

    if anchor.startswith("top"):
        ay = 0
    elif anchor.startswith("center"):
        ay = (vh - elem_h) // 2
    else:
        ay = vh - elem_h

    return (ax + x, ay + y)


def _render_element_asset(
    elem: UiElementSpec,
    asset: AssetModule,
    style: StylePack,
    *,
    variant: str | None,
) -> IndexedSurface:
    spec = asset.SPEC
    target_state = elem.state if elem.state is not None else spec.states[0]
    if target_state not in spec.states:
        available = ", ".join(spec.states)
        msg = f"UI element asset {spec.id!r} has no state {target_state!r} (available: {available})"
        raise UiHudCompositionError(msg)
    if elem.frame < 0 or elem.frame >= spec.frames:
        msg = f"UI element asset {spec.id!r} frame {elem.frame} out of range [0..{spec.frames - 1}]"
        raise UiHudCompositionError(msg)

    builder = Asset(spec, style, state=target_state, frame=elem.frame, variant=variant)
    asset.render(builder)
    surf = builder.root_surface

    target_w = elem.width if elem.width is not None else surf.width
    target_h = elem.height if elem.height is not None else surf.height
    if target_w == surf.width and target_h == surf.height:
        return surf

    if spec.nine_slice is not None:
        return blit_nine_slice(surf, spec.nine_slice, target_w, target_h)

    resized = IndexedSurface(target_w, target_h)
    resized.blit_layer(surf, 0, 0)
    return resized


def _measure_element_text(elem: UiElementSpec) -> tuple[int, int]:
    if elem.text is None:
        return (0, 0)
    return measure_bitmap_text(
        elem.text,
        font=elem.font,
        proportional=elem.proportional,
        tabular_digits=elem.tabular_digits,
    )


def _sample_dominant_bg_luminance(
    surface: IndexedSurface,
    x: int,
    y: int,
    w: int,
    h: int,
    *,
    hex_by_index: Mapping[int, str],
    fallback_hex: str,
) -> float:
    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(surface.width, x + max(1, w))
    y1 = min(surface.height, y + max(1, h))
    if x0 >= x1 or y0 >= y1:
        return hex_luminance(fallback_hex)

    region = surface.data[y0:y1, x0:x1]
    opaque = region[region != TRANSPARENT_INDEX]
    if opaque.size == 0:
        return hex_luminance(fallback_hex)

    counts = np.bincount(opaque.astype(np.int64), minlength=256)
    bg_idx = int(np.argmax(counts))
    bg_hex = hex_by_index.get(bg_idx, fallback_hex)
    return hex_luminance(bg_hex)


def _compute_text_position(
    elem: UiElementSpec,
    dest_x: int,
    dest_y: int,
    elem_w: int,
    elem_h: int,
    text_w: int,
    text_h: int,
) -> tuple[int, int]:
    if elem.asset_id is None:
        return (dest_x + elem.text_offset_x, dest_y + elem.text_offset_y)

    if elem.text_align == "center":
        tx = dest_x + (elem_w - text_w) // 2 + elem.text_offset_x
    elif elem.text_align == "right":
        tx = dest_x + elem_w - text_w + elem.text_offset_x
    else:
        tx = dest_x + elem.text_offset_x
    ty = dest_y + (elem_h - text_h) // 2 + elem.text_offset_y
    return (tx, ty)


def _compute_element_bounds_and_mask(
    elem_surface: IndexedSurface,
    dest_x: int,
    dest_y: int,
    vw: int,
    vh: int,
) -> tuple[bool, int, int, NDArray[np.bool_]]:
    opaque_mask = elem_surface.data != TRANSPARENT_INDEX
    opaque_pixels = int(np.count_nonzero(opaque_mask))
    clipped_pixels = 0
    viewport_mask = np.zeros((vh, vw), dtype=np.bool_)

    ys, xs = np.nonzero(opaque_mask)
    if ys.size > 0:
        gx = xs + dest_x
        gy = ys + dest_y
        in_x = (gx >= 0) & (gx < vw)
        in_y = (gy >= 0) & (gy < vh)
        inside = in_x & in_y
        clipped_pixels = int(ys.size - np.count_nonzero(inside))
        viewport_mask[gy[inside], gx[inside]] = True

    in_bounds = (
        clipped_pixels == 0
        and dest_x >= 0
        and dest_y >= 0
        and dest_x + elem_surface.width <= vw
        and dest_y + elem_surface.height <= vh
    )
    return (in_bounds, clipped_pixels, opaque_pixels, viewport_mask)


def compose_hud(
    ui_spec: UiScreenSpec,
    assets_by_id: Mapping[str, AssetModule],
    scenes_by_id: Mapping[str, LoadedScene],
    styles: Mapping[str, StylePack],
    *,
    viewport_override: tuple[int, int] | None = None,
    backdrop_override: str | None = None,
    variant: str | None = None,
    strict_bounds: bool = False,
) -> HudCompositionResult:
    """Compose a declarative `.ui.py` HUD/modal screen over a target viewport or scene backdrop."""
    vw, vh = (
        viewport_override
        if viewport_override is not None
        else (ui_spec.viewport_width, ui_spec.viewport_height)
    )
    if vw < 16 or vh < 16:
        msg = f"Viewport dimensions must be >= 16x16, got {vw}x{vh}"
        raise UiHudCompositionError(msg)

    backdrop_id = backdrop_override if backdrop_override is not None else ui_spec.backdrop_scene_id
    active_variant = variant if variant is not None else ui_spec.variant
    style = resolve_hud_style(
        ui_spec,
        backdrop_id=backdrop_id,
        assets_by_id=assets_by_id,
        scenes_by_id=scenes_by_id,
        styles=styles,
    )

    palette_lookup = PaletteLookup(style)
    canvas = IndexedSurface(vw, vh)
    if ui_spec.backdrop_color_token is not None:
        try:
            bg_idx = palette_lookup[ui_spec.backdrop_color_token]
        except PaletteLookupError as exc:
            msg = f"Unknown backdrop_color_token {ui_spec.backdrop_color_token!r} in {style.id!r}"
            raise UiHudCompositionError(msg) from exc
        canvas.clear(bg_idx)

    if backdrop_id is not None:
        backdrop_surf = _render_backdrop_surface(
            backdrop_id,
            state=ui_spec.backdrop_state,
            frame=ui_spec.backdrop_frame,
            assets_by_id=assets_by_id,
            scenes_by_id=scenes_by_id,
            style=style,
            variant=active_variant,
        )
        bx = (vw - backdrop_surf.width) // 2
        by = (vh - backdrop_surf.height) // 2
        canvas.blit_layer(backdrop_surf, bx, by)

    ui_pal = UiPalette.from_style(style)
    hex_by_index = {entry.index: entry.hex for entry in style.palette}
    if active_variant and active_variant in style.variants:
        name_to_idx = {entry.name: entry.index for entry in style.palette}
        for tok, hex_val in style.variants[active_variant].items():
            if tok in name_to_idx:
                hex_by_index[name_to_idx[tok]] = hex_val
    fallback_bg_hex = hex_by_index[ui_pal.bg]

    ordered_elements = sorted(
        [(idx, elem) for idx, elem in enumerate(ui_spec.elements) if elem.visible],
        key=lambda item: (item[1].z_index, item[0]),
    )

    hud_mask = np.zeros((vh, vw), dtype=np.bool_)
    rendered_masks: list[tuple[str, NDArray[np.bool_]]] = []
    placements: list[UiElementPlacement] = []
    warnings: list[str] = []

    for orig_idx, elem in ordered_elements:
        elem_id = elem.id or elem.asset_id or f"text_{orig_idx}"
        asset_surf: IndexedSurface | None = None
        if elem.asset_id is not None:
            asset = assets_by_id.get(elem.asset_id)
            if asset is None:
                msg = f"UI element {elem_id!r} references missing asset {elem.asset_id!r}"
                raise UiHudCompositionError(msg)
            asset_surf = _render_element_asset(elem, asset, style, variant=active_variant)

        text_w, text_h = _measure_element_text(elem)
        if asset_surf is not None:
            elem_w, elem_h = asset_surf.width, asset_surf.height
        else:
            elem_w = elem.width if elem.width is not None else max(1, text_w)
            elem_h = elem.height if elem.height is not None else max(1, text_h)

        dest_x, dest_y = _resolve_anchor_xy(elem.anchor, elem.x, elem.y, elem_w, elem_h, vw, vh)

        elem_local = IndexedSurface(elem_w, elem_h)
        if asset_surf is not None:
            elem_local.blit_layer(asset_surf, 0, 0)
            canvas.blit_layer(asset_surf, dest_x, dest_y)

        text_contrast: float | None = None
        low_contrast = False
        if elem.text is not None:
            fg_idx: int
            if elem.text_color is not None:
                try:
                    fg_idx = palette_lookup[elem.text_color]
                except PaletteLookupError as exc:
                    msg = f"Unknown text_color {elem.text_color!r} in {style.id!r}"
                    raise UiHudCompositionError(msg) from exc
            else:
                fg_idx = ui_pal.text

            outline_idx: int | None = None
            if elem.text_outline:
                if elem.text_outline_color is not None:
                    try:
                        outline_idx = palette_lookup[elem.text_outline_color]
                    except PaletteLookupError as exc:
                        msg = (
                            f"Unknown text_outline_color {elem.text_outline_color!r} "
                            f"in {style.id!r}"
                        )
                        raise UiHudCompositionError(msg) from exc
                else:
                    outline_idx = ui_pal.border_outer

            tx, ty = _compute_text_position(elem, dest_x, dest_y, elem_w, elem_h, text_w, text_h)
            bg_lum = _sample_dominant_bg_luminance(
                canvas,
                tx,
                ty,
                text_w,
                text_h,
                hex_by_index=hex_by_index,
                fallback_hex=fallback_bg_hex,
            )
            fg_lum = hex_luminance(hex_by_index[fg_idx])
            text_contrast = round(abs(fg_lum - bg_lum), 2)
            low_contrast = text_contrast < MIN_UI_CONTRAST_LUMINANCE
            if low_contrast:
                warnings.append(
                    f"Element {elem_id!r} text contrast {text_contrast:.1f} < "
                    f"{MIN_UI_CONTRAST_LUMINANCE:.1f}"
                )

            draw_indexed_text(
                canvas,
                elem.text,
                tx,
                ty,
                fg_idx,
                font=elem.font,
                outline=outline_idx,
                proportional=elem.proportional,
                tabular_digits=elem.tabular_digits,
            )
            draw_indexed_text(
                elem_local,
                elem.text,
                tx - dest_x,
                ty - dest_y,
                fg_idx,
                font=elem.font,
                outline=outline_idx,
                proportional=elem.proportional,
                tabular_digits=elem.tabular_digits,
            )

        in_bounds, clipped_pixels, opaque_pixels, elem_vp_mask = _compute_element_bounds_and_mask(
            elem_local, dest_x, dest_y, vw, vh
        )
        if not in_bounds:
            msg = (
                f"UI element {elem_id!r} clips viewport {vw}x{vh} at "
                f"({dest_x}, {dest_y}) size {elem_w}x{elem_h} ({clipped_pixels}px clipped)"
            )
            if strict_bounds:
                raise UiHudCompositionError(msg)
            warnings.append(msg)

        overlaps: list[str] = []
        for prev_id, prev_mask in rendered_masks:
            if np.any(prev_mask & elem_vp_mask):
                overlaps.append(prev_id)
        if overlaps:
            warnings.append(f"UI element {elem_id!r} overlaps {', '.join(overlaps)}")

        hud_mask |= elem_vp_mask
        rendered_masks.append((elem_id, elem_vp_mask))
        placements.append(
            UiElementPlacement(
                element_id=elem_id,
                asset_id=elem.asset_id,
                role=elem.role,
                anchor=elem.anchor,
                z_index=elem.z_index,
                dest_x=dest_x,
                dest_y=dest_y,
                width=elem_w,
                height=elem_h,
                in_bounds=in_bounds,
                clipped_pixels=clipped_pixels,
                opaque_pixels=opaque_pixels,
                overlaps=tuple(overlaps),
                text=elem.text,
                text_contrast=text_contrast,
                low_contrast=low_contrast,
            )
        )

    hud_opaque_pixels = int(np.count_nonzero(hud_mask))
    viewport_pixels = vw * vh
    hud_coverage_ratio = round(hud_opaque_pixels / viewport_pixels, 4)

    return HudCompositionResult(
        ui_id=ui_spec.id,
        style_id=style.id,
        viewport_width=vw,
        viewport_height=vh,
        backdrop_scene_id=backdrop_id,
        surface=canvas,
        hud_mask=hud_mask,
        hud_opaque_pixels=hud_opaque_pixels,
        viewport_pixels=viewport_pixels,
        hud_coverage_ratio=hud_coverage_ratio,
        placements=tuple(placements),
        out_of_bounds_count=sum(1 for p in placements if not p.in_bounds),
        overlap_count=sum(1 for p in placements if p.overlaps),
        low_contrast_count=sum(1 for p in placements if p.low_contrast),
        warnings=tuple(warnings),
    )


__all__ = [
    "blit_nine_slice",
    "compose_hud",
    "resolve_hud_style",
]
