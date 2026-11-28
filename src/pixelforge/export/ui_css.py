"""Pixel UI Design-System CSS exporter (`--ui-css`: `theme.generated.css`)."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import fields
from pathlib import Path

from pixelforge.core.prefabs.ui.palette import UiPalette
from pixelforge.core.types import AnchorPoint, HitboxRect, NineSliceMargins, StylePack
from pixelforge.export.bundle import ExportBundleResult, ExportedAssetManifestEntry

_DEFAULT_NINE_SLICE_STATES: tuple[str, ...] = ("default", "normal", "empty", "neutral")
_CURSOR_FALLBACKS: dict[str, str] = {
    "pointer": "default",
    "hand": "pointer",
    "crosshair": "crosshair",
    "resize_h": "ew-resize",
    "resize_v": "ns-resize",
    "text": "text",
}


def _css_ident(name: str) -> str:
    return name.strip().lower().replace("_", "-")


def _atomic_write_text(target_path: Path, content: str) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=target_path.parent,
        prefix=f".{target_path.name}.",
        suffix=".tmp",
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
        os.replace(tmp_path, target_path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def _append_root_palette_section(lines: list[str], style: StylePack, scale: int) -> None:
    # INVARIANT: `--pf-scale` is strictly a positive integer so DOM chrome and 9-slice
    # borders stay locked to integer pixel multiples of the canvas.
    safe_scale = max(1, int(scale))
    sorted_palette = sorted(style.palette, key=lambda entry: entry.index)
    name_by_index = {entry.index: entry.name for entry in sorted_palette}

    lines.extend(
        [
            ":root {",
            f'  --pf-style-id: "{style.id}";',
            f"  --pf-scale: {safe_scale};",
            "",
            "  /* StylePack palette tokens */",
        ]
    )
    for entry in sorted_palette:
        lines.append(f"  --pf-{_css_ident(entry.name)}: {entry.hex};")

    if style.aliases:
        lines.extend(["", "  /* Semantic palette aliases */"])
        for alias_name, target_token in sorted(style.aliases.items()):
            lines.append(f"  --pf-{_css_ident(alias_name)}: var(--pf-{_css_ident(target_token)});")

    ui_pal = UiPalette.from_style(style)
    lines.extend(["", "  /* Derived UI semantic tokens */"])
    for ui_field in fields(UiPalette):
        idx = int(getattr(ui_pal, ui_field.name))
        token_name = name_by_index[idx]
        lines.append(f"  --pf-ui-{_css_ident(ui_field.name)}: var(--pf-{_css_ident(token_name)});")
    lines.append("}")


def _append_variant_overrides(lines: list[str], style: StylePack) -> None:
    for variant_name, overrides in sorted(style.variants.items()):
        if not overrides:
            continue
        lines.extend(["", f'[data-pf-variant="{variant_name}"] {{'])
        for token_name, hex_val in sorted(overrides.items()):
            lines.append(f"  --pf-{_css_ident(token_name)}: {hex_val};")
        lines.append("}")


def _resolve_default_state(states: Sequence[str], state_files: Mapping[str, str]) -> str:
    for candidate in _DEFAULT_NINE_SLICE_STATES:
        if candidate in state_files:
            return candidate
    for state in states:
        if state in state_files:
            return state
    return next(iter(state_files))


def _resolve_content_padding(
    manifest: ExportedAssetManifestEntry,
    ns: NineSliceMargins,
) -> tuple[int, int, int, int]:
    content_hb: HitboxRect | None = next(
        (hb for hb in manifest.hitboxes if hb.name == "content"),
        None,
    )
    if content_hb is not None:
        left = max(0, content_hb.x)
        top = max(0, content_hb.y)
        right = max(0, manifest.width - (content_hb.x + content_hb.w))
        bottom = max(0, manifest.height - (content_hb.y + content_hb.h))
        return (top, right, bottom, left)

    return (ns.top, ns.right, ns.bottom, ns.left)


def _sprite_url(base_url: str, filename: str) -> str:
    clean_base = base_url.rstrip("/")
    return f"{clean_base}/{filename}" if clean_base else filename


def _append_nine_slice_classes(
    lines: list[str],
    manifests: Sequence[ExportedAssetManifestEntry],
    *,
    scale: int,
    sprites_base_url: str,
) -> None:
    ns_entries = [m for m in manifests if m.nineSlice is not None and m.files.states]
    if not ns_entries:
        return

    safe_scale = max(1, int(scale))
    lines.extend(["", "/* 9-slice border-image utilities */"])
    for manifest in ns_entries:
        ns = manifest.nineSlice
        if ns is None:
            continue
        slug = _css_ident(manifest.id)
        cls = f".pf-9slice-{slug}"
        state_files = manifest.files.states
        default_state = _resolve_default_state(manifest.states, state_files)
        pad_top, pad_right, pad_bottom, pad_left = _resolve_content_padding(manifest, ns)
        default_url = _sprite_url(sprites_base_url, state_files[default_state])

        # INVARIANT: `border-image-slice` uses intrinsic PNG pixels (`1x * scale`), while
        # `border-image-width` and `padding` scale by `var(--pf-scale)` for integer-grid alignment.
        lines.extend(
            [
                f"{cls} {{",
                "  box-sizing: border-box;",
                "  border-style: solid;",
                "  border-color: transparent;",
                f'  border-image-source: url("{default_url}");',
                (
                    f"  border-image-slice: {ns.top * safe_scale} {ns.right * safe_scale} "
                    f"{ns.bottom * safe_scale} {ns.left * safe_scale} fill;"
                ),
                (
                    f"  border-image-width: calc({ns.top}px * var(--pf-scale)) "
                    f"calc({ns.right}px * var(--pf-scale)) "
                    f"calc({ns.bottom}px * var(--pf-scale)) "
                    f"calc({ns.left}px * var(--pf-scale));"
                ),
                "  border-image-repeat: stretch;",
                "  image-rendering: pixelated;",
                (
                    f"  padding: calc({pad_top}px * var(--pf-scale)) "
                    f"calc({pad_right}px * var(--pf-scale)) "
                    f"calc({pad_bottom}px * var(--pf-scale)) "
                    f"calc({pad_left}px * var(--pf-scale));"
                ),
                "}",
            ]
        )

        if "hover" in state_files:
            hover_url = _sprite_url(sprites_base_url, state_files["hover"])
            lines.extend(
                [
                    f"{cls}:hover {{",
                    f'  border-image-source: url("{hover_url}");',
                    "}",
                ]
            )
        active_state = (
            "pressed"
            if "pressed" in state_files
            else ("active" if "active" in state_files else None)
        )
        if active_state is not None:
            active_url = _sprite_url(sprites_base_url, state_files[active_state])
            lines.extend(
                [
                    f"{cls}:active {{",
                    f'  border-image-source: url("{active_url}");',
                    "}",
                ]
            )
        disabled_state = (
            "disabled"
            if "disabled" in state_files
            else ("locked" if "locked" in state_files else None)
        )
        if disabled_state is not None:
            disabled_url = _sprite_url(sprites_base_url, state_files[disabled_state])
            lines.extend(
                [
                    f'{cls}:disabled, {cls}[aria-disabled="true"] {{',
                    f'  border-image-source: url("{disabled_url}");',
                    "}",
                ]
            )

        for state in manifest.states:
            if state not in state_files:
                continue
            state_url = _sprite_url(sprites_base_url, state_files[state])
            lines.extend(
                [
                    f"{cls}--{_css_ident(state)} {{",
                    f'  border-image-source: url("{state_url}");',
                    "}",
                ]
            )


def _find_hotspot_anchor(anchors: Sequence[AnchorPoint]) -> AnchorPoint | None:
    for anchor in anchors:
        if anchor.kind == "ui_hotspot" or anchor.name == "hotspot":
            return anchor
    return None


def _state_hotspot(manifest: ExportedAssetManifestEntry, state: str) -> AnchorPoint | None:
    if manifest.frameMetadata and state in manifest.frameMetadata:
        frames = manifest.frameMetadata[state]
        if frames:
            found = _find_hotspot_anchor(frames[0].anchors)
            if found is not None:
                return found
    return _find_hotspot_anchor(manifest.anchors)


def _append_cursor_classes(
    lines: list[str],
    manifests: Sequence[ExportedAssetManifestEntry],
    *,
    scale: int,
    sprites_base_url: str,
) -> None:
    safe_scale = max(1, int(scale))
    cursor_blocks: list[str] = []

    for manifest in manifests:
        if not manifest.files.states:
            continue
        slug = _css_ident(manifest.id)
        for state in manifest.states:
            if state not in manifest.files.states:
                continue
            hotspot = _state_hotspot(manifest, state)
            if hotspot is None:
                continue
            fallback = _CURSOR_FALLBACKS.get(state, "auto")
            url = _sprite_url(sprites_base_url, manifest.files.states[state])
            hx = hotspot.x * safe_scale
            hy = hotspot.y * safe_scale
            selectors = [f".pf-cursor-{slug}-{_css_ident(state)}"]
            if state == "pointer" or len(manifest.states) == 1:
                selectors.append(f".pf-cursor-{slug}")
            selector_str = ", ".join(selectors)
            cursor_blocks.extend(
                [
                    f"{selector_str} {{",
                    f'  cursor: url("{url}") {hx} {hy}, {fallback};',
                    "}",
                ]
            )

    if cursor_blocks:
        lines.extend(["", "/* Pixel cursor hotspot utilities */", *cursor_blocks])


def _append_font_helpers(
    lines: list[str],
    manifests: Sequence[ExportedAssetManifestEntry],
) -> None:
    lines.extend(
        [
            "",
            "/* Crisp bitmap font CSS helpers */",
            ".pf-bitmap-text {",
            "  font-smooth: never;",
            "  -webkit-font-smoothing: none;",
            "  image-rendering: pixelated;",
            "  font-variant-numeric: tabular-nums;",
            "}",
        ]
    )
    font_entries = [m for m in manifests if m.font is not None]
    for manifest in font_entries:
        font = manifest.font
        if font is None:
            continue
        slug = _css_ident(manifest.id)
        lines.extend(
            [
                f".pf-font-{slug} {{",
                f"  --pf-font-glyph-width: {font.glyph_width}px;",
                f"  --pf-font-glyph-height: {font.glyph_height}px;",
                f"  --pf-font-line-height: {font.line_height}px;",
                f"  --pf-font-letter-spacing: {font.letter_spacing}px;",
                "  font-smooth: never;",
                "  -webkit-font-smoothing: none;",
                "  image-rendering: pixelated;",
                f"  line-height: calc({font.line_height}px * var(--pf-scale));",
                f"  letter-spacing: calc({font.letter_spacing}px * var(--pf-scale));",
                "}",
            ]
        )


def generate_ui_css(
    bundles: Sequence[ExportBundleResult],
    style: StylePack,
    *,
    scale: int = 1,
    sprites_base_url: str = "./sprites",
) -> str:
    """Generate `theme.generated.css` from compiled `StylePack` bundles."""
    manifests = sorted(
        (bundle.manifest for bundle in bundles if bundle.manifest.styleId == style.id),
        key=lambda item: item.id,
    )
    lines: list[str] = [
        "/* Auto-generated by pixelforge --ui-css — do not edit manually. */",
        "",
    ]
    _append_root_palette_section(lines, style, scale)
    _append_variant_overrides(lines, style)
    lines.extend(
        [
            "",
            ".pf-pixelated {",
            "  image-rendering: pixelated;",
            "  image-rendering: crisp-edges;",
            "}",
        ]
    )
    _append_nine_slice_classes(
        lines,
        manifests,
        scale=scale,
        sprites_base_url=sprites_base_url,
    )
    _append_cursor_classes(
        lines,
        manifests,
        scale=scale,
        sprites_base_url=sprites_base_url,
    )
    _append_font_helpers(lines, manifests)
    lines.append("")
    return "\n".join(lines)


def write_ui_css(css_text: str, out_path: Path) -> Path:
    """Atomically write `theme.generated.css` to `out_path`."""
    _atomic_write_text(out_path, css_text)
    return out_path


__all__ = ["generate_ui_css", "write_ui_css"]
