"""Candidate v1: Stone shrine pillar lantern with warm torch flame (`24x24`, `topdown-rpg`)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pixelforge.core import Asset, AssetSpec

if TYPE_CHECKING:
    from styles.topdown_rpg_palette import TopdownRpgPalette

SPEC = AssetSpec(
    id="relic_lantern_v1",
    style_id="topdown-rpg",
    perspective="iso-2:1",
    width=24,
    height=24,
    states=("lit", "dim"),
    frames=2,
    fps=3,
    seed=8390,
)


def render(a: Asset[TopdownRpgPalette]) -> None:
    """Render stepped stone shrine lantern with flickering warm torch core."""
    p = a.pal

    # Ground contact shadow
    a.ellipse(12, 20, 6, 2, p.VOID)

    # Stepped stone plinth
    with a.layer("plinth", outline=p.INK):
        a.iso_box(
            x=12,
            y=20,
            w=10,
            d=10,
            h=4,
            top=p.STONE_L,
            left=p.STONE_M,
            right=p.STONE_D,
            anchor="bottom",
        )

    # Fire chamber pillars & glowing core
    with a.layer("chamber", outline=p.INK):
        a.rect(9, 10, 6, 6, p.VOID)
        a.rect(8, 10, 2, 6, p.IRON_L)
        a.rect(14, 10, 2, 6, p.IRON_D)
        if a.state == "lit":
            top_y = 11 if a.frame == 0 else 10
            a.rect(10, top_y, 4, 15 - top_y, p.TORCH_GLOW)
            a.rect(11, 12, 2, 2, p.TORCH_CORE)
            if a.frame == 1:
                a.put(11, 11, p.TORCH_CORE)
        else:
            a.rect(10, 13, 4, 2, p.RUBY_D if a.frame == 0 else p.RUBY_M)
            a.rect(11, 13, 2, 1, p.RUBY_M if a.frame == 0 else p.TORCH_GLOW)

    # Pagoda-style stone cap with top-left lighting & gold finial
    with a.layer("cap", outline=p.INK):
        a.iso_box(
            x=12,
            y=10,
            w=10,
            d=10,
            h=2,
            top=p.STONE_H,
            left=p.STONE_L,
            right=p.STONE_D,
            anchor="bottom",
        )
        a.rect(10, 4, 4, 2, p.STONE_H)
        a.rect(11, 2, 2, 2, p.GOLD_L if a.frame == 0 or a.state == "dim" else p.GOLD_M)

    a.anchor("foot", 12, 20, kind="ground")
    a.anchor("flame", 12, 13, kind="light")
    a.hitbox("solid", 6, 4, 12, 17, kind="solid")
