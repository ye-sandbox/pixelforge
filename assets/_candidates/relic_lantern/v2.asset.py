"""Candidate v2: Gilded hanging cage lantern with arcane mana crystal (`24x24`, `topdown-rpg`)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pixelforge.core import Asset, AssetSpec

if TYPE_CHECKING:
    from styles.topdown_rpg_palette import TopdownRpgPalette

SPEC = AssetSpec(
    id="relic_lantern_v2",
    style_id="topdown-rpg",
    perspective="iso-2:1",
    width=24,
    height=24,
    states=("lit", "dim"),
    frames=2,
    fps=3,
    seed=8391,
)


def render(a: Asset[TopdownRpgPalette]) -> None:
    """Render timber-and-iron gallows post suspending a gilded mana crystal cage."""
    p = a.pal

    # Ground shadow beneath post and hanging cage
    a.ellipse(11, 20, 7, 2, p.VOID)

    # Timber post and stone base on the left
    with a.layer("post", outline=p.INK):
        a.rect(5, 17, 4, 3, p.STONE_M)
        a.rect(5, 17, 2, 2, p.STONE_L)
        a.rect(6, 5, 2, 12, p.BARK_M)
        a.rect(6, 5, 1, 11, p.BARK_L)
        # Iron bracket arm extending right
        a.rect(6, 4, 9, 2, p.IRON_L)
        a.rect(8, 5, 7, 1, p.IRON_M)
        a.rect(14, 6, 1, 2, p.IRON_D)

    # Hanging gilded cage with arcane mana crystal
    with a.layer("cage", outline=p.INK):
        a.rect(12, 8, 5, 2, p.GOLD_L)
        a.rect(11, 10, 7, 6, p.VOID)
        # Cage bars
        a.rect(11, 10, 1, 6, p.GOLD_M)
        a.rect(17, 10, 1, 6, p.GOLD_D)
        a.rect(12, 16, 5, 2, p.GOLD_D)
        a.rect(12, 16, 3, 1, p.GOLD_M)
        # Crystal core
        if a.state == "lit":
            a.rect(13, 11, 3, 4, p.MANA_GLOW)
            if a.frame == 0:
                a.rect(14, 12, 1, 2, p.MANA_CORE)
            else:
                a.rect(13, 12, 3, 2, p.MANA_CORE)
        else:
            a.rect(13, 11, 3, 4, p.WATER_M)
            a.rect(13, 11, 2, 2, p.WATER_L if a.frame == 0 else p.MANA_GLOW)

    a.anchor("foot", 7, 20, kind="ground")
    a.anchor("flame", 14, 13, kind="light")
    a.hitbox("solid", 5, 4, 13, 17, kind="solid")
