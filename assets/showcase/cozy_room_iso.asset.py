"""32-color cozy isometric bedroom cutaway diorama (`160x140`, `cozy-32`)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pixelforge import Asset, AssetSpec, prefabs

if TYPE_CHECKING:
    from styles.cozy_32_palette import Cozy32Palette

SPEC = AssetSpec(
    id="cozy_room_iso",
    style_id="cozy-32",
    width=160,
    height=140,
    perspective="iso-2:1",
    states=("idle",),
    frames=4,
    fps=4,
    seed=751,
)


def _character_palette(p: Cozy32Palette) -> prefabs.CharacterPalette:
    return prefabs.CharacterPalette(
        skin_light=p.SKIN_L,
        skin_mid=p.SKIN_M,
        skin_dark=p.SKIN_D,
        hair_base=p.WALNUT_D,
        hair_highlight=p.OAK_L,
        hair_shadow=p.ESPRESSO,
        shirt_base=p.SAGE_L,
        shirt_shade=p.SAGE_D,
        shirt_highlight=p.MINT,
        pants_base=p.SKY_D,
        pants_shade=p.WATER_D,
        shoe=p.ESPRESSO,
        eye=p.COCOA_OUTLINE,
        outline=p.COCOA_OUTLINE,
        accessory_base=p.LAVENDER,
        accessory_accent=p.WARM_GLOW,
    )


def render(a: Asset[Cozy32Palette]) -> None:
    """Render a cozy cutaway bedroom with slab walls, micro-props, and lounging chibi."""
    p = a.pal
    with a.layer("room") as layer:
        room = prefabs.iso_room_shell(
            layer,
            80,
            88,
            46,
            23,
            44,
            floor=p.OAK_L,
            floor_alt=p.BIRCH,
            left_wall=p.LINEN,
            right_wall=p.CREAM,
            baseboard=(p.OAK_M, p.WALNUT_D),
            wall_seam=p.OAK_M,
            outline=p.COCOA_OUTLINE,
            wall_thickness=5,
            floor_thickness=7,
            slab_top=p.LINEN,
            slab_left=p.OAK_M,
            slab_right=p.ESPRESSO,
        )

        prefabs.iso_rug(
            layer,
            80,
            88,
            24,
            12,
            fill=p.BLUSH,
            border=p.TERRACOTTA,
            pattern=p.CREAM,
        )

        # Window with draped curtain on left wall.
        wp0, wp1, wp2 = room.left_wall_plane(0.18, 0.22, 0.46, 0.62)
        prefabs.iso_window(
            layer,
            wp0,
            wp1,
            wp2,
            frame=p.OAK_M,
            sky=p.SKY_L,
            sky_alt=p.CLOUD,
            mullion=p.CREAM,
            outline=p.COCOA_OUTLINE,
        )
        cp0, cp1, cp2 = room.left_wall_plane(0.14, 0.16, 0.50, 0.72)
        prefabs.iso_curtain(
            layer,
            cp0,
            cp1,
            cp2,
            fabric=p.TERRACOTTA,
            fold=p.WALNUT_D,
            rod=p.ESPRESSO,
            tieback=p.BUTTER,
            outline=p.COCOA_OUTLINE,
        )

        # Wall-mounted guitar on right wall.
        gp0, gp1, gp2 = room.right_wall_plane(0.54, 0.20, 0.76, 0.66)
        prefabs.iso_wall_guitar(
            layer,
            gp0,
            gp1,
            gp2,
            body=p.APRICOT,
            shade=p.WALNUT_D,
            neck=p.OAK_M,
            strings=p.CREAM,
            outline=p.COCOA_OUTLINE,
        )

        # Cozy bed against right-back corner.
        bx, by = room.wall_box_center("right", 28, 18, 8, along=0.22, margin=2)
        prefabs.iso_bed(
            layer,
            bx,
            by,
            w=28,
            d=18,
            frame_h=6,
            headboard_h=6,
            frame=p.OAK_M,
            frame_left=p.WALNUT_D,
            frame_right=p.ESPRESSO,
            mattress=p.CREAM,
            blanket=p.SAGE_L,
            blanket_shade=p.SAGE_D,
            pillow=p.LINEN,
            outline=p.COCOA_OUTLINE,
        )

        # Beanbag + lounging chibi character.
        seat_x, seat_y = prefabs.iso_beanbag(
            layer,
            66,
            94,
            body=p.LAVENDER,
            shade=p.PLUM_D,
            highlight=p.LILAC,
            outline=p.COCOA_OUTLINE,
            radius=10,
            height=7,
        )
        prefabs.avatar_character(
            layer,
            seat_x,
            seat_y + 4,
            _character_palette(p),
            state="lounging",
            frame=a.frame,
            frames=a.frames,
            facing="iso-se",
            hair_style="bob",
            chibi=True,
            seed=a.seed,
            emit_metadata=False,
        )

    # Warm bedside lamp glow.
    a.put(106, 70, p.WARM_GLOW if a.frame % 2 == 0 else p.LANTERN_GLOW)
    a.anchor("foot", 80, 118, kind="ground")
    a.anchor("lamp", 106, 70, kind="light")
    a.hitbox("body", 24, 16, 112, 106)
