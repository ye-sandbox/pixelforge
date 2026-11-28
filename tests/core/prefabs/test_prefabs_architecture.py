"""Hermetic tests for architectural room geometry, floor zones, openings, and partitions."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pytest

from pixelforge import Asset, prefabs


def test_iso_room_geometry_projections_and_spill(make_asset: Callable[..., Asset]) -> None:
    """Verify `IsoRoomGeometry` wall planes, floor points, non-clipping bounds, and spill."""
    asset = make_asset(width=120, height=100)
    p = asset.pal
    room = prefabs.iso_room_shell(
        asset,
        60,
        70,
        40,
        20,
        36,
        floor=p.FLOOR,
        left_wall=p.WALL_L,
        right_wall=p.WALL_R,
        outline=p.INK,
    )
    assert room.lighting_angle == "top-left"
    assert room.floor_point(0.0, 0.0) == (60, 50)
    assert room.floor_point(1.0, 0.0) == (100, 70)
    assert room.floor_point(0.0, 1.0) == (20, 70)
    assert room.floor_point(0.5, 0.5) == (60, 70)

    lp0, lp1, lp2 = room.left_wall_plane(0.25, 0.25, 0.75, 0.75)
    assert lp0[0] >= room.left_x and lp1[0] <= room.cx
    assert lp2[1] <= room.cy

    rp0, rp1, rp2 = room.right_wall_plane(0.2, 0.2, 0.8, 0.8)
    assert rp0[0] >= room.cx and rp1[0] <= room.right_x
    assert rp2[1] <= room.cy

    clamped_l = room.left_wall_plane(-0.5, -0.5, 1.5, 1.5)
    assert clamped_l == room.left_wall_plane(0.0, 0.0, 1.0, 1.0)

    with pytest.raises(ValueError, match="Invalid left wall sub-region"):
        room.left_wall_plane(0.5, 0.2, 0.5, 0.8)

    spill_tl = room.window_spill_quad(0.2, 0.8, wall="left", depth=0.4)
    spill_tr = prefabs.IsoRoomGeometry(
        cx=60, cy=70, hw=40, hh=20, wall_h=36, lighting_angle="top-right"
    ).window_spill_quad(0.2, 0.8, wall="left", depth=0.4)
    assert spill_tl[2] != spill_tr[2]

    right_spill = room.window_spill_quad(0.2, 0.8, wall="right", depth=0.4)
    assert all(0 <= pt[0] < 120 and 0 <= pt[1] < 100 for pt in right_spill)


def test_iso_room_geometry_wall_box_center() -> None:
    """Verify `wall_box_center` places furniture flush against left/right walls at `margin`."""
    room = prefabs.IsoRoomGeometry(cx=160, cy=136, hw=112, hh=56, wall_h=74)

    rx, ry = room.wall_box_center("right", 74, 28, 19, along=0.0, margin=1, corner_margin=4)
    assert (rx, ry) == (186, 89)

    lx, ly = room.wall_box_center("left", 28, 74, 19, along=0.0, margin=1, corner_margin=4)
    assert (lx, ly) == (134, 89)

    r_start = room.wall_box_center("right", 40, 20, 0, along=0.0, margin=2, corner_margin=4)
    r_mid = room.wall_box_center("right", 40, 20, 0, along=0.5, margin=2, corner_margin=4)
    r_end = room.wall_box_center("right", 40, 20, 0, along=1.0, margin=2, corner_margin=4)
    assert r_start[0] < r_mid[0] < r_end[0]
    assert r_start[1] < r_mid[1] < r_end[1]

    for wall, w, d, pt in (
        ("right", 40, 20, r_mid),
        ("left", 20, 40, room.wall_box_center("left", 20, 40, 0, along=0.5, margin=3)),
    ):
        tx = round(pt[0] - (w - d) * 0.5)
        ty = round(pt[1] - (w // 2 + d // 2) * 0.5)
        if wall == "right":
            wall_y = room.apex_y + (tx - room.cx) * 0.5
            assert abs((ty - wall_y) - 2.0) <= 0.5
        else:
            wall_y = room.apex_y + (room.cx - tx) * 0.5
            assert abs((ty - wall_y) - 3.0) <= 0.5

    assert room.wall_box_center("right", 40, 20, 18, along=0.5, margin=2) == (
        r_mid[0],
        r_mid[1] - 18,
    )

    oversized = room.wall_box_center("left", 20, 140, 10, along=0.25, margin=2, corner_margin=8)
    assert oversized[0] < room.cx

    with pytest.raises(ValueError, match="Unsupported wall side"):
        room.wall_box_center("front", 20, 20, 10)  # type: ignore[arg-type]


def test_front_door_renders_vision_glass(make_asset: Callable[..., Asset]) -> None:
    """Verify `front_door` renders frame, panel, vision glass, and handle."""
    asset = make_asset(48, 64)
    p = asset.pal
    prefabs.front_door(
        asset,
        8,
        16,
        18,
        34,
        frame=p.WOOD_D,
        panel=p.WOOD_M,
        recess=p.WOOD_D,
        handle=p.SUN,
        outline=p.INK,
        window=p.SKY,
        threshold=p.METAL_D,
    )
    assert np.any(asset.root_surface.data[16:50, 8:26] == p.SKY)


def test_subroom_and_partition_plane_mount_wall_prefabs(
    make_asset: Callable[..., Asset],
) -> None:
    """Verify `subroom()` and `partition_plane()` mount wall prefabs cleanly."""
    asset = make_asset(180, 140)
    p = asset.pal
    geom = prefabs.iso_room_shell(
        asset,
        90,
        96,
        64,
        32,
        40,
        floor=p.FLOOR,
        left_wall=p.WALL_L,
        right_wall=p.WALL_R,
        outline=p.INK,
    )

    sub_left = geom.subroom(0.0, 0.0, 0.5, 1.0)
    assert sub_left.floor_point(0.0, 0.0) == geom.floor_point(0.0, 0.0)
    assert sub_left.floor_point(1.0, 0.0) == geom.floor_point(0.5, 0.0)
    assert sub_left.floor_point(0.0, 1.0) == geom.floor_point(0.0, 1.0)
    assert sub_left.floor_point(1.0, 1.0) == geom.floor_point(0.5, 1.0)

    assert geom.partition_plane("left", 0.0) == geom.left_wall_plane()
    assert geom.partition_plane("right", 0.0) == geom.right_wall_plane()

    part = geom.partition_plane("left", 0.5, u0=0.05, v0=0.0, u1=0.95, v1=1.0)
    prefabs.iso_partition_wall(
        asset,
        geom,
        "left",
        0.5,
        u0=0.05,
        u1=0.95,
        face=p.WALL_L,
        cap=p.METAL_H,
        side=p.WALL_R,
        baseboard=(p.WOOD_M, p.WOOD_D),
        outline=p.INK,
    )
    door_plane = geom.partition_plane("left", 0.5, u0=0.15, v0=0.25, u1=0.38, v1=1.0)
    prefabs.iso_door(
        asset,
        *door_plane,
        frame=p.WOOD_D,
        panel=p.WOOD_M,
        handle=p.SUN,
        outline=p.INK,
    )
    panel_plane = geom.partition_plane("left", 0.5, u0=0.45, v0=0.22, u1=0.65, v1=0.58)
    prefabs.wall_panel(
        asset, *panel_plane, frame=p.METAL_D, recess=p.FLOOR_D, slot=p.METAL_M, status_led=p.LED
    )
    poster_plane = geom.partition_plane("left", 0.5, u0=0.70, v0=0.20, u1=0.86, v1=0.55)
    prefabs.wall_poster(asset, *poster_plane, border=p.INK, fill=p.SKY, accent=p.SUN)
    outlet_plane = geom.partition_plane("left", 0.5, u0=0.46, v0=0.75, u1=0.54, v1=0.88)
    prefabs.wall_outlet(asset, *outlet_plane, plate=p.METAL_H, socket=p.INK, outline=p.INK)

    assert len(part) == 3
    assert np.any(asset.root_surface.data == p.LED)
    assert np.any(asset.root_surface.data == p.SUN)

    with pytest.raises(ValueError, match="Invalid subroom bounds"):
        geom.subroom(0.5, 0.0, 0.5, 1.0)
    with pytest.raises(ValueError, match="Invalid left wall sub-region"):
        geom.partition_plane("left", 0.5, u0=0.8, u1=0.2)


def test_floor_zones_thresholds_partitions_pillars_and_molding(
    make_asset: Callable[..., Asset],
) -> None:
    """Verify floor zones, thresholds, arched/glass partitions, pillars, and wall moldings."""
    asset = make_asset(180, 140)
    p = asset.pal
    geom = prefabs.iso_room_shell(
        asset,
        90,
        96,
        64,
        32,
        40,
        floor=p.FLOOR,
        left_wall=p.WALL_L,
        right_wall=p.WALL_R,
        outline=p.INK,
    )

    prefabs.iso_floor_zone(
        asset,
        geom,
        0.0,
        0.0,
        0.5,
        0.5,
        fill=p.WOOD_M,
        alt=p.WOOD_D,
        pattern_color=p.WOOD_L,
        mode="planks",
        step=8,
    )
    prefabs.iso_floor_zone(
        asset,
        geom,
        0.5,
        0.0,
        1.0,
        0.5,
        fill=p.METAL_D,
        alt=p.FLOOR_D,
        pattern_color=p.METAL_M,
        mode="tiles",
        step=8,
    )
    prefabs.iso_floor_zone(
        asset,
        geom,
        0.0,
        0.5,
        0.5,
        1.0,
        fill=p.FLOOR,
        pattern_color=p.SKY,
        mode="carpet",
        border=p.SUN,
    )
    prefabs.iso_floor_zone(
        asset,
        geom,
        0.5,
        0.5,
        1.0,
        1.0,
        fill=p.FLOOR_D,
        mode="grid",
        pattern_color=p.WALL_R,
        step=8,
    )
    prefabs.iso_floor_threshold(
        asset,
        geom,
        "left",
        0.5,
        (0.05, 0.95),
        fill=p.METAL_H,
        highlight=p.SUN,
        outline=p.INK,
    )
    prefabs.iso_floor_threshold(
        asset,
        geom,
        "right",
        0.5,
        (0.05, 0.95),
        fill=p.WOOD_L,
        outline=p.INK,
    )

    prefabs.iso_partition_wall(
        asset,
        geom,
        "left",
        0.5,
        u0=0.0,
        u1=0.6,
        face=p.WALL_L,
        cap=p.METAL_H,
        height=24,
        doorway=(0.30, 0.70),
        doorway_style="arch",
        outline=p.INK,
    )
    prefabs.iso_glass_partition(
        asset,
        geom,
        "right",
        0.5,
        u0=0.1,
        u1=0.9,
        frame=p.METAL_D,
        glass=p.SKY,
        glint=p.CLOUD,
        mullion=p.METAL_H,
        cols=3,
        rows=2,
        kickplate=p.FLOOR_D,
        outline=p.INK,
    )
    px, py = geom.floor_point(0.5, 0.5)
    prefabs.iso_pillar(
        asset,
        px,
        py - 32,
        w=8,
        d=8,
        h=32,
        top=p.METAL_H,
        left=p.METAL_M,
        right=p.METAL_D,
        cap_color=p.SUN,
        base_color=p.INK,
        outline=p.INK,
    )
    prefabs.wall_molding(
        asset,
        *geom.right_wall_plane(0.05, 0.0, 0.95, 1.0),
        primary=p.WOOD_L,
        highlight=p.CLOUD,
        shadow=p.WOOD_D,
        style="wainscot",
    )
    prefabs.wall_molding(
        asset,
        *geom.left_wall_plane(0.05, 0.0, 0.95, 1.0),
        primary=p.WOOD_M,
        style="crown",
    )

    assert np.any(asset.root_surface.data == p.SKY)
    assert np.any(asset.root_surface.data == p.SUN)
    assert np.any(asset.root_surface.data == p.WOOD_L)

    second = make_asset(180, 140)
    sp = second.pal
    sgeom = prefabs.iso_room_shell(
        second,
        90,
        96,
        64,
        32,
        40,
        floor=sp.FLOOR,
        left_wall=sp.WALL_L,
        right_wall=sp.WALL_R,
        outline=sp.INK,
    )
    prefabs.iso_floor_zone(second, sgeom, 0.0, 0.0, 0.5, 0.5, fill=sp.WOOD_M, alt=sp.WOOD_D)
    first_check = make_asset(180, 140)
    fp = first_check.pal
    fgeom = prefabs.iso_room_shell(
        first_check,
        90,
        96,
        64,
        32,
        40,
        floor=fp.FLOOR,
        left_wall=fp.WALL_L,
        right_wall=fp.WALL_R,
        outline=fp.INK,
    )
    prefabs.iso_floor_zone(first_check, fgeom, 0.0, 0.0, 0.5, 0.5, fill=fp.WOOD_M, alt=fp.WOOD_D)
    assert np.array_equal(second.root_surface.data, first_check.root_surface.data)


def test_iso_portal_door_and_window_prefabs(make_asset: Callable[..., Asset]) -> None:
    """Verify `iso_portal_door`, `iso_room_window`, arched, and porthole window prefabs."""
    asset = make_asset(200, 140)
    p = asset.pal
    room = prefabs.iso_room_shell(
        asset,
        100,
        100,
        72,
        36,
        48,
        floor=p.FLOOR,
        left_wall=p.WALL_L,
        right_wall=p.WALL_R,
        outline=p.INK,
    )

    door_pt = prefabs.iso_portal_door(
        asset,
        room,
        "left",
        u0=0.70,
        u1=0.90,
        v0=0.25,
        v1=1.0,
        frame=p.WOOD_D,
        panel=p.WOOD_M,
        recess=p.WOOD_D,
        handle=p.SUN,
        outline=p.INK,
        window=p.SKY,
        threshold=p.METAL_D,
        anchor_name="portal_left",
    )
    assert asset.root_surface.get(*door_pt) != 255
    assert any(a.name == "portal_left" and (a.x, a.y) == door_pt for a in asset.anchors)

    right_door_pt = prefabs.iso_portal_door(
        asset,
        room,
        "right",
        u0=0.72,
        u1=0.90,
        v0=0.25,
        v1=1.0,
        frame=p.WOOD_D,
        panel=p.WOOD_M,
        outline=p.INK,
    )
    assert asset.root_surface.get(*right_door_pt) != 255

    win_plane = prefabs.iso_room_window(
        asset,
        room,
        "left",
        u0=0.18,
        u1=0.52,
        v0=0.18,
        v1=0.62,
        frame=p.METAL_M,
        sky=p.SKY,
        outline=p.INK,
        mullion=p.METAL_D,
        sill=p.METAL_H,
        glint=p.CLOUD,
        blinds_slat=p.CLOUD,
        blinds_shadow=p.METAL_D,
        curtain_fabric=p.WALL_R,
        curtain_rod=p.METAL_H,
        spill_color=p.CLOUD,
        spill_secondary=p.FLOOR_D,
    )
    assert len(win_plane) == 3

    arch_p0, arch_p1, arch_p2 = room.right_wall_plane(0.12, 0.20, 0.34, 0.62)
    prefabs.iso_arched_window(
        asset,
        arch_p0,
        arch_p1,
        arch_p2,
        frame=p.WOOD_M,
        sky=p.SKY,
        sky_alt=p.CLOUD,
        outline=p.INK,
        mullion=p.WOOD_D,
        sill=p.WOOD_L,
        glint=p.CLOUD,
    )

    port_p0, port_p1, port_p2 = room.right_wall_plane(0.42, 0.22, 0.62, 0.56)
    prefabs.iso_porthole_window(
        asset,
        port_p0,
        port_p1,
        port_p2,
        frame=p.METAL_H,
        sky=p.SKY,
        sky_alt=p.CLOUD,
        outline=p.INK,
        rivet=p.SUN,
        glint=p.CLOUD,
    )

    assert np.any(asset.root_surface.data == p.SKY)
    assert np.any(asset.root_surface.data == p.SUN)
    assert np.any(asset.root_surface.data == p.CLOUD)

    with pytest.raises(ValueError, match="Unsupported wall side"):
        prefabs.iso_portal_door(asset, room, "front", frame=p.WOOD_D, panel=p.WOOD_M)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Unsupported wall side"):
        prefabs.iso_room_window(asset, room, "front", frame=p.METAL_M, sky=p.SKY)  # type: ignore[arg-type]


def test_iso_room_shell_cutaway_slabs_and_surface_maps(make_asset: Callable[..., Asset]) -> None:
    """Verify `wall_thickness` and `floor_thickness` render cutaway slabs and propagate maps."""
    from pixelforge.core.types import TRANSPARENT_INDEX, AssetSpec

    asset_plain = make_asset(width=140, height=120)
    p = asset_plain.pal
    prefabs.iso_room_shell(
        asset_plain,
        70,
        70,
        32,
        16,
        28,
        floor=p.FLOOR,
        left_wall=p.WALL_L,
        right_wall=p.WALL_R,
        outline=p.INK,
    )
    # No slab below front corner when floor_thickness == 0
    assert asset_plain.get(70, 88) == TRANSPARENT_INDEX

    asset_slab = Asset(
        AssetSpec(
            id="slab_probe",
            style_id=asset_plain.style.id,
            perspective="iso-2:1",
            width=140,
            height=120,
        ),
        asset_plain.style,
        track_maps=True,
    )
    ps = asset_slab.pal
    prefabs.iso_room_shell(
        asset_slab,
        70,
        70,
        32,
        16,
        28,
        floor=ps.FLOOR,
        left_wall=ps.WALL_L,
        right_wall=ps.WALL_R,
        outline=ps.INK,
        wall_thickness=6,
        floor_thickness=8,
        slab_top=ps.WOOD_L,
        slab_left=ps.WOOD_M,
        slab_right=ps.WOOD_D,
    )

    # Floor slab extends downward by floor_thickness=8 below (70, 86)
    assert asset_slab.get(60, 86) == ps.WOOD_M
    assert asset_slab.get(80, 86) == ps.WOOD_D
    assert asset_slab.get(70, 94) == ps.INK

    # Wall top cap extends above left wall top (e.g. around x=54, y=33)
    assert np.any(asset_slab.root_surface.data == ps.WOOD_L)

    maps = asset_slab.root_surface.maps
    assert maps is not None
    # Wall top cap has higher height than floor slab
    top_cap_h = float(maps.height_data[asset_slab.root_surface.data == ps.WOOD_L].mean())
    floor_slab_h = float(maps.height_data[asset_slab.root_surface.data == ps.WOOD_M].mean())
    assert top_cap_h > floor_slab_h


def test_round_room_vehicle_shell_and_railway_track(make_asset: Callable[..., Asset]) -> None:
    """Verify `iso_round_room_shell`, `iso_vehicle_shell`, and `iso_railway_track`."""
    asset = make_asset(width=140, height=120)
    p = asset.pal
    prefabs.iso_round_room_shell(
        asset,
        70,
        72,
        24,
        22,
        floor=p.FLOOR,
        wall=p.WALL_L,
        wall_shade=p.WALL_R,
        floor_thickness=4,
        wall_thickness=3,
        slab_top=p.WOOD_L,
        slab_side=p.WOOD_D,
        baseboard=p.WOOD_M,
        outline=p.INK,
    )
    assert np.any(asset.root_surface.data == p.FLOOR)
    assert np.any(asset.root_surface.data == p.WALL_L)
    assert np.any(asset.root_surface.data == p.WOOD_L)

    veh = make_asset(width=140, height=120)
    pv = veh.pal
    geom = prefabs.iso_vehicle_shell(
        veh,
        70,
        66,
        56,
        28,
        22,
        axis="right",
        floor=pv.FLOOR,
        wall_back=pv.WALL_L,
        wall_end=pv.WALL_R,
        roof_color=pv.WOOD_M,
        roof_shade=pv.WOOD_D,
        chassis_color=pv.METAL_D,
        floor_thickness=4,
        roof_h=6,
        outline=pv.INK,
    )
    assert geom.wall_h == 22
    assert np.any(veh.root_surface.data == pv.FLOOR)
    assert np.any(veh.root_surface.data == pv.WOOD_M)
    assert np.any(veh.root_surface.data == pv.METAL_D)

    trk = make_asset(width=120, height=80)
    pt = trk.pal
    prefabs.iso_railway_track(
        trk,
        60,
        44,
        64,
        axis="left",
        rail_color=pt.METAL_M,
        rail_highlight=pt.METAL_H,
        sleeper_color=pt.WOOD_M,
        ballast_color=pt.WOOD_D,
        outline=pt.INK,
    )
    assert np.any(trk.root_surface.data == pt.METAL_M)
    assert np.any(trk.root_surface.data == pt.WOOD_M)
    assert np.any(trk.root_surface.data == pt.WOOD_D)
