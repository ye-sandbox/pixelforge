# Indoor Environments & Cutaway Dioramas (`iso-2:1`, `front-2.5d`)

Author rooms, interiors, round huts, and cutaway vehicle cabins using `pixelforge.prefabs`, slab-thickness shells, wall planes, directional lighting, and spatial ergonomics.

> **Shared Invariants & Gates:** Follow [../SKILL.md](../SKILL.md) for palette closure, determinism, 2-phase blockout-first workflow, `--strict-craft`, and `blind-critic` handoff. For multi-prop `.scene.py` mounting, see [scenes.md](scenes.md).

---

## 1. Cutaway Shells & Slab Thickness

Choose the architectural shell matching the room silhouette and pass physical slab thickness so the diorama reads as a solid 3D slice at `1×`:

| Shell Helper | Best For | Key Parameters |
|---|---|---|
| **`prefabs.iso_room_shell(...)`** | Standard `iso-2:1` bedrooms, offices, server rooms, labs | `wall_thickness`, `floor_thickness`, `slab_top`, `slab_left`, `slab_right`, `baseboard`, `wall_seam`, `outline`; returns `IsoRoomGeometry` |
| **`prefabs.iso_round_room_shell(...)`** | Circular or elliptical cottages, observatories, towers | `radius`, `ry`, `wall_h`, `wall_thickness`, `floor_thickness`, `slab_top`, `slab_side`, `baseboard`, `outline` |
| **`prefabs.iso_vehicle_shell(...)`** | Train cars, campers, vans, longitudinal cabins | `axis="left" \| "right"`, `length`, `width`, `wall_h`, `wall_back`, `wall_end`, `roof_color`, `floor_thickness`, `roof_h`; returns `IsoRoomGeometry` |

- Always emit a matching `floor_thickness` (`5–10px`) and `wall_thickness` (`3–6px`) on hero dioramas so cutaway edges propagate proper surface normals and heights (`--normals` / `--height`) and never look paper-thin.
- For train cars or exterior trackside cutaways, pair `iso_vehicle_shell` with `prefabs.iso_railway_track(...)`.

---

## 2. Wall Planes, Openings & Clipped Vistas

Project wall fixtures onto normalized `(u, v)` wall coordinates instead of guessing raw screen offsets:

- **`IsoRoomGeometry` Planes:** Use `room.left_wall_plane(u0, v0, u1, v1)` and `room.right_wall_plane(u0, v0, u1, v1)` to obtain exact `(p0, p1, p2)` plane tuples.
- **Custom Shell Planes:** For `iso_vehicle_shell` or bespoke walls, interpolate the back wall corners along `u` and vertical height along `v` to build `(p0, p1, p2)`.
- **Windows & Drapery:**
  - Use `prefabs.iso_window(..., scene=_vista)` or `prefabs.front_window(..., scene=_vista)` so outdoor skies, hills, or rain render inside a `ClippedPane` without bleeding onto mullions.
  - Layer `prefabs.iso_curtain(...)` or `prefabs.window_blinds(...)` slightly wider than the window `(u0, v0, u1, v1)` bounds so drapery frames the opening cleanly.
- **Wall Decor & Hardware:** Mount `prefabs.iso_wall_guitar`, `prefabs.wall_panel`, `prefabs.wall_poster`, `prefabs.wall_ac_unit`, `prefabs.wall_whiteboard`, `prefabs.iso_wall_shelf`, `prefabs.wall_sconce`, and `prefabs.wall_neon_sign` directly onto `(p0, p1, p2)` planes.

---

## 3. Floor Zoning, Furniture Placement & Ergonomics

1. **Floor Treatment (Draw Before Furniture):**
   - Add texture sparingly via `floor_alt` + `floor_dither_ratio` in `iso_room_shell`, or bounded `prefabs.iso_floor_pattern(..., mode="planks" | "tiles" | "grid")`.
   - Anchor zones with `prefabs.iso_rug(...)`, `prefabs.iso_raised_floor(...)`, `prefabs.iso_floor_zone(...)`, or `prefabs.iso_cable_tray(...)` before placing standing furniture.
2. **Wall-Hugging Placement (`1–3px` Clearance):**
   - Place beds, desks, racks, wardrobes, and shelves using `room.wall_box_center(wall, w, d, h=..., along=..., margin=2, corner_margin=...)` so furniture hugs the baseboard without clipping into walls.
   - Reserve freestanding center-floor space for rugs, coffee tables, beanbags (`prefabs.iso_beanbag`), or task chairs.
