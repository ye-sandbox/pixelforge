"""32-color cozy round hut cutaway diorama (`140x140`, `cozy-32`)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pixelforge import Asset, AssetSpec, prefabs

if TYPE_CHECKING:
    from styles.cozy_32_palette import Cozy32Palette

SPEC = AssetSpec(
    id="cozy_hut_iso",
    style_id="cozy-32",
    width=140,
    height=140,
    perspective="iso-2:1",
    states=("idle",),
    frames=2,
    fps=2,
    seed=752,
)


def render(a: Asset[Cozy32Palette]) -> None:
    """Render a cozy round cutaway hut with conical roof cap and chibi villager."""
    p = a.pal
    with a.layer("hut") as layer:
        prefabs.iso_round_room_shell(
            layer,
            70,
            88,
            38,
            36,
            floor=p.OAK_L,
            wall=p.LINEN,
            wall_shade=p.OAK_L,
            floor_thickness=6,
            wall_thickness=4,
            slab_top=p.CREAM,
            slab_side=p.WALNUT_D,
            baseboard=p.OAK_M,
            outline=p.COCOA_OUTLINE,
        )

        # Conical shingled roof cap perched above the back rim.
        layer.iso_cone(
            70,
            44,
            radius=30,
            h=22,
            side=p.TERRACOTTA,
            shade=p.WALNUT_D,
            highlight=p.APRICOT,
            top_radius=4,
            top=p.BUTTER,
            outline=p.COCOA_OUTLINE,
            anchor="bottom",
        )

        # Round center rug + cozy side table.
        layer.ellipse(70, 90, 20, 10, p.SAGE_L, fill=True)
        layer.ellipse(70, 90, 14, 7, p.MINT, fill=True)
        prefabs.iso_side_table(
            layer,
            88,
            84,
            top=p.BIRCH,
            left=p.OAK_M,
            right=p.WALNUT_D,
            leg_top=p.OAK_M,
            leg_left=p.WALNUT_D,
            leg_right=p.ESPRESSO,
            outline=p.COCOA_OUTLINE,
        )
        layer.put(88, 76, p.LANTERN_GLOW if a.frame == 0 else p.WARM_GLOW)

        char_pal = prefabs.CharacterPalette(
            skin_light=p.SKIN_L,
            skin_mid=p.SKIN_M,
            skin_dark=p.SKIN_D,
            hair_base=p.TERRACOTTA,
            hair_highlight=p.APRICOT,
            hair_shadow=p.ESPRESSO,
            shirt_base=p.SKY_L,
            shirt_shade=p.SKY_D,
            shirt_highlight=p.CLOUD,
            pants_base=p.WALNUT_D,
            pants_shade=p.ESPRESSO,
            shoe=p.COCOA_OUTLINE,
            eye=p.COCOA_OUTLINE,
            outline=p.COCOA_OUTLINE,
        )
        prefabs.avatar_character(
            layer,
            62,
            92,
            char_pal,
            state="idle",
            frame=a.frame,
            frames=a.frames,
            facing="iso-se",
            hair_style="short",
            chibi=True,
            seed=a.seed,
            emit_metadata=False,
        )

    a.anchor("foot", 70, 114, kind="ground")
    a.anchor("lamp", 88, 76, kind="light")
    a.hitbox("body", 24, 18, 92, 98)
