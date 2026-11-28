"""32-color `cozy-32` StylePack preset for warm cozy isometric dioramas and characters."""

from __future__ import annotations

from pixelforge.core.types import PaletteColor, StylePack

STYLE = StylePack(
    id="cozy-32",
    perspective="iso-2:1",
    lighting_angle="top-left",
    outline_index=0,
    palette=(
        PaletteColor(index=0, name="COCOA_OUTLINE", hex="#3b2d38", flags=("outline", "shadow")),
        PaletteColor(index=1, name="ESPRESSO", hex="#59414a", flags=("surface", "shadow")),
        PaletteColor(index=2, name="WALNUT_D", hex="#72504b", flags=("surface", "shadow")),
        PaletteColor(index=3, name="OAK_M", hex="#8f675c", flags=("surface",)),
        PaletteColor(index=4, name="OAK_L", hex="#c49a84", flags=("surface",)),
        PaletteColor(index=5, name="BIRCH", hex="#ddb89c", flags=("surface", "bright")),
        PaletteColor(index=6, name="LINEN", hex="#dfd1bd", flags=("surface",)),
        PaletteColor(index=7, name="CREAM", hex="#f5ebd6", flags=("bright", "surface")),
        PaletteColor(index=8, name="MOSS_D", hex="#456351", flags=("surface", "shadow")),
        PaletteColor(index=9, name="SAGE_D", hex="#5f8068", flags=("surface", "shadow")),
        PaletteColor(index=10, name="SAGE_L", hex="#96bd99", flags=("surface",)),
        PaletteColor(index=11, name="MINT", hex="#bfe0b4", flags=("bright", "surface")),
        PaletteColor(index=12, name="WATER_D", hex="#4d6b8f", flags=("surface", "shadow")),
        PaletteColor(index=13, name="SKY_D", hex="#6b8eb3", flags=("surface",)),
        PaletteColor(index=14, name="SKY_L", hex="#a9cbe8", flags=("bright", "accent")),
        PaletteColor(index=15, name="CLOUD", hex="#dcecf7", flags=("bright", "surface")),
        PaletteColor(index=16, name="SKIN_D", hex="#c98c76", flags=("surface", "shadow")),
        PaletteColor(index=17, name="SKIN_M", hex="#ebb498", flags=("surface",)),
        PaletteColor(index=18, name="SKIN_L", hex="#fad4bc", flags=("bright", "surface")),
        PaletteColor(index=19, name="BLUSH", hex="#e8a2a8", flags=("accent",)),
        PaletteColor(index=20, name="ROSE", hex="#cf7b89", flags=("accent",)),
        PaletteColor(index=21, name="TERRACOTTA", hex="#cf7365", flags=("accent", "surface")),
        PaletteColor(index=22, name="APRICOT", hex="#eb9d75", flags=("accent",)),
        PaletteColor(index=23, name="HONEY", hex="#e0a853", flags=("accent",)),
        PaletteColor(index=24, name="BUTTER", hex="#f2cf7e", flags=("bright", "accent")),
        PaletteColor(
            index=25, name="WARM_GLOW", hex="#ffe49e", flags=("emissive", "bright", "accent")
        ),
        PaletteColor(index=26, name="PLUM_D", hex="#6b557a", flags=("surface", "shadow")),
        PaletteColor(index=27, name="LAVENDER", hex="#b8a1d9", flags=("accent",)),
        PaletteColor(index=28, name="LILAC", hex="#d9ccf0", flags=("bright", "accent")),
        PaletteColor(index=29, name="SLATE_D", hex="#63616b", flags=("metal", "surface", "shadow")),
        PaletteColor(index=30, name="PEBBLE", hex="#9e9599", flags=("metal", "surface")),
        PaletteColor(
            index=31, name="LANTERN_GLOW", hex="#fff2c2", flags=("emissive", "bright", "accent")
        ),
    ),
    aliases={
        "INK": "COCOA_OUTLINE",
        "BG_D": "ESPRESSO",
        "BG_M": "SAGE_D",
        "BG_L": "SAGE_L",
        "SURFACE_D": "OAK_M",
        "SURFACE_M": "OAK_L",
        "SURFACE_L": "CREAM",
        "ACCENT_1": "TERRACOTTA",
        "ACCENT_2": "BUTTER",
        "EMISSIVE_1": "WARM_GLOW",
        "EMISSIVE_2": "LANTERN_GLOW",
    },
    reflections={
        "WARM_GLOW": "BUTTER",
        "LANTERN_GLOW": "WARM_GLOW",
        "CREAM": "LINEN",
        "SKY_L": "SKY_D",
    },
    ramps={
        "wood": ("COCOA_OUTLINE", "ESPRESSO", "WALNUT_D", "OAK_M", "OAK_L", "BIRCH", "CREAM"),
        "linen": ("COCOA_OUTLINE", "ESPRESSO", "OAK_L", "LINEN", "CREAM"),
        "foliage": ("COCOA_OUTLINE", "MOSS_D", "SAGE_D", "SAGE_L", "MINT"),
        "sky": ("COCOA_OUTLINE", "WATER_D", "SKY_D", "SKY_L", "CLOUD"),
        "skin": ("COCOA_OUTLINE", "SKIN_D", "SKIN_M", "SKIN_L"),
        "warm": ("ESPRESSO", "TERRACOTTA", "APRICOT", "BUTTER", "WARM_GLOW"),
        "pastel": ("PLUM_D", "LAVENDER", "LILAC", "CREAM"),
        "stone": ("COCOA_OUTLINE", "SLATE_D", "PEBBLE", "LINEN", "CREAM"),
    },
    variants={
        "evening": {
            "CREAM": "#d6c5ae",
            "LINEN": "#b8a691",
            "SKY_L": "#7a97b8",
            "CLOUD": "#9db4cc",
            "SAGE_L": "#739478",
            "MINT": "#8fb092",
        },
    },
)
