"""Data models and protocols for declarative `.ui.py` HUD/screen composition."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol, runtime_checkable

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict, Field, model_validator

from pixelforge.core.surface import IndexedSurface
from pixelforge.core.types import BitmapFontPreset

UiAnchor = Literal[
    "top_left",
    "top_center",
    "top_right",
    "center_left",
    "center",
    "center_right",
    "bottom_left",
    "bottom_center",
    "bottom_right",
]
UiElementRole = Literal["hud", "modal", "tooltip", "overlay"]
UiTextAlign = Literal["left", "center", "right"]


class UiHudCompositionError(ValueError):
    """Raised when `.ui.py` HUD composition fails style, asset, backdrop, or bounds checks."""


class UiElementSpec(BaseModel):
    """Single declarative HUD/modal widget or text element on a viewport."""

    model_config = ConfigDict(frozen=True)

    id: str | None = None
    asset_id: str | None = None
    state: str | None = None
    frame: int = Field(default=0, ge=0)
    anchor: UiAnchor = "top_left"
    x: int = 0
    y: int = 0
    width: int | None = Field(default=None, ge=1)
    height: int | None = Field(default=None, ge=1)
    z_index: int = 0
    role: UiElementRole = "hud"
    visible: bool = True
    text: str | None = None
    font: BitmapFontPreset = "4x6"
    text_color: str | None = None
    text_outline: bool = False
    text_outline_color: str | None = None
    text_align: UiTextAlign = "left"
    text_offset_x: int = 0
    text_offset_y: int = 0
    proportional: bool = False
    tabular_digits: bool = True

    @model_validator(mode="after")
    def _require_asset_or_text(self) -> UiElementSpec:
        if self.asset_id is None and self.text is None:
            msg = "UiElementSpec requires at least one of `asset_id` or `text`"
            raise ValueError(msg)
        return self


class UiScreenSpec(BaseModel):
    """Declarative `.ui.py` screen/HUD composition specification."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(min_length=1)
    style_id: str | None = None
    viewport_width: int = Field(default=320, ge=16)
    viewport_height: int = Field(default=200, ge=16)
    backdrop_scene_id: str | None = None
    backdrop_state: str | None = None
    backdrop_frame: int = Field(default=0, ge=0)
    backdrop_color_token: str | None = None
    variant: str | None = None
    elements: tuple[UiElementSpec, ...] = ()


@runtime_checkable
class UiModule(Protocol):
    """Protocol satisfied by any `.ui.py` module exporting `UI: UiScreenSpec`."""

    @property
    def UI(self) -> UiScreenSpec: ...


@dataclass(frozen=True)
class LoadedUiScreen:
    """In-memory `UiModule` container holding `UI`."""

    UI: UiScreenSpec


class UiElementPlacement(BaseModel):
    """Resolved integer placement, bounds, overlap, and contrast diagnostics for one element."""

    model_config = ConfigDict(frozen=True)

    element_id: str
    asset_id: str | None
    role: UiElementRole
    anchor: UiAnchor
    z_index: int
    dest_x: int
    dest_y: int
    width: int
    height: int
    in_bounds: bool
    clipped_pixels: int
    opaque_pixels: int
    overlaps: tuple[str, ...] = ()
    text: str | None = None
    text_contrast: float | None = None
    low_contrast: bool = False


@dataclass(frozen=True)
class HudCompositionResult:
    """Compiled HUD/viewport surface with coverage, alignment, and contrast diagnostics."""

    ui_id: str
    style_id: str
    viewport_width: int
    viewport_height: int
    backdrop_scene_id: str | None
    surface: IndexedSurface
    hud_mask: NDArray[np.bool_]
    hud_opaque_pixels: int
    viewport_pixels: int
    hud_coverage_ratio: float
    placements: tuple[UiElementPlacement, ...]
    out_of_bounds_count: int
    overlap_count: int
    low_contrast_count: int
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class HudSheetResult:
    """Generated HUD diagnostic contact sheet RGBA buffer and PNG bytes."""

    width: int
    height: int
    rgba: NDArray[np.uint8]
    png: bytes


__all__ = [
    "HudCompositionResult",
    "HudSheetResult",
    "LoadedUiScreen",
    "UiAnchor",
    "UiElementPlacement",
    "UiElementRole",
    "UiElementSpec",
    "UiHudCompositionError",
    "UiModule",
    "UiScreenSpec",
    "UiTextAlign",
]
