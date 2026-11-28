"""32-color cozy isometric train car cutaway diorama (`264x206`, `cozy-32`)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pixelforge import Asset, AssetSpec, prefabs

if TYPE_CHECKING:
    from styles.cozy_32_palette import Cozy32Palette

    from pixelforge.core.builder import Layer
    from pixelforge.core.prefabs.atmosphere import ClippedPane

SPEC = AssetSpec(
    id="cozy_train_iso",
    style_id="cozy-32",
    width=264,
    height=206,
    perspective="iso-2:1",
    states=("idle",),
    frames=4,
    fps=4,
    seed=753,
)

# Train car geometry constants (2:1 isometric, axis="right").
_CX = 132
_CY = 134
_LEN = 146
_WID = 68
_WALL_H = 56
_FLOOR_THICK = 10
_ROOF_H = 14

# Exact floor diamond corners matching `iso_vehicle_shell` (`axis="right"`).
_P_BACK = (93, 81)
_P_RIGHT = (239, 153)
_P_FRONT = (171, 187)
_P_LEFT = (25, 115)


def _lerp_pt(a_pt: tuple[int, int], b_pt: tuple[int, int], t: float) -> tuple[int, int]:
    return (round(a_pt[0] + (b_pt[0] - a_pt[0]) * t), round(a_pt[1] + (b_pt[1] - a_pt[1]) * t))


def _back_right_plane(
    u0: float, v0: float, u1: float, v1: float
) -> tuple[tuple[int, int], tuple[int, int], tuple[int, int]]:
    """Return `(p0, p1, p2)` on the long back-right carriage wall."""
    b0 = _lerp_pt(_P_BACK, _P_RIGHT, u0)
    b1 = _lerp_pt(_P_BACK, _P_RIGHT, u1)
    p0 = (b0[0], b0[1] - round(_WALL_H * (1.0 - v0)))
    p1 = (b1[0], b1[1] - round(_WALL_H * (1.0 - v0)))
    p2 = (b0[0], b0[1] - round(_WALL_H * (1.0 - v1)))
    return p0, p1, p2


def _character_palette(p: Cozy32Palette) -> prefabs.CharacterPalette:
    return prefabs.CharacterPalette(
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


def _draw_train_vista(pane: ClippedPane, p: Cozy32Palette, frame: int) -> None:
    """Draw passing countryside hills and drifting clouds inside carriage windows."""
    prefabs.sky_backdrop(pane, bands=(p.SKY_D, p.SKY_L, p.CLOUD))
    prefabs.clouds(pane, color=p.CLOUD, count=2, phase=frame * 0.25, seed=753)
    prefabs.horizon_silhouette(
        pane, color=p.MOSS_D, accent=p.SAGE_L, mode="hills", base_v=0.70, seed=753 + frame
    )


def _draw_undercarriage(layer: Layer, p: Cozy32Palette) -> None:
    """Draw isometric wheel bogies, underbody tank, and boarding steps."""
    # Front-left chassis face runs from `_P_LEFT` to `_P_FRONT` (2:1 iso slope).
    for bogie_t in (0.24, 0.76):
        bx, by = _lerp_pt(_P_LEFT, _P_FRONT, bogie_t)
        by += _FLOOR_THICK + 1
        # Sloped 2:1 iso bogie frame + twin flanged wheels.
        layer.polygon(
            ((bx - 10, by - 6), (bx + 10, by + 4), (bx + 10, by + 7), (bx - 10, by - 3)),
            p.ESPRESSO,
        )
        for dx, dy in ((-6, -2), (6, 4)):
            wx, wy = bx + dx, by + dy
            layer.ellipse(wx, wy, 4, 3, p.COCOA_OUTLINE, fill=True)
            layer.ellipse(wx, wy, 2, 2, p.PEBBLE, fill=True)
            layer.put(wx, wy, p.CLOUD)
        layer.line(bx - 8, by - 4, bx + 8, by + 4, p.PEBBLE)

    # Underbody battery/water tank in the middle.
    tx, ty = _lerp_pt(_P_LEFT, _P_FRONT, 0.50)
    layer.iso_box(
        tx,
        ty + _FLOOR_THICK + 5,
        16,
        10,
        7,
        top=p.SLATE_D,
        left=p.ESPRESSO,
        right=p.COCOA_OUTLINE,
        outline=p.COCOA_OUTLINE,
        anchor="bottom",
    )

    # Boarding steps at the front-right end.
    sx, sy = _lerp_pt(_P_FRONT, _P_RIGHT, 0.35)
    layer.iso_box(
        sx,
        sy + _FLOOR_THICK + 4,
        14,
        8,
        4,
        top=p.PEBBLE,
        left=p.SLATE_D,
        right=p.ESPRESSO,
        outline=p.COCOA_OUTLINE,
        anchor="bottom",
    )


def _draw_roof_trim(layer: Layer, p: Cozy32Palette) -> None:
    """Draw arched cutaway roof ribs and brass trim along the carriage roof."""
    for t in (0.04, 0.34, 0.66, 0.96):
        rx, ry = _lerp_pt(_P_BACK, _P_RIGHT, t)
        layer.line(rx, ry - _WALL_H, rx - 14, ry - _WALL_H - _ROOF_H, p.MOSS_D)
        layer.put(rx, ry - _WALL_H, p.HONEY)
    # Brass roof eave rail along the back-right wall top.
    layer.line(
        _P_BACK[0],
        _P_BACK[1] - _WALL_H,
        _P_RIGHT[0],
        _P_RIGHT[1] - _WALL_H,
        p.HONEY,
    )


def _draw_kitchenette(layer: Layer, p: Cozy32Palette, frame: int) -> None:
    """Draw compact kitchenette counter, sink, coffee pot, and overhead mug shelf."""
    # Base counter snug against back-left end wall.
    layer.iso_box(
        60,
        114,
        28,
        14,
        14,
        top=p.BIRCH,
        left=p.OAK_M,
        right=p.WALNUT_D,
        outline=p.COCOA_OUTLINE,
        anchor="bottom",
    )
    # Recessed sink basin + brass faucet.
    layer.polygon(((52, 98), (60, 94), (66, 97), (58, 101)), p.PEBBLE)
    layer.line(59, 95, 59, 91, p.HONEY)
    layer.put(60, 91, p.HONEY)

    # Espresso/kettle appliance + steaming mug on counter.
    layer.iso_box(
        70,
        106,
        7,
        6,
        7,
        top=p.TERRACOTTA,
        left=p.WALNUT_D,
        right=p.ESPRESSO,
        outline=p.COCOA_OUTLINE,
        anchor="bottom",
    )
    layer.rect(64, 98, 3, 3, p.CREAM)
    steam_dy = -(frame % 2)
    layer.put(65, 95 + steam_dy, p.CLOUD)

    # Overhead shelf on back-left end wall with colorful mugs & jars.
    sp0 = _lerp_pt(_P_LEFT, _P_BACK, 0.18)
    sp1 = _lerp_pt(_P_LEFT, _P_BACK, 0.82)
    layer.line(sp0[0], sp0[1] - 32, sp1[0], sp1[1] - 32, p.OAK_M)
    layer.line(sp0[0], sp0[1] - 31, sp1[0], sp1[1] - 31, p.WALNUT_D)
    for i, col in enumerate((p.TERRACOTTA, p.SAGE_L, p.BUTTER, p.SKY_L, p.BLUSH)):
        mx, my = _lerp_pt(sp0, sp1, 0.16 + i * 0.17)
        layer.rect(mx - 1, my - 36, 3, 4, col)


def _draw_windows_and_sconces(layer: Layer, p: Cozy32Palette, frame: int) -> None:
    """Draw twin scenic carriage windows with curtains and warm wall sconces."""
    for u0, u1 in ((0.12, 0.44), (0.56, 0.88)):
        wp0, wp1, wp2 = _back_right_plane(u0, 0.22, u1, 0.64)
        prefabs.iso_window(
            layer,
            wp0,
            wp1,
            wp2,
            frame=p.OAK_M,
            sky=p.SKY_L,
            sky_alt=p.CLOUD,
            mullion=p.CREAM,
            sill=p.BIRCH,
            cols=2,
            rows=1,
            glint=p.CLOUD,
            outline=p.COCOA_OUTLINE,
            scene=lambda pane, f=frame: _draw_train_vista(pane, p, f),
        )
        cp0, cp1, cp2 = _back_right_plane(u0 - 0.03, 0.16, u1 + 0.03, 0.72)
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
            open_ratio=0.55,
        )

    # Warm wall sconces between and beside the windows.
    glow = p.WARM_GLOW if frame % 2 == 0 else p.LANTERN_GLOW
    for u in (0.06, 0.50, 0.94):
        sx, sy = _lerp_pt(_P_BACK, _P_RIGHT, u)
        layer.rect(sx - 1, sy - 38, 3, 4, p.WALNUT_D)
        layer.rect(sx - 1, sy - 41, 3, 3, glow)


def render(a: Asset[Cozy32Palette]) -> None:
    """Render a high-density cozy cutaway train car diorama on a railway track."""
    p = a.pal
    with a.layer("track") as track:
        prefabs.iso_railway_track(
            track,
            _CX,
            _CY + 28,
            216,
            axis="right",
            rail_color=p.PEBBLE,
            rail_highlight=p.CLOUD,
            sleeper_color=p.WALNUT_D,
            ballast_color=p.SLATE_D,
            gauge=24,
            sleeper_step=10,
            outline=p.COCOA_OUTLINE,
        )

    with a.layer("car_shell") as shell:
        prefabs.iso_vehicle_shell(
            shell,
            _CX,
            _CY,
            _LEN,
            _WID,
            _WALL_H,
            axis="right",
            floor=p.OAK_L,
            wall_back=p.CREAM,
            wall_end=p.LINEN,
            roof_color=p.SAGE_D,
            roof_shade=p.MOSS_D,
            chassis_color=p.SLATE_D,
            floor_thickness=_FLOOR_THICK,
            roof_h=_ROOF_H,
            outline=p.COCOA_OUTLINE,
        )
        _draw_roof_trim(shell, p)
        _draw_undercarriage(shell, p)

    with a.layer("interior") as interior:
        _draw_windows_and_sconces(interior, p, a.frame)

        # Patterned runner rug down the carriage aisle.
        prefabs.iso_rug(
            interior,
            _CX + 6,
            _CY + 6,
            46,
            18,
            fill=p.TERRACOTTA,
            border=p.BUTTER,
            pattern=p.CREAM,
        )

        _draw_kitchenette(interior, p, a.frame)

        # Cozy lounge bunk/sofa against back-right wall under right window.
        seat_x, seat_y = prefabs.iso_sofa(
            interior,
            162,
            124,
            w=38,
            d=16,
            seat_h=6,
            back_h=10,
            arm_h=6,
            seats=2,
            top=p.BLUSH,
            left=p.ROSE,
            right=p.TERRACOTTA,
            back=p.TERRACOTTA,
            outline=p.COCOA_OUTLINE,
            facing="sw",
        )

        # Chibi passenger seated on the lounge using a glowing laptop.
        prefabs.avatar_character(
            interior,
            seat_x + 2,
            seat_y + 4,
            _character_palette(p),
            state="idle",
            frame=a.frame,
            frames=a.frames,
            facing="iso-sw",
            hair_style="ponytail",
            seated=True,
            chibi=True,
            seed=a.seed,
            emit_metadata=False,
        )
        # Laptop resting on passenger's lap with animated screen glow.
        interior.rect(seat_x - 6, seat_y - 2, 7, 3, p.SLATE_D)
        interior.rect(seat_x - 7, seat_y - 6, 6, 4, p.PEBBLE)
        interior.rect(
            seat_x - 6,
            seat_y - 5,
            4,
            2,
            p.SKY_L if a.frame % 2 == 0 else p.CLOUD,
        )

        # Side table with warm lamp & steaming mug.
        table_slots = prefabs.iso_side_table(
            interior,
            122,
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
        tx, ty = table_slots.center
        lamp_glow = p.WARM_GLOW if a.frame % 2 == 0 else p.LANTERN_GLOW
        interior.rect(tx - 2, ty - 7, 4, 4, p.TERRACOTTA)
        interior.rect(tx - 1, ty - 5, 2, 2, lamp_glow)
        interior.rect(tx + 3, ty - 2, 3, 3, p.CREAM)

        # Potted plant near the right end of the car.
        interior.rect(200, 142, 6, 6, p.TERRACOTTA)
        interior.ellipse(203, 139, 5, 4, p.SAGE_D, fill=True)
        interior.ellipse(202, 137, 4, 3, p.SAGE_L, fill=True)
        interior.put(201, 136, p.MINT)

    a.anchor("foot", _CX, _CY + 44, kind="ground")
    a.anchor("lamp", 122, 118, kind="light")
    a.hitbox("body", 18, 14, 228, 182)
