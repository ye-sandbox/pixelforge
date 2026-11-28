"""Candidate v3: Iron spiked obelisk beacon with ruby rune core (`24x24`, `topdown-rpg`)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pixelforge.core import Asset, AssetSpec

if TYPE_CHECKING:
    from styles.topdown_rpg_palette import TopdownRpgPalette

SPEC = AssetSpec(
    id="relic_lantern_v3",
    style_id="topdown-rpg",
    perspective="iso-2:1",
    width=24,
    height=24,
    states=("lit", "dim"),
    frames=2,
    fps=3,
    seed=8392,
)


def render(a: Asset[TopdownRpgPalette]) -> None:
    """Render tapered dark-iron obelisk beacon with pulsing runic core."""
    p = a.pal

    a.ellipse(12, 20, 6, 2, p.VOID)

    with a.layer("obelisk", outline=p.INK):
        # Wide iron base
        a.iso_box(
            x=12,
            y=20,
            w=10,
            d=10,
            h=3,
            top=p.IRON_L,
            left=p.IRON_M,
            right=p.IRON_D,
            anchor="bottom",
        )
        # Tapered tower body
        a.rect(9, 8, 6, 9, p.IRON_M)
        a.rect(9, 8, 2, 9, p.IRON_L)
        a.rect(13, 8, 2, 9, p.IRON_D)
        # Crown spire
        a.rect(10, 5, 4, 3, p.IRON_L)
        a.rect(12, 5, 2, 3, p.IRON_D)
        a.rect(11, 3, 2, 2, p.GOLD_L)

        # Central runic slit
        a.rect(11, 10, 2, 5, p.VOID)
        if a.state == "lit":
            a.rect(11, 10, 2, 5, p.RUNE_GOLD if a.frame == 0 else p.TORCH_GLOW)
            a.rect(11, 11, 2, 2, p.TORCH_CORE if a.frame == 0 else p.RUNE_GOLD)
        else:
            a.rect(11, 11, 2, 3, p.RUBY_M if a.frame == 0 else p.RUBY_D)

    # Intentional stray 1x1 mote on lit frame 0 to demonstrate orphan-pixels craft badge
    if a.state == "lit" and a.frame == 0:
        a.put(5, 7, p.RUNE_GOLD)

    a.anchor("foot", 12, 20, kind="ground")
    a.anchor("flame", 12, 12, kind="light")
    a.hitbox("solid", 7, 3, 10, 18, kind="solid")
