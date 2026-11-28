"""Hermetic unit and integration tests for deterministic UI quality guards."""

from __future__ import annotations

from pathlib import Path

from pixelforge import Asset, AssetSpec, NineSliceMargins, PaletteColor, StylePack, prefabs
from pixelforge.cli.settings import PixelforgeSettings
from pixelforge.cli.ui_kit_cmd import scaffold_new_ui_kit
from pixelforge.core.font import compute_font_atlas_size, make_bitmap_font_spec, render_font_atlas
from pixelforge.export.bundle import LoadedAsset
from pixelforge.guard.runner import load_all_styles, run_checks
from pixelforge.guard.runtime_rules import check_asset_runtime
from pixelforge.guard.ui_rules import UI_RULE_NAMES


def _ui_style(
    *,
    bg_hex: str = "#1e293b",
    text_hex: str = "#f8fafc",
    accent_hex: str = "#38bdf8",
) -> StylePack:
    return StylePack(
        id="ui-test-style",
        perspective="top-down",
        lighting_angle="top-left",
        outline_index=0,
        palette=(
            PaletteColor(index=0, name="INK", hex="#0d1117", flags=("outline",)),
            PaletteColor(index=1, name="SURFACE_D", hex="#0f172a", flags=("surface", "shadow")),
            PaletteColor(index=2, name="SURFACE_M", hex=bg_hex, flags=("surface",)),
            PaletteColor(index=3, name="SURFACE_L", hex="#334155", flags=("surface", "metal")),
            PaletteColor(index=4, name="TEXT", hex=text_hex, flags=("bright",)),
            PaletteColor(index=5, name="ACCENT", hex=accent_hex, flags=("accent",)),
        ),
    )


def test_ui_rule_names_exported() -> None:
    """Verify canonical UI guard rule names are defined."""
    assert frozenset({"ui-contrast", "ui-nine-slice", "ui-cursor-hotspot"}) == UI_RULE_NAMES


def test_ui_contrast_fails_on_low_contrast_style_and_font() -> None:
    """Detect low text/surface luminance contrast on UI panels and font atlases."""
    low_style = StylePack(
        id="ui-low-contrast",
        perspective="top-down",
        lighting_angle="top-left",
        outline_index=0,
        palette=(
            PaletteColor(index=0, name="INK", hex="#383838", flags=("outline",)),
            PaletteColor(index=1, name="SURFACE_D", hex="#404040", flags=("surface", "shadow")),
            PaletteColor(index=2, name="SURFACE_M", hex="#484848", flags=("surface",)),
            PaletteColor(index=3, name="SURFACE_L", hex="#505050", flags=("surface", "metal")),
            PaletteColor(index=4, name="TEXT", hex="#585858", flags=("bright",)),
            PaletteColor(index=5, name="ACCENT", hex="#4c4c4c", flags=("accent",)),
        ),
    )
    panel_spec = AssetSpec(
        id="low_panel",
        style_id=low_style.id,
        width=20,
        height=16,
        perspective="top-down",
        nine_slice=prefabs.ui_panel_margins(0, 0, 20, 16, beveled=True, corner_cut=1),
    )

    def render_panel(a: Asset) -> None:
        pal = prefabs.UiPalette.from_style(a)
        prefabs.ui_panel(a, 0, 0, 20, 16, pal, beveled=True, corner_cut=1)

    panel_violations = check_asset_runtime(
        LoadedAsset(SPEC=panel_spec, render=render_panel), low_style
    )
    assert any(v.rule == "ui-contrast" and v.severity == "error" for v in panel_violations)

    # High-contrast style, but font rendered with low-contrast surface color.
    good_style = _ui_style(bg_hex="#1e293b", text_hex="#f8fafc")
    font_spec = make_bitmap_font_spec("4x6", columns=16, margin=0, spacing=1)
    fw, fh = compute_font_atlas_size(font_spec)
    font_asset_spec = AssetSpec(
        id="bad_font",
        style_id=good_style.id,
        width=fw,
        height=fh,
        perspective="top-down",
        font=font_spec,
    )

    def render_bad_font(a: Asset) -> None:
        pal = prefabs.UiPalette.from_style(a)
        render_font_atlas(a, font_spec, pal.bg_light)

    font_violations = check_asset_runtime(
        LoadedAsset(SPEC=font_asset_spec, render=render_bad_font), good_style
    )
    assert any(v.rule == "ui-contrast" and v.severity == "error" for v in font_violations)

    # Non-UI asset should not be flagged by ui-contrast.
    non_ui_spec = AssetSpec(
        id="crate",
        style_id=low_style.id,
        width=12,
        height=12,
        perspective="top-down",
    )

    def render_crate(a: Asset) -> None:
        a.rect(2, 2, 8, 8, 2)

    non_ui_violations = check_asset_runtime(
        LoadedAsset(SPEC=non_ui_spec, render=render_crate), low_style
    )
    assert not any(v.rule == "ui-contrast" for v in non_ui_violations)


