"""32-color cozy round hut cutaway diorama (`240x210`, `cozy-32`)."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from pixelforge import Asset, AssetSpec, prefabs

if TYPE_CHECKING:
    from styles.cozy_32_palette import Cozy32Palette

    from pixelforge.core.builder import Layer
    from pixelforge.core.prefabs.atmosphere import ClippedPane

SPEC = AssetSpec(
    id="cozy_hut_iso",
    style_id="cozy-32",
    width=240,
    height=210,
    perspective="iso-2:1",
    states=("idle",),
    frames=4,
    fps=4,
    seed=752,
)

_CX = 120
_CY = 142
_RADIUS = 72
_RY = 36
_WALL_H = 60
_FLOOR_THICK = 9
_WALL_THICK = 6


def _character_palette(p: Cozy32Palette) -> prefabs.CharacterPalette:
    return prefabs.CharacterPalette(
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
        accessory_base=p.BUTTER,
        accessory_accent=p.CREAM,
    )


def _draw_window_vista(pane: ClippedPane, p: Cozy32Palette) -> None:
    """Draw a sunlit hillside vista inside the arched hut window."""
    prefabs.sky_backdrop(pane, bands=(p.SKY_D, p.SKY_L, p.CLOUD))
    prefabs.sun(pane, 0.72, 0.24, radius=2, color=p.BUTTER)
    prefabs.clouds(pane, color=p.CLOUD, count=2, seed=752)
    prefabs.horizon_silhouette(
        pane, color=p.SAGE_D, accent=p.SAGE_L, mode="hills", base_v=0.68, seed=752
    )


def _draw_shingled_roof(
    a: Asset[Cozy32Palette], layer: Layer, p: Cozy32Palette, frame: int
) -> None:
    """Draw the overhanging shingled conical roof with wooden finial and chimney."""
    roof_cx, roof_cy = _CX, 58
    roof_rx, roof_ry, roof_h = 78, 18, 38
    layer.iso_cone(
        roof_cx,
        roof_cy,
        radius=roof_rx,
        ry=roof_ry,
        h=roof_h,
        side=p.TERRACOTTA,
        shade=p.WALNUT_D,
        highlight=p.APRICOT,
        top_radius=7,
        top=p.BUTTER,
        outline=p.COCOA_OUTLINE,
        anchor="bottom",
    )

    # Shingle course arcs & scalloped texture inside the roof cone.
    with a.layer("roof_shingles", clip="opaque") as shingles:
        for row, frac in enumerate((0.28, 0.52, 0.76)):
            ry_row = round(roof_cy - roof_h * (1.0 - frac))
            rx_row = round(7 + (roof_rx - 7) * frac)
            ry_arc = max(2, round(roof_ry * frac))
            shingles.arc(
                roof_cx,
                ry_row,
                rx_row,
                15.0,
                165.0,
                p.ESPRESSO if row % 2 == 0 else p.WALNUT_D,
                rx=rx_row,
                ry=ry_arc,
            )
            shingles.arc(
                roof_cx,
                ry_row - 1,
                rx_row,
                115.0,
                165.0,
                p.APRICOT,
                rx=rx_row,
                ry=ry_arc,
            )

    # Wooden finial spire + tiny stone chimney with animated smoke puff.
    layer.rect(roof_cx - 2, roof_cy - roof_h - 6, 4, 6, p.OAK_M)
    layer.rect(roof_cx - 1, roof_cy - roof_h - 8, 2, 2, p.BUTTER)
    layer.iso_box(
        roof_cx + 22,
        roof_cy - 14,
        8,
        8,
        14,
        top=p.PEBBLE,
        left=p.SLATE_D,
        right=p.ESPRESSO,
        outline=p.COCOA_OUTLINE,
        anchor="bottom",
    )
    puff_dy = -(frame % 2)
    layer.ellipse(roof_cx + 22, roof_cy - 32 + puff_dy, 3, 2, p.CLOUD, fill=True)
    layer.put(roof_cx + 24, roof_cy - 36 + puff_dy, p.LINEN)


def _draw_curved_wall_features(layer: Layer, p: Cozy32Palette, frame: int) -> None:
    """Draw arched window with curtains, curved bookshelves, and wall lantern."""
    # Large arched window on back-left curved wall.
    wp0 = (68, 86)
    wp1 = (104, 72)
    wp2 = (68, 118)
    prefabs.iso_arched_window(
        layer,
        wp0,
        wp1,
        wp2,
        frame=p.OAK_M,
        sky=p.SKY_L,
        sky_alt=p.CLOUD,
        mullion=p.CREAM,
        sill=p.BIRCH,
        glint=p.CLOUD,
        outline=p.COCOA_OUTLINE,
        scene=lambda pane: _draw_window_vista(pane, p),
    )
    prefabs.iso_curtain(
        layer,
        (64, 84),
        (108, 70),
        (64, 120),
        fabric=p.TERRACOTTA,
        fold=p.WALNUT_D,
        rod=p.ESPRESSO,
        tieback=p.BUTTER,
        outline=p.COCOA_OUTLINE,
        open_ratio=0.58,
    )

    # Wrap-around curved bookshelf tiers along the back-right arc.
    book_colors = (p.TERRACOTTA, p.SAGE_L, p.SKY_D, p.HONEY, p.LAVENDER, p.BLUSH)
    for tier in range(3):
        ty_off = tier * 11
        for i in range(9):
            ang = math.radians(24.0 + i * 7.5)
            bx = round(_CX + math.cos(ang) * (_RADIUS - 8))
            by = round(_CY - math.sin(ang) * (_RY - 4) - 16 - ty_off)
            if tier == 0:
                layer.rect(bx - 3, by + 6, 7, 3, p.WALNUT_D)
            layer.rect(bx - 3, by, 7, 2, p.OAK_M)
            layer.line(bx - 3, by, bx + 3, by, p.BIRCH)
            # Pack colorful book spines & trinkets onto the shelf.
            for k in range(3):
                col = book_colors[(tier * 5 + i + k) % len(book_colors)]
                bh = 5 + ((i + k) % 2)
                layer.rect(bx - 2 + k * 2, by - bh, 2, bh, col)
            if (i + tier) % 4 == 0:
                layer.rect(bx, by - 4, 3, 4, p.CREAM)
                layer.put(bx + 1, by - 5, p.SAGE_L)

    # Hanging wall lantern near center-back wall.
    layer.rect(122, 74, 2, 5, p.ESPRESSO)
    layer.rect(120, 79, 6, 7, p.WALNUT_D)
    glow = p.LANTERN_GLOW if frame % 2 == 0 else p.WARM_GLOW
    layer.rect(121, 80, 4, 5, glow)


def _draw_potted_plant(layer: Layer, cx: int, cy: int, p: Cozy32Palette, *, tall: bool) -> None:
    """Draw a terracotta potted plant with layered foliage."""
    layer.ellipse(cx, cy + 2, 6, 3, p.ESPRESSO, fill=True)
    layer.rect(cx - 4, cy - 6, 8, 7, p.TERRACOTTA)
    layer.rect(cx - 5, cy - 7, 10, 2, p.APRICOT)
    layer.line(cx - 4, cy + 1, cx + 3, cy + 1, p.COCOA_OUTLINE)
    if tall:
        layer.line(cx, cy - 7, cx, cy - 19, p.MOSS_D)
        for lx, ly, rx, ry, col in (
            (cx - 5, cy - 13, 4, 3, p.SAGE_D),
            (cx + 5, cy - 15, 4, 3, p.SAGE_L),
            (cx - 3, cy - 20, 4, 3, p.SAGE_L),
            (cx + 3, cy - 22, 4, 3, p.MINT),
            (cx, cy - 25, 3, 3, p.MINT),
        ):
            layer.ellipse(lx, ly, rx, ry, col, fill=True)
    else:
        for lx, ly, rx, ry, col in (
            (cx - 4, cy - 10, 4, 3, p.MOSS_D),
            (cx + 4, cy - 10, 4, 3, p.SAGE_D),
            (cx, cy - 13, 5, 3, p.SAGE_L),
            (cx - 1, cy - 14, 3, 2, p.MINT),
        ):
            layer.ellipse(lx, ly, rx, ry, col, fill=True)


def _draw_plush_rug(layer: Layer, p: Cozy32Palette) -> None:
    """Draw a layered plush round rug with warm border and cream motif."""
    layer.ellipse(_CX, _CY + 3, 38, 19, p.TERRACOTTA, fill=True)
    layer.ellipse(_CX, _CY + 3, 34, 17, p.SAGE_L, fill=True)
    layer.ellipse(_CX, _CY + 3, 26, 13, p.MINT, fill=True)
    layer.ellipse(_CX, _CY + 3, 14, 7, p.CREAM, fill=True)
    layer.ellipse(_CX, _CY + 3, 8, 4, p.BLUSH, fill=True)


def render(a: Asset[Cozy32Palette]) -> None:
    """Render a high-density cozy round cutaway hut diorama."""
    p = a.pal
    with a.layer("hut_shell") as shell:
        shell.ellipse(_CX, _CY + _FLOOR_THICK + 3, _RADIUS + 5, _RY + 3, p.ESPRESSO, fill=True)
        prefabs.iso_round_room_shell(
            shell,
            _CX,
            _CY,
            _RADIUS,
            _WALL_H,
            ry=_RY,
            floor=p.OAK_L,
            wall=p.LINEN,
            wall_shade=p.BIRCH,
            floor_thickness=_FLOOR_THICK,
            wall_thickness=_WALL_THICK,
            slab_top=p.CREAM,
            slab_side=p.WALNUT_D,
            baseboard=p.OAK_M,
            outline=p.COCOA_OUTLINE,
        )
        # Subtle wood floor plank lines clipped to the floor ellipse.
        prefabs.iso_floor_pattern(shell, _CX, _CY, _RADIUS - 4, _RY - 2, color=p.OAK_M, step=14)

    with a.layer("roof") as roof:
        _draw_shingled_roof(a, roof, p, a.frame)

    with a.layer("interior") as interior:
        _draw_curved_wall_features(interior, p, a.frame)
        _draw_plush_rug(interior, p)

        # Desk & chair setup on the left floor quadrant.
        desk_slots = prefabs.iso_desk(
            interior,
            80,
            132,
            w=26,
            d=15,
            leg_h=12,
            top_h=4,
            top=p.BIRCH,
            left=p.OAK_M,
            right=p.WALNUT_D,
            leg_top=p.OAK_M,
            leg_left=p.WALNUT_D,
            leg_right=p.ESPRESSO,
            outline=p.COCOA_OUTLINE,
            mat_color=p.SAGE_D,
            mat_w=12,
        )
        dx, dy = desk_slots.center
        # Desk props: open book, mug, and warm brass lamp.
        interior.rect(dx - 6, dy - 2, 7, 4, p.CREAM)
        interior.line(dx - 3, dy - 2, dx - 3, dy + 1, p.OAK_M)
        interior.rect(dx + 1, dy - 3, 3, 3, p.BLUSH)
        interior.rect(dx + 6, dy - 8, 2, 7, p.WALNUT_D)
        interior.rect(dx + 4, dy - 11, 6, 4, p.TERRACOTTA)
        lamp_glow = p.LANTERN_GLOW if a.frame % 2 == 0 else p.WARM_GLOW
        interior.rect(dx + 5, dy - 9, 4, 2, lamp_glow)

        prefabs.iso_chair(
            interior,
            88,
            145,
            seat_w=11,
            seat_d=11,
            leg_h=5,
            back_h=9,
            top=p.BLUSH,
            left=p.ROSE,
            right=p.TERRACOTTA,
            back=p.TERRACOTTA,
            leg=p.WALNUT_D,
            outline=p.COCOA_OUTLINE,
            facing="nw",
        )

        # Side table & potted plants.
        prefabs.iso_side_table(
            interior,
            154,
            136,
            w=14,
            d=12,
            leg_h=10,
            top_h=3,
            top=p.BIRCH,
            left=p.OAK_M,
            right=p.WALNUT_D,
            leg_top=p.OAK_M,
            leg_left=p.WALNUT_D,
            leg_right=p.ESPRESSO,
            outline=p.COCOA_OUTLINE,
        )
        interior.rect(152, 120, 4, 5, p.TERRACOTTA)
        interior.rect(153, 121, 2, 3, lamp_glow)

        _draw_potted_plant(interior, 58, 144, p, tall=True)
        _draw_potted_plant(interior, 174, 148, p, tall=False)

        # Cozy beanbag + lounging chibi character in the center-front.
        seat_x, seat_y = prefabs.iso_beanbag(
            interior,
            118,
            152,
            body=p.LAVENDER,
            shade=p.PLUM_D,
            highlight=p.LILAC,
            outline=p.COCOA_OUTLINE,
            radius=13,
            height=9,
        )
        prefabs.avatar_character(
            interior,
            seat_x,
            seat_y + 4,
            _character_palette(p),
            state="lounging",
            frame=a.frame,
            frames=a.frames,
            facing="iso-se",
            hair_style="short",
            chibi=True,
            seed=a.seed,
            emit_metadata=False,
        )

    a.anchor("foot", _CX, _CY + _FLOOR_THICK + _RY, kind="ground")
    a.anchor("lamp", 86, 114, kind="light")
    a.hitbox("body", 42, 12, 156, 178)
