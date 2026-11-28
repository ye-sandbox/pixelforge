"""Hermetic tests for `pixelforge.export.candidate_sheet`."""

from __future__ import annotations

import pytest

from pixelforge.core.builder import Asset
from pixelforge.core.types import AssetSpec, PaletteColor, StylePack
from pixelforge.export.bundle import LoadedAsset, render_asset_frames
from pixelforge.export.candidate_sheet import (
    CandidateSheetEntry,
    CandidateSheetOptions,
    generate_candidate_sheet,
)
from pixelforge.export.png import decode_png_to_rgba
from pixelforge.guard.eval_harness import score_asset_deterministic
from pixelforge.guard.runtime_rules import check_asset_runtime


def _sample_style() -> StylePack:
    return StylePack(
        id="cand-sheet-test",
        perspective="front-2.5d",
        lighting_angle="top-left",
        outline_index=0,
        palette=(
            PaletteColor(index=0, name="INK", hex="#0d1117", flags=("outline",)),
            PaletteColor(index=1, name="STEEL_D", hex="#334155", flags=("surface",)),
            PaletteColor(index=2, name="STEEL_L", hex="#94a3b8", flags=("bright",)),
            PaletteColor(index=3, name="GOLD", hex="#f59e0b", flags=("accent",)),
        ),
    )


def test_generate_candidate_sheet_multi_state_and_craft_badges() -> None:
    """Verify numbered cards, multi-state/frame strips, and deterministic craft metrics."""
    style = _sample_style()

    spec_clean = AssetSpec(
        id="sword_v1",
        style_id=style.id,
        perspective="front-2.5d",
        width=16,
        height=16,
        states=("idle", "glow"),
        frames=2,
        fps=4,
        seed=11,
    )

    def _render_clean(a: Asset) -> None:
        p = a.pal
        with a.layer("blade", outline=p.INK):
            a.rect(7, 3, 2, 8, p.STEEL_L if a.frame == 0 else p.GOLD)
            a.rect(5, 10, 6, 2, p.STEEL_D)
            a.rect(7, 12, 2, 3, p.GOLD if a.state == "glow" else p.STEEL_D)
        a.anchor("hand", 8, 13)
        a.hitbox("blade", 5, 3, 6, 12)

    spec_orphan = AssetSpec(
        id="sword_v2",
        style_id=style.id,
        perspective="front-2.5d",
        width=16,
        height=16,
        states=("idle", "glow"),
        frames=2,
        fps=4,
        seed=12,
    )

    def _render_orphan(a: Asset) -> None:
        _render_clean(a)
        a.put(1, 1, a.pal.GOLD)

    entries: list[CandidateSheetEntry] = []
    for var_name, spec, fn in (
        ("v1", spec_clean, _render_clean),
        ("v2", spec_orphan, _render_orphan),
    ):
        asset_obj = LoadedAsset(SPEC=spec, render=fn)
        frames = render_asset_frames(asset_obj, style)
        violations = check_asset_runtime(asset_obj, style, strict_craft=False)
        verdict = score_asset_deterministic(asset_obj, frames, style, violations)
        entries.append(
            CandidateSheetEntry(
                variant_name=var_name,
                spec=spec,
                style=style,
                frames=frames,
                verdict=verdict,
                violations=tuple(violations),
            )
        )

    result = generate_candidate_sheet(
        entries,
        CandidateSheetOptions(group="sword", scale=4),
    )
    assert result.width > 400
    assert result.height > 200
    assert result.png.startswith(b"\x89PNG\r\n\x1a\n")
    decoded = decode_png_to_rgba(result.png)
    assert decoded.shape == (result.height, result.width, 4)

    assert len(result.candidates) == 2
    m1, m2 = result.candidates
    assert m1.index == 1
    assert m1.variant_name == "v1"
    assert m1.orphan_pixels == 0
    assert m1.score == 100
    assert entries[0].verdict.criteria is not None
    assert entries[0].verdict.criteria.cluster_cleanliness == 20
    assert m1.color_count >= 3
    assert m1.coverage_pct > 0.0

    assert m2.index == 2
    assert m2.variant_name == "v2"
    assert m2.orphan_pixels == 1
    assert m2.craft_rules == ("orphan-pixels",)
    assert entries[1].verdict.criteria is not None
    assert entries[1].verdict.criteria.cluster_cleanliness == 8
    assert m2.score == 88


def test_generate_candidate_sheet_single_frame_orphan_penalty() -> None:
    """Verify a single-frame orphan-pixels hit yields 17/20 cluster cleanliness (97/100)."""
    style = _sample_style()
    spec = AssetSpec(
        id="gem_v1",
        style_id=style.id,
        perspective="front-2.5d",
        width=16,
        height=16,
        states=("idle",),
        frames=1,
        seed=13,
    )

    def _render(a: Asset) -> None:
        p = a.pal
        with a.layer("gem", outline=p.INK):
            a.rect(5, 5, 6, 6, p.STEEL_D)
            a.rect(5, 5, 4, 3, p.STEEL_L)
        a.anchor("core", 8, 8)
        a.hitbox("gem", 4, 4, 8, 8)
        a.put(1, 1, p.GOLD)

    asset_obj = LoadedAsset(SPEC=spec, render=_render)
    frames = render_asset_frames(asset_obj, style)
    violations = check_asset_runtime(asset_obj, style, strict_craft=False)
    verdict = score_asset_deterministic(asset_obj, frames, style, violations)
    assert verdict.criteria is not None
    assert verdict.criteria.cluster_cleanliness == 17
    assert verdict.score == 97

    result = generate_candidate_sheet(
        [
            CandidateSheetEntry(
                variant_name="v1",
                spec=spec,
                style=style,
                frames=frames,
                verdict=verdict,
                violations=tuple(violations),
            )
        ],
        CandidateSheetOptions(group="gem", scale=4),
    )
    assert result.candidates[0].score == 97
    assert result.candidates[0].craft_rules == ("orphan-pixels",)


def test_generate_candidate_sheet_rejects_empty() -> None:
    """Reject empty entry sequence cleanly."""
    with pytest.raises(ValueError, match="zero entries"):
        generate_candidate_sheet([])