3. **Consistent Facing & Seated Characters:**
   - Right-wall desks (`wall="right"`) face SW → pair with `iso_chair(..., facing="ne")`.
   - Left-wall desks (`wall="left"`) face SE → pair with `iso_chair(..., facing="nw")`.
   - For seated or lounging characters, combine `seat_x, seat_y = prefabs.iso_beanbag(...)` with `prefabs.avatar_character(..., state="lounging", chibi=True, emit_metadata=False)`.
4. **Static vs. Modular Scenes:**
   - If the room `.asset.py` will host mounted props via `*.scene.py` or `pixelforge compose`, emit named anchors (`hardware_0`, `desk_center`, `floor_slot`) and **never** bake duplicate prop pixels into the room itself.

---

## 4. Interior Lighting, Outlines & Emissive Discipline

- **Window Light Spill:** Project soft sunlight onto floors with `prefabs.window_light_spill(layer, room.window_spill_quad(...), ...)` or `prefabs.point_light_spill(...)` using **non-emissive** floor highlight tones (`FLOOR_L`, `CREAM`) so floor patches do not glow in WebGL2 bloom masks.
- **Warm vs. Hard Outlines:** Use the active `StylePack` outline token (`p.COCOA_OUTLINE` in `cozy-32`, `p.INK` in `homelab-16bit`) and `a.selective_outline(outer_color, inner_color)` when you want crisp outer silhouettes with softer interior material seams.
- **Emissive Isolation:** Keep `emissive` tokens (`WARM_GLOW`, `LANTERN_GLOW`, `WARM_LAMP`, `LED_*`) strictly on powered bulbs, candles, monitors, and neon signs—never on curtains, rugs, daytime windows, or wall paint.

---

## 5. Few-Shot Recipe — Cutaway Room Shell (`iso-2:1`)

```python
from pixelforge import Asset, AssetSpec, prefabs

SPEC = AssetSpec(
    id="study_nook_iso",
    style_id="cozy-32",
    width=160,
    height=140,
    perspective="iso-2:1",
    states=("idle",),
    frames=2,
    fps=2,
    seed=760,
)


def render(a: Asset) -> None:
    p = a.pal
    with a.layer("room") as layer:
        room = prefabs.iso_room_shell(
            layer,
            80,
            88,
            46,
            23,
            42,
            floor=p.OAK_L,
            floor_alt=p.BIRCH,
            left_wall=p.LINEN,
            right_wall=p.CREAM,
            baseboard=(p.OAK_M, p.WALNUT_D),
            wall_seam=p.OAK_M,
            outline=p.COCOA_OUTLINE,
            wall_thickness=5,
            floor_thickness=7,
            slab_top=p.LINEN,
            slab_left=p.OAK_M,
            slab_right=p.ESPRESSO,
        )
        prefabs.iso_rug(layer, 80, 90, 22, 11, fill=p.BLUSH, border=p.TERRACOTTA)

        wp0, wp1, wp2 = room.left_wall_plane(0.20, 0.22, 0.48, 0.62)
        prefabs.iso_window(
            layer,
            wp0,
            wp1,
            wp2,
            frame=p.OAK_M,
            sky=p.SKY_L,
            sky_alt=p.CLOUD,
            mullion=p.CREAM,
            outline=p.COCOA_OUTLINE,
        )

        bx, by = room.wall_box_center("right", 28, 16, 12, along=0.28, margin=2)
        prefabs.iso_desk(
            layer,
            bx,
            by,
            w=28,
            d=16,
            leg_h=8,
            top_h=4,
            top=p.OAK_M,
            left=p.WALNUT_D,
            right=p.ESPRESSO,
            leg=p.ESPRESSO,
            outline=p.COCOA_OUTLINE,
        )

    a.anchor("foot", 80, 118, kind="ground")
    a.hitbox("body", 24, 18, 112, 102)
```

---

## 6. Interior Anti-Patterns

- **Paper-Thin Cutaways:** Omitting `wall_thickness` and `floor_thickness` on diorama showcases makes rooms look like floating stickers.
- **Floating or Wall-Clipped Furniture:** Placing desks/beds with arbitrary `(x, y)` instead of `room.wall_box_center(...)`.
- **Emissive Light Spill / Sky:** Using `emissive` tokens on floor sunbeams, daytime windows, or rugs causes unintended WebGL2 bloom blowouts.
- **Unclipped Window Vistas:** Drawing sky or hill pixels directly onto walls instead of passing `scene=_vista` into `iso_window` / `clipped_pane`.
- **Duplicated Scene Props:** Baking static monitors, lamps, or chairs into the room asset when they will also be mounted via `*.scene.py`.