def test_ui_nine_slice_zero_core_and_transparent_core() -> None:
    """Reject 9-slice margins with 0px stretchable core or transparent core pixels."""
    style = _ui_style()

    zero_core_spec = AssetSpec(
        id="zero_core",
        style_id=style.id,
        width=16,
        height=16,
        perspective="top-down",
        nine_slice=NineSliceMargins(left=8, right=8, top=4, bottom=4),
    )

    def render_box(a: Asset) -> None:
        a.rect(0, 0, 16, 16, 2)

    zero_violations = check_asset_runtime(
        LoadedAsset(SPEC=zero_core_spec, render=render_box), style
    )
    assert any(
        v.rule == "ui-nine-slice" and v.severity == "error" and "non-positive" in v.detail
        for v in zero_violations
    )

    chamfer_sliced_spec = AssetSpec(
        id="chamfer_sliced",
        style_id=style.id,
        width=16,
        height=16,
        perspective="top-down",
        nine_slice=NineSliceMargins(left=0, right=0, top=0, bottom=0),
    )

    def render_chamfer_panel(a: Asset) -> None:
        pal = prefabs.UiPalette.from_style(a)
        prefabs.ui_panel(a, 0, 0, 16, 16, pal, corner_cut=1)

    chamfer_violations = check_asset_runtime(
        LoadedAsset(SPEC=chamfer_sliced_spec, render=render_chamfer_panel), style
    )
    assert any(
        v.rule == "ui-nine-slice" and v.severity == "error" and "transparent" in v.detail
        for v in chamfer_violations
    )


def test_ui_nine_slice_border_or_title_bar_slicing() -> None:
    """Reject 9-slice margins that slice an outline border or title-bar divider into the core."""
    style = _ui_style()
    bad_title_spec = AssetSpec(
        id="bad_title_panel",
        style_id=style.id,
        width=24,
        height=24,
        perspective="top-down",
        nine_slice=NineSliceMargins(left=2, right=2, top=2, bottom=2),
    )

    def render_titled(a: Asset) -> None:
        pal = prefabs.UiPalette.from_style(a)
        prefabs.ui_panel(a, 0, 0, 24, 24, pal, title_bar_h=3, beveled=True, corner_cut=1)

    violations = check_asset_runtime(LoadedAsset(SPEC=bad_title_spec, render=render_titled), style)
    assert any(
        v.rule == "ui-nine-slice" and v.severity == "error" and "outline/title-bar" in v.detail
        for v in violations
    )


def test_ui_cursor_hotspot_bounds_and_clean_cursors() -> None:
    """Verify cursor hotspot bounds check catches out-of-bounds and off-sprite hotspots."""
    style = _ui_style()
    clean_spec = AssetSpec(
        id="clean_cursor",
        style_id=style.id,
        width=16,
        height=16,
        perspective="top-down",
        states=("pointer", "hand", "crosshair", "resize_h", "resize_v", "text"),
    )

    def render_clean(a: Asset) -> None:
        pal = prefabs.UiPalette.from_style(a)
        kind_map: dict[str, prefabs.UiCursorKind] = {
            "pointer": "pointer",
            "hand": "hand",
            "crosshair": "crosshair",
            "resize_h": "resize_h",
            "resize_v": "resize_v",
            "text": "text",
        }
        prefabs.ui_cursor(a, 0, 0, kind_map[a.state], pal, emit_hotspot_anchor=True)

    assert check_asset_runtime(LoadedAsset(SPEC=clean_spec, render=render_clean), style) == []

    oob_spec = AssetSpec(
        id="oob_cursor",
        style_id=style.id,
        width=16,
        height=16,
        perspective="top-down",
    )

    def render_oob(a: Asset) -> None:
        pal = prefabs.UiPalette.from_style(a)
        prefabs.ui_cursor(a, 0, 0, "pointer", pal, emit_hotspot_anchor=False)
        a.anchor("hotspot", 16, 16, kind="ui_hotspot")

    oob_violations = check_asset_runtime(LoadedAsset(SPEC=oob_spec, render=render_oob), style)
    assert any(v.rule == "ui-cursor-hotspot" and v.severity == "error" for v in oob_violations)

    off_sprite_spec = AssetSpec(
        id="off_sprite_cursor",
        style_id=style.id,
        width=16,
        height=16,
        perspective="top-down",
    )

    def render_off_sprite(a: Asset) -> None:
        pal = prefabs.UiPalette.from_style(a)
        prefabs.ui_cursor(a, 0, 0, "pointer", pal, emit_hotspot_anchor=False)
        a.anchor("hotspot", 15, 15, kind="ui_hotspot")

    off_violations = check_asset_runtime(
        LoadedAsset(SPEC=off_sprite_spec, render=render_off_sprite), style
    )
    assert any(
        v.rule == "ui-cursor-hotspot"
        and v.severity == "error"
        and "outside opaque cursor bounds" in v.detail
        for v in off_violations
    )


def test_scaffolded_ui_kits_pass_ui_guards(tmp_path: Path) -> None:
    """Verify all 4 scaffolded `ui-kit` themes pass `run_checks` with zero errors."""
    repo_root = Path(__file__).resolve().parents[2]
    styles_dir = tmp_path / "styles"
    styles_dir.mkdir()
    for src in (repo_root / "styles").glob("*.py"):
        (styles_dir / src.name).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")

    # Verify a representative style per theme passes cleanly under run_checks.
    theme_styles = (
        ("pixel_chamfer", "homelab-16bit"),
        ("rpg_wood", "topdown-rpg"),
        ("flat_crt", "scifi-neon"),
        ("minimal_1bit", "ink-1bit"),
    )
    all_styles = load_all_styles(styles_dir)
    assert all(sid in all_styles for _, sid in theme_styles)

    for theme_name, style_id in theme_styles:
        kit_dir = tmp_path / "assets" / f"kit_{theme_name}"
        scaffold_new_ui_kit(
            tmp_path,
            name=f"kit_{theme_name}",
            theme=theme_name,
            style=style_id,
            out=str(kit_dir),
            sheet=False,
            force=True,
            settings=PixelforgeSettings(),
        )

    report = run_checks(tmp_path)
    assert report.passed, [v.format_line() for v in report.violations if v.severity == "error"]
    assert report.errors == 0
