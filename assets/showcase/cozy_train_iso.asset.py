"""32-color cozy isometric train car cutaway on railway track (`160x136`, `cozy-32`)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pixelforge import Asset, AssetSpec, prefabs

if TYPE_CHECKING:
    from styles.cozy_32_palette import Cozy32Palette

SPEC = AssetSpec(
    id="cozy_train_iso",
    style_id="cozy-32",
    width=160,
    height=136,
    perspective="iso-2:1",
    states=("idle",),
    frames=4,
    fps=4,
    seed=753,
)


def render(a: Asset[Cozy32Palette]) -> None:
    """Render a cozy cutaway train cabin on a railway track with seated chibi passenger."""
    p = a.pal
    with a.layer("train") as layer:
        prefabs.iso_railway_track(
            layer,
            80,
            106,
            118,
            axis="right",
            rail_color=p.PEBBLE,
            rail_highlight=p.CLOUD,
            sleeper_color=p.WALNUT_D,
            ballast_color=p.SLATE_D,
            outline=p.COCOA_OUTLINE,
        )

        veh = prefabs.iso_vehicle_shell(
            layer,
            80,
            84,
            78,
            34,
            34,
            axis="right",
            floor=p.OAK_L,
            wall_back=p.CREAM,
            wall_end=p.LINEN,
            roof_color=p.SAGE_D,
            roof_shade=p.MOSS_D,
            chassis_color=p.SLATE_D,
            floor_thickness=6,
            roof_h=8,
            outline=p.COCOA_OUTLINE,
        )

        # Vaulted arch awning at the front-end vestibule.
        layer.iso_arch_extrude(
            104,
            62,
            span=18,
            depth=8,
            h=10,
            axis="right",
            arch_color=p.TERRACOTTA,
            side_color=p.WALNUT_D,
            shade=p.ESPRESSO,
            highlight=p.APRICOT,
            thickness=3,
            outline=p.COCOA_OUTLINE,
        )

        sx, sy = veh.wall_box_center("left", 22, 12, 6, along=0.32, margin=2)
        seat_x, seat_y = prefabs.iso_sofa(
            layer,
            sx,
            sy,
            w=22,
            d=12,
            seat_h=5,
            back_h=6,
            arm_h=4,
            top=p.BLUSH,
            left=p.ROSE,
            right=p.TERRACOTTA,
            back=p.TERRACOTTA,
            outline=p.COCOA_OUTLINE,
            facing="se",
        )

        char_pal = prefabs.CharacterPalette(
            skin_light=p.SKIN_L,
            skin_mid=p.SKIN_M,
            skin_dark=p.SKIN_D,
            hair_base=p.PLUM_D,
            hair_highlight=p.LAVENDER,
            hair_shadow=p.COCOA_OUTLINE,
            shirt_base=p.BUTTER,
            shirt_shade=p.HONEY,
            shirt_highlight=p.CREAM,
            pants_base=p.WATER_D,
            pants_shade=p.SLATE_D,
            shoe=p.ESPRESSO,
            eye=p.COCOA_OUTLINE,
            outline=p.COCOA_OUTLINE,
        )
        prefabs.avatar_character(
            layer,
            seat_x,
            seat_y + 4,
            char_pal,
            state="idle",
            frame=a.frame,
            frames=a.frames,
            facing="iso-se",
            hair_style="ponytail",
            seated=True,
            chibi=True,
            seed=a.seed,
            emit_metadata=False,
        )

    a.put(64, 56, p.WARM_GLOW if a.frame % 2 == 0 else p.LANTERN_GLOW)
    a.anchor("foot", 80, 118, kind="ground")
    a.anchor("lamp", 64, 56, kind="light")
    a.hitbox("body", 18, 22, 124, 98)
