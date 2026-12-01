# Objects, Furniture & Isometric Props (`iso-2:1`, `top-down`, `front-2.5d`)

Author standalone scene objects, tabletop micro-props, furniture pieces, electronics, and containers (`assets/props/*.asset.py`) with accurate scale, directional shading, and mountable anchors.

> **Shared Invariants & Gates:** Follow [../SKILL.md](../SKILL.md) for palette closure, determinism, 2-phase blockout-first workflow, `--strict-craft`, and `blind-critic` handoff. For `16×16` / `24×24` handheld weapons, tools, and inventory icons, see [weapons_items.md](weapons_items.md).

---

## 1. Canvas Sizing, Scale & Perspective Discipline

Size the object canvas tightly around its intended role inside a parent room or scene:

| Object Category | Typical Canvas (`WxH`) | Anchor Convention | Examples |
|---|---|---|---|
| **Tabletop Micro-Props** | `16×16` to `28×26` | `mount_bottom` at desk contact pixel | `desk_lamp_iso`, `monitor_iso`, `potted_plant_iso`, `coffee_mug_iso` |
| **Floor & Storage Props** | `24×24` to `48×48` | `foot` (`kind="ground"`) at floor center | `storage_crate_iso`, `pc_tower_iso`, `air_purifier_iso`, `trash_bin_iso` |
| **Wall-Mounted Objects** | `20×24` to `36×32` | `mount_wall` / `center` | Wall displays, routers, clocks, pegboards |

- **Match Room Pixel Density:** Check target room furniture dimensions (`uv run pixelforge inspect assets <room_id>`) before setting `width`/`height` so a desk lamp or monitor does not dwarf a `28×16` desk.
- **Rectangular Functional Footprints:** Keep desks, workbenches, and monitors wider than deep (`w >= 2 * d` along their primary axis) and reserve compact square footprints (`4×4`–`12×12`) for lamps, plants, speakers, and crates.

---

## 2. Structural Construction & Hybrid Primitives

Build solid geometric massing first (Phase 1), then layer angled panels, bevels, and `spr()` surface detail (Phase 2):

- **Boxy Hulls (`a.iso_box`):** Use `a.iso_box(cx, bottom_y, w, d, h, top=..., left=..., right=..., outline=..., highlight=..., anchor="bottom")` for chassis, crates, towers, and pedestals.
- **Angled Faces & Screens (`with a.plane(...)`):** Use normalized `(u, v)` coordinates (`0.0..1.0`) inside `a.plane(p0, p1, p2)` for monitor bezels, front grilles, control panels, and recessed hardware trim (`bevel=...`, `extrude_y=1`).
- **Curved & Conical Objects:** Use `a.iso_cone(...)` (lampshades, pots, traffic cones, bollards), `a.iso_arch_extrude(...)` (curved hoods, arched housings), or `ellipse`/`capsule` inside `with a.layer(..., outline=p.INK):` + `with a.layer(..., clip="opaque"):` for organic silhouettes (beanbags, foliage, mugs).
- **Selective Outlines:** Use `a.selective_outline(outer_color, inner_color)` when an object needs a strong outer contour (`p.INK` / `p.COCOA_OUTLINE`) paired with softer internal material separation (`inner_color`).

---

## 3. Directional Volume, States & Emissive Discipline

1. **Three-Plane Value Separation:** Align planes to `style.lighting_angle` (typically `"top-left"`):
   - **Top plane:** Brightest (`METAL_L` / `WOOD_L`) with optional `highlight` on the upper-left corner.
   - **Left-front plane:** Midtone (`METAL_M` / `WOOD_M`).
   - **Right-side plane:** Shadow (`METAL_D` / `WOOD_D` / `VOID`).
