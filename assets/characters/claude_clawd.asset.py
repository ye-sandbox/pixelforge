"""Claude (Clawd) pixel art character with outfit variations: default, suit, overalls, skirt."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pixelforge import Asset, AssetSpec, prefabs

if TYPE_CHECKING:
    from styles.homelab_16bit_palette import Homelab16bitPalette

SPEC = AssetSpec(
    id="claude_clawd",
    style_id="homelab-16bit",
    width=32,
    height=32,
    perspective="front-2.5d",
    states=("default", "suit", "overalls", "skirt"),
    frames=2,
    fps=3,
    seed=2026,
)

_BOW_SPR = (
    "PP..PP",
    "PIWWIP",
    "PP..PP",
)


def _draw_legs(
    a: Asset[Homelab16bitPalette],
    p: Homelab16bitPalette,
    leg_color: int,
    shade_color: int,
    shoe_color: int | None = None,
) -> None:
    """Draw Clawd's four stubby legs planted at y=22..27."""
    for idx, lx in enumerate((9, 12, 18, 21)):
        # Inner/back legs slightly darker for depth
        col = shade_color if idx in (1, 2) else leg_color
        a.rect(lx, 22, 2, 6, col)
        a.put(lx + 1, 26, shade_color)
        if shoe_color is not None:
            a.rect(lx, 26, 2, 2, shoe_color)


def _draw_body_base(a: Asset[Homelab16bitPalette], p: Homelab16bitPalette, bob: int) -> None:
    """Draw Clawd's iconic coral-orange boxy body, arms, and directional volume."""
    # Stubby side arms
    a.rect(5, 13 + bob, 3, 4, p.ORANGE)
    a.rect(24, 13 + bob, 3, 4, p.ORANGE)

    # Main boxy body
    a.rect(8, 7 + bob, 16, 15, p.ORANGE)

    # Top-left directional highlight & bottom-right volume shading
    a.rect(8, 7 + bob, 14, 1, p.SKIN_L)
    a.rect(8, 8 + bob, 1, 10, p.SKIN_L)
    a.rect(5, 13 + bob, 2, 1, p.SKIN_L)

    a.rect(22, 8 + bob, 2, 14, p.COPPER)
    a.rect(9, 20 + bob, 15, 2, p.COPPER)
    a.rect(5, 16 + bob, 3, 1, p.COPPER)
    a.rect(24, 15 + bob, 3, 2, p.COPPER)
    a.put(23, 21 + bob, p.WARM_AMBER)


def _draw_suit(a: Asset[Homelab16bitPalette], p: Homelab16bitPalette, bob: int) -> None:
    """Draw sharp dark suit jacket, lapels, crisp white shirt, tie, and pocket square."""
    # Sleeves with orange Clawd hands peeking out
    a.rect(6, 13 + bob, 2, 4, p.WALL_M)
    a.rect(24, 13 + bob, 2, 4, p.WALL_M)
    a.put(6, 13 + bob, p.WALL_L)
    a.put(24, 16 + bob, p.WALL_D)
    a.put(25, 16 + bob, p.WALL_D)

    # Suit torso
    a.rect(8, 16 + bob, 16, 6, p.WALL_M)
    a.rect(8, 16 + bob, 1, 5, p.WALL_L)
    a.rect(22, 16 + bob, 2, 6, p.WALL_D)
    a.rect(9, 21 + bob, 15, 1, p.WALL_D)

    # White shirt V-neck & collar
    a.rect(13, 16 + bob, 6, 3, p.WHITE)
    a.rect(14, 19 + bob, 4, 2, p.WHITE)

    # Lapels
    a.put(12, 16 + bob, p.WALL_L)
    a.put(13, 18 + bob, p.WALL_L)
    a.put(19, 16 + bob, p.WALL_D)
    a.put(18, 18 + bob, p.WALL_D)

    # Tie & pocket square
    a.rect(15, 16 + bob, 2, 5, p.SHIRT_BLUE)
    a.put(15, 16 + bob, p.SOLAR_B)
    a.put(16, 20 + bob, p.SOLAR_B)
    a.rect(19, 18 + bob, 2, 1, p.WHITE)


