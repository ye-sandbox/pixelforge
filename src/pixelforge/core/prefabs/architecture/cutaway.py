"""Curved round room, vehicle cutaway shells, and railway track prefabs."""

from __future__ import annotations

import math
from contextlib import nullcontext
from typing import Literal

from pixelforge.core.builder import Asset, Layer
from pixelforge.core.prefabs.architecture.room import IsoRoomGeometry
from pixelforge.core.surface_maps import (
    NORMAL_ISO_LEFT,
    NORMAL_ISO_RIGHT,
    NORMAL_ISO_TOP,
    normalize_normal,
)
from pixelforge.core.types import LightingAngle

Canvas = Asset | Layer


def iso_round_room_shell(
    target: Canvas,
    cx: int | float,
    cy: int | float,
    radius: int,
    wall_h: int,
    *,
    floor: int,
    wall: int,
    wall_shade: int | None = None,
    floor_thickness: int = 0,
    wall_thickness: int = 0,
    slab_top: int | None = None,
    slab_side: int | None = None,
    baseboard: int | None = None,
    outline: int | None = None,
    ry: int | None = None,
) -> None:
    """Draw a 2:1 isometric circular/elliptical cutaway room shell."""
    irx = max(4, int(radius))
    iry = max(2, irx // 2) if ry is None else max(2, int(ry))
    iwall_h = max(2, int(wall_h))
    ift = max(0, int(floor_thickness))
    iwt = max(0, int(wall_thickness))
    icx = round(cx)
    icy = round(cy)
    maps = target.surface.maps

    if ift > 0:
        skirt_c = wall if slab_side is None else slab_side
        with maps.height_scope(float(ift) * 0.5) if maps is not None else nullcontext():
            for dx in range(-irx, irx + 1):
                ratio = dx / float(irx)
                dy = round(iry * math.sqrt(max(0.0, 1.0 - ratio * ratio)))
                if maps is not None:
                    nx = ratio * 0.85
                    ny = -0.15
                    nz = math.sqrt(max(0.05, 1.0 - nx * nx - ny * ny))
                    with maps.normal_scope(normalize_normal(nx, ny, nz)):
                        target.line(icx + dx, icy + dy, icx + dx, icy + dy + ift, skirt_c)
                else:
                    target.line(icx + dx, icy + dy, icx + dx, icy + dy + ift, skirt_c)
        if outline is not None:
            target.line(icx - irx, icy, icx - irx, icy + ift, outline)
            target.line(icx + irx, icy, icx + irx, icy + ift, outline)
            target.arc(icx, icy + ift, irx, 0.0, 180.0, outline, rx=irx, ry=iry)

    # Curved back wall (upper semicircle extruded upward by iwall_h).
    shade_cutoff = max(1, irx // 3)
    with (
        maps.height_scope(float(ift) + float(iwall_h) * 0.5) if maps is not None else nullcontext()
    ):
        for dx in range(-irx, irx + 1):
            ratio = dx / float(irx)
            dy = round(iry * math.sqrt(max(0.0, 1.0 - ratio * ratio)))
            col_c = wall_shade if (wall_shade is not None and dx >= shade_cutoff) else wall
            if maps is not None:
                nx = -ratio * 0.75
                ny = -0.2
                nz = math.sqrt(max(0.05, 1.0 - nx * nx - ny * ny))
                with maps.normal_scope(normalize_normal(nx, ny, nz)):
                    target.line(icx + dx, icy - dy - iwall_h, icx + dx, icy - dy, col_c)
            else:
                target.line(icx + dx, icy - dy - iwall_h, icx + dx, icy - dy, col_c)

    # Optional wall thickness rim cap.
    if iwt > 0:
        cap_c = floor if slab_top is None else slab_top
        with (
            maps.normal_scope(NORMAL_ISO_TOP) if maps is not None else nullcontext(),
            maps.height_scope(float(ift + iwall_h)) if maps is not None else nullcontext(),
        ):
            for dx in range(-(irx + iwt), irx + iwt + 1):
                outer_r = float(irx + iwt)
                outer_ry = float(iry + max(1, iwt // 2))
                oy = round(outer_ry * math.sqrt(max(0.0, 1.0 - (dx / outer_r) ** 2)))
                if abs(dx) <= irx:
                    iy = round(iry * math.sqrt(max(0.0, 1.0 - (dx / float(irx)) ** 2)))
                else:
                    iy = 0
                target.line(icx + dx, icy - oy - iwall_h, icx + dx, icy - iy - iwall_h, cap_c)
        if outline is not None:
            target.arc(
                icx,
                icy - iwall_h,
                irx + iwt,
                180.0,
                360.0,
                outline,
                rx=irx + iwt,
                ry=iry + max(1, iwt // 2),
            )
            target.line(icx - irx - iwt, icy - iwall_h, icx - irx - iwt, icy, outline)
            target.line(icx + irx + iwt, icy - iwall_h, icx + irx + iwt, icy, outline)
    elif outline is not None:
        target.arc(icx, icy - iwall_h, irx, 180.0, 360.0, outline, rx=irx, ry=iry)
        target.line(icx - irx, icy - iwall_h, icx - irx, icy, outline)
        target.line(icx + irx, icy - iwall_h, icx + irx, icy, outline)

    # Floor ellipse on top of skirt and inside back wall.
    with (
        maps.normal_scope(NORMAL_ISO_TOP) if maps is not None else nullcontext(),
        maps.height_scope(float(ift)) if maps is not None else nullcontext(),
    ):
        target.ellipse(icx, icy, irx, iry, floor, fill=True)
    if baseboard is not None:
        target.arc(icx, icy, irx, 180.0, 360.0, baseboard, rx=irx, ry=iry)
    if outline is not None and ift == 0:
        target.arc(icx, icy, irx, 0.0, 180.0, outline, rx=irx, ry=iry)


def iso_vehicle_shell(
    target: Canvas,
    cx: int | float,
    cy: int | float,
    length: int,
    width: int,
    wall_h: int,
    *,
    axis: Literal["left", "right"] = "right",
    floor: int,
    wall_back: int,
    wall_end: int,
    roof_color: int,
    roof_shade: int | None = None,
    chassis_color: int | None = None,
    floor_thickness: int = 4,
    roof_h: int = 8,
    outline: int | None = None,
) -> IsoRoomGeometry:
    """Draw a 2:1 isometric cutaway vehicle cabin (train car / camper) shell."""
    if axis not in ("left", "right"):
        msg = f"Unsupported iso_vehicle_shell axis: {axis!r}"
        raise ValueError(msg)
    il = max(8, int(length))
    iw = max(6, int(width))
    iwall_h = max(4, int(wall_h))
    ift = max(0, int(floor_thickness))
    iroof_h = max(0, int(roof_h))
    icx = round(cx)
    icy = round(cy)
    maps = target.surface.maps

    # Rectangular 2:1 iso floor diamond corners.
    hx_l = il // 2
    hy_l = max(1, hx_l // 2)
    hx_w = iw // 2
    hy_w = max(1, hx_w // 2)

    if axis == "right":
        p_back = (icx - hx_l + hx_w, icy - hy_l - hy_w)
        p_right = (icx + hx_l + hx_w, icy + hy_l - hy_w)
        p_front = (icx + hx_l - hx_w, icy + hy_l + hy_w)
        p_left = (icx - hx_l - hx_w, icy - hy_l + hy_w)
    else:
        p_back = (icx + hx_l - hx_w, icy - hy_l - hy_w)
        p_left = (icx - hx_l - hx_w, icy + hy_l - hy_w)
        p_front = (icx - hx_l + hx_w, icy + hy_l + hy_w)
        p_right = (icx + hx_l + hx_w, icy - hy_l + hy_w)

    # Chassis / underbody slab.
    if ift > 0:
        slab_c = wall_end if chassis_color is None else chassis_color
        with maps.height_scope(float(ift) * 0.5) if maps is not None else nullcontext():
            with maps.normal_scope(NORMAL_ISO_LEFT) if maps is not None else nullcontext():
                target.polygon(
                    (p_left, p_front, (p_front[0], p_front[1] + ift), (p_left[0], p_left[1] + ift)),
                    slab_c,
                )
            with maps.normal_scope(NORMAL_ISO_RIGHT) if maps is not None else nullcontext():
                target.polygon(
                    (
                        p_front,
                        p_right,
                        (p_right[0], p_right[1] + ift),
                        (p_front[0], p_front[1] + ift),
                    ),
                    slab_c,
                )

    # Floor surface.
    with (
        maps.normal_scope(NORMAL_ISO_TOP) if maps is not None else nullcontext(),
        maps.height_scope(float(ift)) if maps is not None else nullcontext(),
    ):
        target.polygon((p_back, p_right, p_front, p_left), floor)

    # Back-left and back-right cutaway walls.
    with (
        maps.height_scope(float(ift) + float(iwall_h) * 0.5) if maps is not None else nullcontext()
    ):
        with maps.normal_scope(NORMAL_ISO_RIGHT) if maps is not None else nullcontext():
            target.polygon(
                (
                    p_left,
                    p_back,
                    (p_back[0], p_back[1] - iwall_h),
                    (p_left[0], p_left[1] - iwall_h),
                ),
                wall_back if axis == "right" else wall_end,
            )
        with maps.normal_scope(NORMAL_ISO_LEFT) if maps is not None else nullcontext():
            target.polygon(
                (
                    p_back,
                    p_right,
                    (p_right[0], p_right[1] - iwall_h),
                    (p_back[0], p_back[1] - iwall_h),
                ),
                wall_end if axis == "right" else wall_back,
            )

    # Curved cutaway roof ridge along the back wall.
    if iroof_h > 0:
        r_mid = roof_color if roof_shade is None else roof_shade
        with (
            maps.normal_scope(NORMAL_ISO_TOP) if maps is not None else nullcontext(),
            maps.height_scope(float(ift + iwall_h + iroof_h))
            if maps is not None
            else nullcontext(),
        ):
            if axis == "right":
                roof_pts = (
                    (p_left[0], p_left[1] - iwall_h),
                    (p_back[0], p_back[1] - iwall_h),
                    (p_right[0], p_right[1] - iwall_h),
                    (p_right[0] - hx_w // 2, p_right[1] - iwall_h - iroof_h),
                    (p_back[0], p_back[1] - iwall_h - iroof_h),
                    (p_left[0] + hx_w // 2, p_left[1] - iwall_h - iroof_h),
                )
            else:
                roof_pts = (
                    (p_left[0], p_left[1] - iwall_h),
                    (p_back[0], p_back[1] - iwall_h),
                    (p_right[0], p_right[1] - iwall_h),
                    (p_right[0] - hx_w // 2, p_right[1] - iwall_h - iroof_h),
                    (p_back[0], p_back[1] - iwall_h - iroof_h),
                    (p_left[0] + hx_w // 2, p_left[1] - iwall_h - iroof_h),
                )
            target.polygon(roof_pts, roof_color)
            target.line(
                p_left[0],
                p_left[1] - iwall_h,
                p_back[0],
                p_back[1] - iwall_h,
                r_mid,
            )

    if outline is not None:
        target.line(p_left[0], p_left[1] + ift, p_front[0], p_front[1] + ift, outline)
        target.line(p_front[0], p_front[1] + ift, p_right[0], p_right[1] + ift, outline)
        target.line(p_left[0], p_left[1] - iwall_h, p_left[0], p_left[1] + ift, outline)
        target.line(p_right[0], p_right[1] - iwall_h, p_right[0], p_right[1] + ift, outline)

    resolved_lighting: LightingAngle = (
        target.style.lighting_angle if isinstance(target, Asset) else "top-left"
    )
    return IsoRoomGeometry(
        cx=icx,
        cy=icy,
        hw=max(hx_l, hx_w),
        hh=max(hy_l, hy_w),
        wall_h=iwall_h,
        lighting_angle=resolved_lighting,
    )


def iso_railway_track(
    target: Canvas,
    cx: int | float,
    cy: int | float,
    length: int,
    *,
    axis: Literal["left", "right"] = "right",
    rail_color: int,
    rail_highlight: int | None = None,
    sleeper_color: int,
    ballast_color: int | None = None,
    gauge: int = 12,
    sleeper_step: int = 8,
    outline: int | None = None,
) -> None:
    """Draw a 2:1 isometric railway track with ballast, wooden sleepers, and twin rails."""
    if axis not in ("left", "right"):
        msg = f"Unsupported iso_railway_track axis: {axis!r}"
        raise ValueError(msg)
    il = max(4, int(length))
    ig = max(4, int(gauge))
    istep = max(3, int(sleeper_step))
    icx = round(cx)
    icy = round(cy)
    maps = target.surface.maps

    # Track direction vector along 2:1 iso axis.
    dir_x = 1 if axis == "right" else -1
    hx = il // 2
    hy = max(1, hx // 2)
    sx, sy = icx - dir_x * hx, icy - hy
    ex, ey = icx + dir_x * hx, icy + hy

    # Cross-track vector (perpendicular in 2:1 iso plane).
    cross_x = -dir_x
    half_g_x = ig // 2
    half_g_y = max(1, half_g_x // 2)
    bed_x = half_g_x + 4
    bed_y = max(2, bed_x // 2)

    with (
        maps.normal_scope(NORMAL_ISO_TOP) if maps is not None else nullcontext(),
        maps.height_scope(0.0) if maps is not None else nullcontext(),
    ):
        if ballast_color is not None:
            target.polygon(
                (
                    (sx - cross_x * bed_x, sy - bed_y),
                    (sx + cross_x * bed_x, sy + bed_y),
                    (ex + cross_x * bed_x, ey + bed_y),
                    (ex - cross_x * bed_x, ey - bed_y),
                ),
                ballast_color,
            )

        # Sleepers spaced along track.
        sl_x = half_g_x + 2
        sl_y = max(1, sl_x // 2)
        n_sleepers = max(1, il // istep)
        for i in range(n_sleepers + 1):
            t = i / float(max(1, n_sleepers))
            mx = round(sx + (ex - sx) * t)
            my = round(sy + (ey - sy) * t)
            target.line(
                mx - cross_x * sl_x,
                my - sl_y,
                mx + cross_x * sl_x,
                my + sl_y,
                sleeper_color,
            )

        # Twin rails.
        for sign in (-1, 1):
            rx0 = sx + sign * cross_x * half_g_x
            ry0 = sy + sign * half_g_y
            rx1 = ex + sign * cross_x * half_g_x
            ry1 = ey + sign * half_g_y
            if outline is not None:
                target.line(rx0, ry0 + 1, rx1, ry1 + 1, outline)
            target.line(rx0, ry0, rx1, ry1, rail_color)
            if rail_highlight is not None:
                target.line(rx0, ry0 - 1, rx1, ry1 - 1, rail_highlight)
