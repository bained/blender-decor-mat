# TODO / Roadmap — Decor Material

> **Code convention:** all code, comments and docstrings are in **English**.
> This document is bilingual-friendly; the English README is the primary entry point.

Blender add-on that builds a realistic furniture material (particleboard / MDF, e.g. EGGER
decors) from a single decor photo, with a real-world scale in meters.

**Target:** Blender **5.x** (developed and tested on 5.2.3 LTS, Python 3.13 — headless). 4.x is not supported.
**Repo:** `https://github.com/bained/blender-decor-mat` (public, GPL-3.0-or-later)

---

## 0. Why the old single-file script failed

| # | Problem | Consequence |
|---|---------|-------------|
| 1 | `filepath: StringProperty(...)` instead of `filepath: bpy.props.StringProperty(...)` | `NameError` on import → the add-on never installed |
| 2 | `assign_to_active: bpy.types.BoolProperty(...)` — `bpy.types` has no `BoolProperty` | same import error |
| 3 | `bl_info["blender"] = (4, 0, 0)`, the legacy format | invalid for the 5.x pipeline |
| 4 | No package structure (`__init__.py`), no archive layout for “Install from Disk” | installation invalid |
| 5 | `mat.use_nodes = True` (deprecated in 5.x) and unchecked `context.active_object.data` | warnings, crash on non-mesh objects |
| 6 | `mapping.inputs["Scale"] = (1/w, 1/h)` applied to **Object** coordinates | only works with scale 1; plain wrong for UVs |
| 7 | Noise texture fed by the **same** metric Mapping | uncontrollable noise density |
| 8 | `Map Range` without `clamp` | roughness > 1 or < 0 |
| 9 | Roughness variation not aligned with the grain direction | fake “cloudy” highlight |
| 10 | No UI to re-edit, no settings stored on the material | the material was “locked” after creation |
| 11 | No tests, no validation, no image error handling | hard to debug |

**Conclusion:** keep the idea and the general graph (TexCoord → Mapping → Image → Principled +
Noise → Map Range → Roughness) but rewrite it as a real add-on: proper `bpy.props` annotations,
a package structure, UV/Object modes, separate mappings for texture and noise, grain control,
settings persisted on the node tree, and a sidebar panel.

---

## 1. Definition of done (Phase 1 — COMPLETE ✅)

- [x] **F1** Load a local image (`.webp`, `.png`, `.jpg`, `.jpeg`, `.tif`, `.bmp`) into a
      `ShaderNodeTexImage` with `sRGB`.
- [x] **F2** Auto-connect to `Principled BSDF → Base Color` (plus `Alpha` when the image has one).
- [x] **F3** Real-world scale: **UV mode** (1 UV unit = the whole board) and **Object mode**
      (object coordinates, scale = 1 / board size). Board presets: EGGER 2800×2070, 4100×1200,
      1000×1000, custom.
- [x] **F4** Grain direction: 0/90/180/270° plus `Flip X/Y`.
- [x] **F5** Subtle roughness variation: `Noise Texture → Map Range` (clamped), separate mapping,
      control over scale, contrast and base.
- [x] **F6** Laminate realism: micro bump from the same noise, `Specular IOR Level`, `Coat`.
- [x] **F7** Assign to the active object (or create only), auto-name from the file name.
- [x] **F8** Sidebar panel in the 3D Viewport **and** the Shader Editor, with a Refresh button
      backed by settings persisted on the node tree.
- [x] **F9** Node Wrangler compatibility (unique node names, `Ctrl+T`, `Ctrl+Shift+T`, `Alt+S`, `Alt+X`).
- [x] **F10** Optional `Pack` for portable `.blend` files.
- [x] **F11** Clean under `--background` and under “Install from Disk”; clean `unregister()`.
- [x] **F12** Headless test suite — **151 checks pass on Blender 5.2.3**.
- [x] **Live settings** — Roughness / Variation / Specular / Coat (+ Coat Roughness) and
      Coord / Grain / Tiles / Flip apply instantly via `update=` callbacks, no Refresh needed.
- [x] `tests/render_live_check.py` — proves with before/after renders that the sliders reach the material.
- [x] `tests/check_addon_pipeline.py` — enable/disable through the real add-on pipeline.
- [x] `tests/check_zip_install.py` — install straight from `dist/*.zip`.
- [x] `tests/render_preview.py` — renders a preview with a real EGGER `.webp`.
- [x] `tools/make_zip.py` → `dist/decor_material_addon-1.0.0.zip`
- [x] `README.md` (English) and `README_BG.md` (Bulgarian).

### Bugs found and fixed by the test suite