2. **Meaningful Multi-State Deltas:**
   - Common prop states: `("idle", "active")`, `("day", "night")`, or `("healthy", "dusty", "faulty")`.
   - Ensure every state and animation frame produces visible pixel differences (`craft-noop-delta` fails identical consecutive frames): toggle LEDs, update `screen_telemetry` / cursor blinks, add `a.scatter(..., mask="opaque")` dust, or cast warm bulb/spill pixels in `"night"` state.
3. **Strict Emissive Isolation:**
   - Reserve `emissive` tokens (`LED_G`, `LED_R`, `LED_C`, `LED_A`, `WARM_LAMP`, `SPARK`) strictly for tiny indicator LEDs, active screen pixels, and light bulbs.
   - **Never** paint metal bezels, wooden rims, or unpowered glass with emissive tokens.

---

## 4. Required Semantic Anchors & Hitboxes

Always emit anchors matching how the object will be composed in `*.scene.py` or `pixelforge compose`:

- **Desk / Shelf Props:** `a.anchor("mount_bottom", cx, base_y)` at the exact bottom-center pixel resting on the surface (`SceneMountSpec(prop_anchor="mount_bottom")`).
- **Floor Props:** `a.anchor("foot", cx, base_y, kind="ground")` for `iso_y` depth sorting.
- **Secondary / Interactive Anchors:** Emit semantic anchors where useful (`top` for stackable crates, `screen` for monitor telemetry, `bulb` for light sources, `plug` for cable routing).
- **Tight Hitbox:** Emit `a.hitbox("body", x, y, w, h)` tightly wrapping the visible silhouette.

---

## 5. Few-Shot Recipe — Mountable Isometric Object (`iso-2:1`)

```python
from pixelforge import Asset, AssetSpec

SPEC = AssetSpec(
    id="edge_router_iso",
    style_id="homelab-16bit",
    width=24,
    height=22,
    perspective="iso-2:1",
    states=("idle", "active"),
    frames=2,
    fps=2,
    seed=518,
)


def render(a: Asset) -> None:
    p = a.pal
    is_active = a.state == "active"

    # Phase 1: Solid chassis + vertical antennas inside outlined layers
    a.iso_box(
        12,
        19,
        10,
        6,
        4,
        top=p.METAL_L,
        left=p.METAL_M,
        right=p.METAL_D,
        outline=p.INK,
        highlight=p.METAL_H,
        anchor="bottom",
    )
    with a.layer("antennas", outline=p.INK):
        a.line(8, 12, 8, 5, p.METAL_D)
        a.line(16, 12, 16, 5, p.METAL_D)

    # Phase 2: Front telemetry strip on left-front iso plane
    with a.plane(p0=(4, 13), p1=(12, 17), p2=(4, 17)) as front:
        front.rect(0.12, 0.25, 0.76, 0.45, fill=p.VOID)
        power_led = p.LED_G if is_active else p.LED_A
        link_led = p.LED_C if (is_active and a.frame == 0) else p.VOID
        front.dot(0.24, 0.46, power_led)
        front.dot(0.46, 0.46, link_led)

    a.anchor("mount_bottom", 12, 19)
    a.anchor("top", 12, 12)
    a.hitbox("body", 2, 4, 20, 17)
```

---

## 6. Object & Prop Anti-Patterns

- **Missing `mount_bottom` / `foot` Anchor:** Props without standardized ground/mount anchors cannot snap cleanly in `*.scene.py` or `pixelforge compose`.
- **Flat Unshaded Boxes:** Using the same palette index on `top`, `left`, and `right` faces destroys `1×` 3D legibility.
- **Scale Mismatch:** Authoring a `32×32` coffee mug or `10×10` desk monitor that breaks proportions when mounted beside sibling props.
- **Emissive Bezel Bleed:** Using `SOLAR_L` or `LED_C` on non-glowing painted chassis trim.
- **Pillow Shading Rounded Objects:** Shading circular pots, cushions, or speakers from the center outward instead of `top-left` directional volume (`clip="opaque"` + `shade_ramp`).