def _draw_overalls(a: Asset[Homelab16bitPalette], p: Homelab16bitPalette, bob: int) -> None:
    """Draw blue denim overalls with shoulder straps, brass buttons, and front pocket."""
    # Shoulder straps
    a.rect(10, 7 + bob, 2, 6, p.SHIRT_BLUE)
    a.rect(20, 7 + bob, 2, 6, p.SHIRT_BLUE)
    a.put(11, 7 + bob, p.SOLAR_B)
    a.put(21, 7 + bob, p.SOLAR_B)

    # Bib & pants
    a.rect(10, 13 + bob, 12, 4, p.SHIRT_BLUE)
    a.rect(8, 16 + bob, 16, 6, p.SHIRT_BLUE)
    a.rect(22, 16 + bob, 2, 6, p.SOLAR_B)
    a.rect(9, 21 + bob, 15, 1, p.SOLAR_B)

    # Brass buttons
    a.put(10, 13 + bob, p.SHIRT_YEL)
    a.put(21, 13 + bob, p.SHIRT_YEL)

    # Front bib pocket
    a.rect(13, 15 + bob, 6, 4, p.SOLAR_B)
    a.rect(14, 16 + bob, 4, 2, p.SHIRT_BLUE)


def _draw_skirt(a: Asset[Homelab16bitPalette], p: Homelab16bitPalette, bob: int) -> None:
    """Draw flared pleated skirt, belt with gold buckle, and cute head bow."""
    # White waistband & gold buckle
    a.rect(8, 17 + bob, 16, 1, p.WHITE)
    a.rect(15, 17 + bob, 2, 1, p.SHIRT_YEL)

    # Flared pleated skirt
    a.rect(7, 18 + bob, 18, 2, p.SHIRT_PURP)
    a.rect(6, 20 + bob, 20, 2, p.SHIRT_PURP)
    a.rect(5, 22 + bob, 22, 2, p.SHIRT_PURP)
    a.rect(5, 24 + bob, 22, 1, p.SHIRT_IND)

    # Vertical pleats
    for px in (9, 13, 18, 22):
        a.rect(px, 19 + bob, 1, 5, p.SHIRT_IND)

    # Cute bow on top of head
    a.spr(_BOW_SPR, 17, 4 + bob, {"P": p.SHIRT_PURP, "I": p.SHIRT_IND, "W": p.WHITE})


def render(a: Asset[Homelab16bitPalette]) -> None:
    """Render Claude (Clawd) with outfit variations."""
    p = a.pal
    bob = 1 if a.frame == 1 else 0

    prefabs.contact_shadow(a, 16, 29, 9, 2, color=p.VOID, dither_ratio=0.5)

    with a.layer("clawd", outline=p.INK):
        if a.state == "suit":
            _draw_legs(a, p, p.WALL_M, p.WALL_D, shoe_color=p.METAL_D)
        elif a.state == "overalls":
            _draw_legs(a, p, p.SHIRT_BLUE, p.SOLAR_B, shoe_color=p.WOOD_M)
        elif a.state == "skirt":
            _draw_legs(a, p, p.ORANGE, p.COPPER, shoe_color=p.SHIRT_IND)
        else:
            _draw_legs(a, p, p.ORANGE, p.COPPER)

        _draw_body_base(a, p, bob)

        if a.state == "suit":
            _draw_suit(a, p, bob)
        elif a.state == "overalls":
            _draw_overalls(a, p, bob)
        elif a.state == "skirt":
            _draw_skirt(a, p, bob)

        # Classic Clawd eyes (blink slightly on frame 1)
        eye_h = 2 if a.frame == 1 else 3
        eye_y = 12 + bob if a.frame == 1 else 11 + bob
        a.rect(11, eye_y, 2, eye_h, p.INK)
        a.rect(19, eye_y, 2, eye_h, p.INK)

    a.anchor("foot", 16, 29, kind="ground")
    a.anchor("core", 16, 16 + bob, kind="center")
    a.anchor("hand_left", 5, 15 + bob, kind="part")
    a.anchor("hand_right", 26, 15 + bob, kind="part")
    a.hitbox("body", 5, 4, 22, 25, kind="character")
