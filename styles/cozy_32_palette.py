"""Auto-generated typed palette stub for StylePack 'cozy-32'."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Literal, Protocol, Self


class Cozy32Palette(Protocol):
    """Static palette token contract for `cozy-32`."""

    @property
    def style_id(self) -> str: ...

    @property
    def COCOA_OUTLINE(self) -> int: ...

    @property
    def ESPRESSO(self) -> int: ...

    @property
    def WALNUT_D(self) -> int: ...

    @property
    def OAK_M(self) -> int: ...

    @property
    def OAK_L(self) -> int: ...

    @property
    def BIRCH(self) -> int: ...

    @property
    def LINEN(self) -> int: ...

    @property
    def CREAM(self) -> int: ...

    @property
    def MOSS_D(self) -> int: ...

    @property
    def SAGE_D(self) -> int: ...

    @property
    def SAGE_L(self) -> int: ...

    @property
    def MINT(self) -> int: ...

    @property
    def WATER_D(self) -> int: ...

    @property
    def SKY_D(self) -> int: ...

    @property
    def SKY_L(self) -> int: ...

    @property
    def CLOUD(self) -> int: ...

    @property
    def SKIN_D(self) -> int: ...

    @property
    def SKIN_M(self) -> int: ...

    @property
    def SKIN_L(self) -> int: ...

    @property
    def BLUSH(self) -> int: ...

    @property
    def ROSE(self) -> int: ...

    @property
    def TERRACOTTA(self) -> int: ...

    @property
    def APRICOT(self) -> int: ...

    @property
    def HONEY(self) -> int: ...

    @property
    def BUTTER(self) -> int: ...

    @property
    def WARM_GLOW(self) -> int: ...

    @property
    def PLUM_D(self) -> int: ...

    @property
    def LAVENDER(self) -> int: ...

    @property
    def LILAC(self) -> int: ...

    @property
    def SLATE_D(self) -> int: ...

    @property
    def PEBBLE(self) -> int: ...

    @property
    def LANTERN_GLOW(self) -> int: ...

    @property
    def INK(self) -> int: ...

    @property
    def BG_D(self) -> int: ...

    @property
    def BG_M(self) -> int: ...

    @property
    def BG_L(self) -> int: ...

    @property
    def SURFACE_D(self) -> int: ...

    @property
    def SURFACE_M(self) -> int: ...

    @property
    def SURFACE_L(self) -> int: ...

    @property
    def ACCENT_1(self) -> int: ...

    @property
    def ACCENT_2(self) -> int: ...

    @property
    def EMISSIVE_1(self) -> int: ...

    @property
    def EMISSIVE_2(self) -> int: ...

    @property
    def ramps(self) -> dict[str, tuple[int, ...]]: ...

    def ramp(
        self,
        name: Literal[
            "wood",
            "linen",
            "foliage",
            "sky",
            "skin",
            "warm",
            "pastel",
            "stone",
        ],
    ) -> tuple[int, ...]: ...

    def __getitem__(self, name: str) -> int: ...

    def __contains__(self, name: object) -> bool: ...

    def __len__(self) -> int: ...

    def __iter__(self) -> Iterator[str]: ...

    def with_overrides(
        self,
        overrides: Mapping[str, str | int] | None = None,
        /,
        **kw_overrides: str | int,
    ) -> Self: ...

    def to_dict(self) -> dict[str, int]: ...
