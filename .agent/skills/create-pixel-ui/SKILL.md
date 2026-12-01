---
name: create-pixel-ui
description: Author, guard-check, compose, and export deterministic pixel art UI kits, 9-slice widgets, bitmap fonts, cursors, and declarative HUD screens (*.ui.py) for Svelte 5 web-ui and framebuffer-ui pipelines.
---

# Create Pixel UI (`pixelforge` v2)

## 1. Core Invariants & Build-Time Boundary

`pixelforge` compiles pixel UI widgets, bitmap fonts, CSS design tokens, and static HUD previews from the active `StylePack` (`styles/*.style.py`), keeping runtime state and layout in the host engine (Svelte 5 / Canvas).

- **Build-Time Boundary:** Never embed runtime layout solvers, focus/ARIA state machines, or input loops inside `pixelforge` assets or generated `ui-svelte/` adapters. `pixelforge` emits pixels, `NineSliceMargins`, `content` hitboxes, `theme.generated.css`, and thin Svelte bridge primitives only.
- **Single-Palette Closure:** Derive all UI colors from `prefabs.UiPalette.from_style(a, ...)` (zero raw `#rrggbb` strings; `255` remains `TRANSPARENT_INDEX`).
- **Strict Integer Scaling:** Both `web-ui` (Hybrid DOM+CSS via `--ui-css` + `--ui-svelte`) and `framebuffer-ui` (100% Indexed Framebuffer via `--indexed-ts` + `--ui-svelte`) MUST scale UI sprites and 9-slice borders strictly by positive integers (`scale ∈ ℤ⁺`, `image-rendering: pixelated`).
- **Deterministic UI Guards:** All UI assets must pass `ui-contrast` (luminance delta `>= 40.0`), `ui-nine-slice` (valid border/center margins and `content` alignment), and `ui-cursor-hotspot` (`hotspot` anchor within bounds).

---

## 2. UI Primitive Families (`pixelforge.prefabs.ui`)

Import `from pixelforge import prefabs` (or `from pixelforge.core.prefabs import ui`). Run `uv run pixelforge inspect prefabs ui` for exact live signatures.

| Family | Primitives & Helpers | Key Requirements |
|---|---|---|
| **Containers & 9-Slice** | `ui_panel`, `ui_slot`, `ui_tabs`, `ui_dialogue_box`, `ui_divider` | Pair with `ui_panel_margins`, `ui_slot_margins`, `ui_dialogue_box_margins` in `SPEC.nine_slice`; pass `emit_content_hitbox=True` |
| **Interactive Controls** | `ui_button`, `ui_progress_bar`, `ui_checkbox`, `ui_toggle`, `ui_slider`, `ui_scrollbar`, `ui_badge` | Declare explicit states (`"normal"`, `"hover"`, `"pressed"`, `"disabled"`); pair with `ui_button_margins`, `ui_progress_bar_margins`, `ui_badge_margins`, `ui_scrollbar_margins` |
| **Cursors** | `ui_cursor` (`"pointer"`, `"hand"`, `"crosshair"`, `"resize_h"`, `"resize_v"`, `"text"`) | Must emit `hotspot` anchor (`kind="ui_hotspot"`) inside the sprite bounds |
| **Pixel Icon Packs** | `ui_icon`, `ui_icon_8`, `ui_icon_12`, `ui_icon_16` (`ui_icons_core`, `ui_icons_rpg`, `ui_icons_tech`) | Keep `1px` outer border contrast (`border_outer`) and semantic state accents (`success`, `warning`, `danger`) |
| **Bitmap Fonts** | `make_bitmap_font_spec(preset, ...)`, `compute_font_atlas_size`, `render_font_atlas` | Presets: `"4x6"`, `"5x7"`, `"6x8"`, `"8x10"` (PT-BR/Latin-1, proportional metrics, native outline); emit `origin` anchor (`kind="font_atlas"`) |

---

## 3. Cohesive UI Kit Workflow (`pixelforge new ui-kit`)

When scaffolding a full themed UI set (panel, button, progress bar, slot, badge, cursor, icons, and bitmap font) rather than a single widget:

1. **Scaffold Kit & Styleguide Sheet:**
   ```bash
   uv run pixelforge new ui-kit <kit_id> --theme pixel_chamfer --style <style_id>
   ```
   Available `--theme` presets:
   - `pixel_chamfer` — Chamfered `1px` corners, tactile bevels, core icons.
   - `rpg_wood` — Warm timber/parchment framing, RPG icons.
   - `flat_crt` — Crisp terminal bezels, high-contrast CRT telemetry, tech icons.
   - `minimal_1bit` — High-contrast monochrome/1-bit framing.
2. **Inspect Comparative Styleguide:**
   Review `.pixelforge/sheets/<kit_id>_styleguide.contact.png` at `1×` on both dark (`#0d1117`) and light (`#e6edf3`) checkerboards before customizing individual `.asset.py` files.
3. **Interactive Verification:**
   Run `uv run pixelforge watch --serve` to test live 9-slice resizing and bitmap font rendering in Preview Studio.

---

## 4. Declarative HUD / Modal Composition (`*.ui.py`)

Author full-screen HUDs, inventory modals, and tooltips declaratively in `assets/**/*.ui.py` exporting `UI: UiScreenSpec`:

```python
from pixelforge.export.ui_hud_models import UiElementSpec, UiScreenSpec

UI = UiScreenSpec(
    id="homelab_hud",
    style_id="homelab-16bit",
    viewport_width=320,
    viewport_height=200,
    backdrop_scene_id="homelab_desk_scene",
    elements=(
        UiElementSpec(
            id="status_panel",
            asset_id="hud_panel_9slice",
            state="default",
            anchor="top_left",
            x=6,
            y=6,
            width=116,
            height=44,
            role="hud",
            text="NODE ONLINE",
            font="4x6",
            text_outline=True,
            text_offset_x=6,
            text_offset_y=12,
        ),
        UiElementSpec(
            id="deploy_btn",
            asset_id="hud_button_9slice",
            state="normal",
            anchor="bottom_right",
            x=-6,
            y=-6,
            width=56,
            height=18,
            role="hud",
            text="DEPLOY",
            text_align="center",
        ),
    ),
)
```

Compose and inspect the HUD preview at native `1×` against its target viewport or scene backdrop:

```bash
uv run pixelforge compose <ui_id> --hud [--viewport 320x200] [--backdrop <scene_id>] --sheet
uv run pixelforge critic <ui_id>
```

---

## 5. Few-Shot Recipe — Auto-Synced 9-Slice Widget (`asset.py`)

Always use `prefabs.ui_*_margins(...)` in `SPEC.nine_slice` and `emit_content_hitbox=True` in `render(a)` so `manifest.json`, `theme.generated.css`, and `ui-svelte/` stay synchronized:

```python
from pixelforge import Asset, AssetSpec, prefabs

_W, _H = 28, 20
_BX, _BY, _BW, _BH = 2, 2, 24, 16

SPEC = AssetSpec(
    id="hud_action_btn",
    style_id="homelab-16bit",
    width=_W,
    height=_H,
    perspective="front-2.5d",
    states=("normal", "hover", "pressed", "disabled"),
    frames=1,
    seed=810,
    nine_slice=prefabs.ui_button_margins(
        _BX,
        _BY,
        _BW,
        _BH,
        canvas_w=_W,
        canvas_h=_H,
        corner_cut=1,
        content_padding=1,
    ),
)

_STATE_MAP: dict[str, prefabs.UiButtonState] = {
    "normal": "normal",
    "hover": "hover",
    "pressed": "pressed",
    "disabled": "disabled",
}


def render(a: Asset) -> None:
    pal = prefabs.UiPalette.from_style(a)
    prefabs.ui_button(
        a,
        _BX,
        _BY,
        _BW,
        _BH,
        pal,
        state=_STATE_MAP[a.state],
        accent=True,
        corner_cut=1,
        emit_content_hitbox=True,
        content_padding=1,
    )
    a.hitbox("bounds", _BX, _BY, _BW, _BH, kind="ui_button")
```

---

## 6. Design-System & Svelte 5 Export (`web-ui` vs. `framebuffer-ui`)

Select the target pipeline via CLI flags or `pixelforge.toml` (`[profiles.web-ui]` / `[profiles.framebuffer-ui]`):

- **Hybrid DOM + CSS (`web-ui`):**
  ```bash
  uv run pixelforge render --ui-css --ui-svelte --out <svelte_app>/static/sprites
  ```
  Generates `theme.generated.css` (`--pf-*` color/font tokens, `[data-pf-variant="..."]`, integer-scaled `border-image` 9-slice classes, cursor hotspot classes) and `ui-svelte/` (`PixelViewport`, `PixelPanel`, `PixelButton`, `PixelText`, `PixelBar`, `PixelSlot`, `PixelModal`, `bridge.ts`).
- **100% Indexed Framebuffer (`framebuffer-ui`):**
  ```bash
  uv run pixelforge render --indexed-ts --ui-svelte --out <svelte_app>/src/lib/gfx/generated
  ```
  Blits UI sprites and bitmap glyphs directly into the runtime `Uint8Array` framebuffer via `blitIndexedToCanvas` with unified live palette grading.

---

## 7. UI Anti-Patterns

- **Hardcoded NineSliceMargins:** Computing `left/right/top/bottom` manually instead of `ui_panel_margins` / `ui_button_margins` causes border stretching artifacts and `ui-nine-slice` guard failures.
- **Low-Contrast Text/Surface Tokens:** Ignoring `UiPalette.from_style(a)` contrast selection triggers `ui-contrast` failures (`< 40.0` luminance delta).
- **Missing Cursor Hotspot:** Authoring a cursor without `ui_cursor(...)` or `a.anchor("hotspot", x, y, kind="ui_hotspot")` fails `ui-cursor-hotspot`.
- **Fractional CSS / Canvas Scaling:** Scaling UI panels or fonts by non-integer factors (`1.5×`) introduces blurry mixels and uneven `1px` borders.
- **Runtime Layout Inside Compiler:** Adding dynamic flexbox/grid constraint solvers inside `.asset.py` or `.ui.py` violates the build-time boundary.

---

## 8. CLI Validation & Completion Checklist

1. `uv run pixelforge check [ui_asset_id]` — Must exit `0` (`ui-contrast`, `ui-nine-slice`, `ui-cursor-hotspot`, AST & runtime checks).
2. `uv run pixelforge render <ui_asset_id> --sheet` (or `compose <ui_id> --hud --sheet`) — Inspect `1×` readability and 9-slice corner symmetry; delegate to `blind-critic` when reviewing full kits or HUD screens.
3. `uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run pytest` — Must exit `0`.
4. `.pixelforge/` scratch sheets remain untracked.
