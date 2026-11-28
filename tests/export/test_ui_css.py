"""Hermetic unit and CLI tests for `--ui-css` (`theme.generated.css`) exporter."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pixelforge.cli.main import main
from pixelforge.core import Asset, AssetSpec, BitmapFontSpec, PaletteColor, StylePack
from pixelforge.core.font import (
    compute_font_atlas_size,
    make_bitmap_font_spec,
    render_font_atlas,
)
from pixelforge.core.prefabs.ui import (
    UiButtonState,
    UiPalette,
    ui_button,
    ui_button_margins,
    ui_cursor,
    ui_panel,
    ui_panel_margins,
)
from pixelforge.export.bundle import (
    ExportBundleOptions,
    ExportBundleResult,
    LoadedAsset,
    export_asset_bundle,
)
from pixelforge.export.ui_css import generate_ui_css


def _sample_style() -> StylePack:
    return StylePack(
        id="ui-test",
        perspective="top-down",
        lighting_angle="top-left",
        outline_index=0,
        palette=(
            PaletteColor(index=0, name="INK", hex="#0d1117", flags=("outline",)),
            PaletteColor(index=1, name="BG_DARK", hex="#131923", flags=("surface", "shadow")),
            PaletteColor(index=2, name="BG_MID", hex="#1b2230", flags=("surface",)),
            PaletteColor(index=3, name="BG_LIGHT", hex="#2a3244", flags=("surface",)),
            PaletteColor(index=4, name="TEXT", hex="#e6edf3", flags=("bright",)),
            PaletteColor(index=5, name="TEXT_MUTED", hex="#8b949e", flags=("surface",)),
            PaletteColor(index=6, name="ACCENT", hex="#3b82f6", flags=("accent",)),
            PaletteColor(index=7, name="ACCENT_HI", hex="#79c0ff", flags=("accent", "bright")),
            PaletteColor(index=8, name="OK", hex="#3fb950", flags=("accent",)),
            PaletteColor(index=9, name="WARN", hex="#d29922", flags=("accent",)),
            PaletteColor(index=10, name="ERR", hex="#f85149", flags=("accent",)),
        ),
        aliases={"SURFACE_D": "BG_DARK", "SURFACE_M": "BG_MID", "SURFACE_L": "BG_LIGHT"},
        variants={
            "high_contrast": {
                "INK": "#000000",
                "TEXT": "#ffffff",
            }
        },
    )


def _compile_sample_ui_bundles(
    style: StylePack,
    *,
    scale: int = 1,
) -> list[ExportBundleResult]:
    panel_spec = AssetSpec(
        id="hud_panel",
        style_id=style.id,
        perspective="top-down",
        width=32,
        height=24,
        states=("default", "titled"),
        nine_slice=ui_panel_margins(0, 0, 32, 24, beveled=True, corner_cut=1),
    )

    def render_panel(a: Asset) -> None:
        pal = UiPalette.from_style(a)
        ui_panel(
            a,
            0,
            0,
            32,
            24,
            pal,
            title_bar_h=6 if a.state == "titled" else 0,
            beveled=True,
            corner_cut=1,
            emit_content_hitbox=True,
        )

    btn_spec = AssetSpec(
        id="action_btn",
        style_id=style.id,
        perspective="top-down",
        width=36,
        height=14,
        states=("normal", "hover", "pressed", "disabled"),
        nine_slice=ui_button_margins(0, 0, 36, 14, corner_cut=1),
    )

    def render_btn(a: Asset) -> None:
        pal = UiPalette.from_style(a)
        state_map: dict[str, UiButtonState] = {
            "normal": "normal",
            "hover": "hover",
            "pressed": "pressed",
            "disabled": "disabled",
        }
        ui_button(
            a,
            0,
            0,
            36,
            14,
            pal,
            state=state_map[a.state],
            corner_cut=1,
            emit_content_hitbox=True,
        )

    cursor_spec = AssetSpec(
        id="ui_cursor",
        style_id=style.id,
        perspective="top-down",
        width=16,
        height=16,
        states=("pointer", "hand"),
    )

    def render_cursor(a: Asset) -> None:
        pal = UiPalette.from_style(a)
        kind = "hand" if a.state == "hand" else "pointer"
        ui_cursor(a, 0, 0, kind, pal)

    font_spec_meta: BitmapFontSpec = make_bitmap_font_spec(
        preset="4x6",
        charset="0123456789ABCDEF",
        columns=16,
    )
    font_w, font_h = compute_font_atlas_size(font_spec_meta)
    font_spec = AssetSpec(
        id="hud_font",
        style_id=style.id,
        perspective="top-down",
        width=font_w,
        height=font_h,
        font=font_spec_meta,
    )

    def render_font(a: Asset) -> None:
        pal = UiPalette.from_style(a)
        render_font_atlas(a, font_spec_meta, pal.text, outline=pal.border_outer)

    opts = ExportBundleOptions(scale=scale)
    return [
        export_asset_bundle(LoadedAsset(panel_spec, render_panel), style, opts),
        export_asset_bundle(LoadedAsset(btn_spec, render_btn), style, opts),
        export_asset_bundle(LoadedAsset(cursor_spec, render_cursor), style, opts),
        export_asset_bundle(LoadedAsset(font_spec, render_font), style, opts),
    ]


def test_generate_ui_css_tokens_variants_9slice_cursors_and_fonts() -> None:
    """`generate_ui_css` emits StylePack tokens, variants, 9-slice, cursors, and fonts."""
    style = _sample_style()
    bundles = _compile_sample_ui_bundles(style, scale=1)
    css = generate_ui_css(bundles, style, scale=1)

    assert '--pf-style-id: "ui-test";' in css
    assert "--pf-scale: 1;" in css
    assert "--pf-ink: #0d1117;" in css
    assert "--pf-surface-d: var(--pf-bg-dark);" in css
    assert "--pf-ui-bg: var(--pf-bg-mid);" in css
    assert "--pf-ui-text: var(--pf-text);" in css

    assert '[data-pf-variant="high_contrast"] {' in css
    assert "--pf-ink: #000000;" in css
    assert "--pf-text: #ffffff;" in css

    assert ".pf-9slice-action-btn {" in css
    assert 'border-image-source: url("./sprites/action_btn_normal.png");' in css
    assert "border-image-slice: 2 2 2 2 fill;" in css
    assert (
        "border-image-width: calc(2px * var(--pf-scale)) calc(2px * var(--pf-scale)) "
        "calc(2px * var(--pf-scale)) calc(2px * var(--pf-scale));"
    ) in css
    assert ".pf-9slice-action-btn:hover {" in css
    assert 'border-image-source: url("./sprites/action_btn_hover.png");' in css
    assert ".pf-9slice-action-btn:active {" in css
    assert 'border-image-source: url("./sprites/action_btn_pressed.png");' in css
    assert '.pf-9slice-action-btn:disabled, .pf-9slice-action-btn[aria-disabled="true"] {' in css
    assert 'border-image-source: url("./sprites/action_btn_disabled.png");' in css
    assert ".pf-9slice-hud-panel--titled {" in css

    assert ".pf-cursor-ui-cursor-pointer, .pf-cursor-ui-cursor {" in css
    assert 'cursor: url("./sprites/ui_cursor_pointer.png") 0 0, default;' in css
    assert ".pf-cursor-ui-cursor-hand {" in css
    assert 'cursor: url("./sprites/ui_cursor_hand.png") 4 0, pointer;' in css

    assert ".pf-bitmap-text {" in css
    assert ".pf-font-hud-font {" in css
    assert "--pf-font-glyph-width: 4px;" in css
    assert "line-height: calc(7px * var(--pf-scale));" in css


def test_generate_ui_css_scales_intrinsic_slice_and_cursor_hotspots() -> None:
    """When compiled at `scale=2`, `border-image-slice` and cursor hotspots scale by 2."""
    style = _sample_style()
    bundles = _compile_sample_ui_bundles(style, scale=2)
    css = generate_ui_css(bundles, style, scale=2)

    assert "--pf-scale: 2;" in css
    assert "border-image-slice: 4 4 4 4 fill;" in css
    assert 'cursor: url("./sprites/ui_cursor_hand.png") 8 0, pointer;' in css


def test_cli_render_watch_and_profiles_emit_theme_generated_css(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`render --ui-css`, `--profile web-ui`, and `watch --ui-css` emit `theme.generated.css`."""
    assert main(["init", "--root", str(tmp_path), "--style", "sweetie-16"]) == 0
    assert (
        main(
            [
                "new",
                "ui-kit",
                "hud",
                "--theme",
                "pixel_chamfer",
                "--no-sheet",
                "--root",
                str(tmp_path),
            ]
        )
        == 0
    )
    capsys.readouterr()

    # 1. Explicit --ui-css on render (filtered to hud_button should still include sibling hud_* UI)
    assert (
        main(["render", "hud_button", "--ui-css", "--format", "json", "--root", str(tmp_path)]) == 0
    )
    payload = json.loads(capsys.readouterr().out)
    assert payload["ui_css"] is True
    css_path = tmp_path / "dist" / "theme.generated.css"
    assert css_path.is_file()
    css_text = css_path.read_text(encoding="utf-8")
    assert ".pf-9slice-hud-button {" in css_text
    assert ".pf-9slice-hud-panel {" in css_text
    assert ".pf-cursor-hud-cursor-pointer, .pf-cursor-hud-cursor {" in css_text
    assert ".pf-bitmap-text {" in css_text

    # 2. Built-in `web-ui` profile in pixelforge.toml enables ui_css automatically
    (tmp_path / "pixelforge.toml").write_text('out = "web_dist"\n', encoding="utf-8")
    assert main(["render", "--profile", "web-ui", "--root", str(tmp_path)]) == 0
    assert (tmp_path / "web_dist" / "theme.generated.css").is_file()

    # 3. Explicit --no-ui-css overrides `web-ui` profile
    assert (
        main(
            [
                "render",
                "--profile",
                "web-ui",
                "--no-ui-css",
                "--out",
                "no_css",
                "--root",
                str(tmp_path),
            ]
        )
        == 0
    )
    assert not (tmp_path / "no_css" / "theme.generated.css").exists()

    # 4. `pixelforge watch --ui-css --max-cycles 1` emits theme.generated.css
    assert (
        main(
            [
                "watch",
                "--ui-css",
                "--out",
                "watch_dist",
                "--interval",
                "0.01",
                "--max-cycles",
                "1",
                "--root",
                str(tmp_path),
            ]
        )
        == 0
    )
    assert (tmp_path / "watch_dist" / "theme.generated.css").is_file()