- `_get_or_new()` missed `Decor Principled.001`: Blender de-duplicates names, so the default
  `Principled BSDF` / `Material Output` nodes were left behind as duplicates. Names are now
  released before renaming and the leftover defaults are removed.
- `image.colors` does not exist (`channels` / `alpha_mode`); alpha is only linked when the image
  really carries an alpha channel.
- `bpy.ops` returns `CANCELLED` when an operator reports at `{'ERROR'}` level — normal situations
  (missing file, no material) now report `WARNING`.
- `invoke()` overwrote the board size with the operator default (2.80) — the size defaults to
  `0.0` and is inherited from the panel.
- `pack_image = False` did not unpack an already loaded datablock (`check_existing`).
- `space_data.id` in the Shader Editor is the **node tree**, not the material, and
  `node_tree.id_data` also points at the tree in 5.x — the material is resolved through a
  `bpy.data.materials` pointer lookup.
- `_live_apply()` was missing its settings argument, which silently disabled all live updates.

### Verified with a real EGGER `.webp`

`size=(1440, 810)`, `format=WEBP`, `colorspace=sRGB`, `packed=True`, 10 nodes, 12 links.

---

## 2. Out of scope for now

- Downloading decor images from the EGGER website (the CDN URLs are unstable, and there are ToS questions) — Phase 2.
- A decor library browser with thumbnails — Phase 2.
- Generating normal/roughness/AO maps from one photo — Phase 3.
- Automatic UV unwrapping — that stays a standard Blender workflow.

---

## 3. Phase 2 — workflow quality of life

- [ ] Decor library (`decor_library/`) with a thumbnail panel
- [ ] One shared image datablock for every material made from the same decor
- [ ] EGGER decor code presets (H1334, U702, F274 …) with the correct board size
- [ ] Batch: one click → material for every selected object
- [ ] Auto-rotate the grain along the long side of a part

## 4. Phase 3 — realism

- [ ] Normal map generated from luminance (Sobel) for micro structure
- [ ] Optional ambient occlusion from the photo
- [ ] A test scene (wardrobe) plus render comparison
- [ ] Mark the material as an Asset Browser asset

---

## 5. Test plan (`tests/run_tests.py`, headless)

```bash
blender --background --factory-startup --python tests/run_tests.py
```

What it checks:

1. The add-on registers/unregisters/re-registers without raising.
2. `bl_info["blender"]` is a valid tuple, targets 5.x and is <= the running version.
3. The operator creates a material with the expected nodes and links
   (Base Color ← Image, Roughness ← Map Range).
4. The image is `sRGB`, has the right path, and is packed when requested.
5. Scale: Object mode → `Mapping.Scale == (1/w, 1/h, 1)`; UV mode → `vector_type == 'POINT'`.
6. Grain: 90° → `Mapping.Rotation.z == pi/2`; Flip X → negative `Scale.x`.
7. `Map Range` is clamped and `To Min/Max` stay in [0, 1]; the noise mapping differs from the texture mapping.
8. Assignment to the active object works; repeated calls never duplicate nodes (idempotency).
9. `refresh` re-applies the current settings; live updates keep the node and link count stable.
10. Running without an active object or on a foreign material never raises.

---

## 6. Notes from Blender 5.2.3

- `Principled BSDF` inputs (5.2): `Base Color, Metallic, Roughness, IOR, Alpha, Thin Wall, Normal,
  Weight, Diffuse Roughness, Subsurface *, Specular IOR Level, Specular Tint, Anisotropic *,
  Transmission Weight, Coat *, Sheen *, Emission Color, Emission Strength, Thin Film *`
  → sockets are always looked up **by name**, never by index.
- `Map Range`: inputs `Value, From Min, From Max, To Min, To Max, Steps`; has a `clamp` property.
- `Mapping`: `vector_type` ∈ `POINT | TEXTURE | VECTOR | NORMAL`.
- `ShaderNodeTexImage.interpolation` ∈ `Linear | Closest | Cubic | Smart`.
- Colorspaces `sRGB` and `Non-Color` are available.
- `bpy.data.images.load(..., check_existing=True)` returns the **same** datablock, which is safe
  to share between materials.
- `.webp` loads correctly (verified with the real EGGER file).
- Node Wrangler ships as a **core add-on** in 5.2 (`addons_core/node_wrangler`); enable it with
  `addon_utils.enable("node_wrangler")`. Its IDs: `node.nw_select_parent_child`,
  `node.nw_swap_links`, `node.nw_add_textures_for_principled` (Ctrl+Shift+T),
  `node.nw_add_texture` (Ctrl+T), `node.nw_reset_nodes`.
- `Material.use_nodes` is deprecated in 5.x (removed in 6.0) → set conditionally.
- Blender 5.2 ships with Python 3.13.
