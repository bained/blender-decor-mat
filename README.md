# Decor Material for Blender

Turn **a single decor photo** (EGGER, HPL, laminate, veneer…) into a ready-to-render
furniture material for particleboard / MDF parts — with **real-world scale in meters**,
**grain direction control** and a **subtle roughness breakup** for a believable laminate sheen.

Built around the Node Wrangler workflow: one click gives you a working node graph that you can
then edit freely with Node Wrangler (`Ctrl+T`, `Ctrl+Shift+T`, `Alt+S`, `Alt+X`).

[![Watch the tutorial](https://img.youtube.com/vi/SKzaC8hkYpk/maxresdefault.jpg)](https://youtu.be/SKzaC8hkYpk)

▶️ **[Video tutorial on YouTube](https://youtu.be/SKzaC8hkYpk)** — *Decor mat addon for Blender*

> 🇧🇬 Четете на български? Вижте [README_BG.md](README_BG.md).

- **Requires Blender 5.x.** Developed and tested on **Blender 5.2.3 LTS** (headless). Blender 4.x is not supported.
- 151 automated checks (`tests/run_tests.py`) pass on 5.2.3.

---

## Installation

1. Download `decor_material_addon-1.0.0.zip` from the [latest release](https://github.com/bained/blender-decor-mat/releases/latest).
2. In Blender: `Edit > Preferences > Add-ons > Install from Disk…`
3. Pick the downloaded zip.
4. Enable the checkbox next to **Decor Material**.

The panel appears in two places:

- **3D Viewport** → `N` → **Decor Mat** tab
- **Shader Editor** → `N` → **Decor Mat** tab

> Manual alternative: copy the `decor_material_addon/` folder into
> `…\Blender\<version>\scripts\addons\` and restart Blender.

---

## Quick start (a wardrobe from an EGGER decor)

1. Download the decor image from the EGGER website (`.webp`, `.png` and `.jpg` all work).
2. Select the part (for example a wardrobe door) and open `N > Decor Mat`.
3. Click **Choose Image and Create** and pick the image.
4. Adjust:
   - **Board** = `EGGER 2800 x 2070` (or whatever your board size is),
   - **Grain** = `90°` if the grain should run vertically on the door,
   - **Coords** = `UV` (default) or `Object`.
5. Done — the material is created and assigned to the active object.

Every value stays in the panel, so you can keep tweaking afterwards. Most of them
apply **live**; the **Refresh Active Material** button handles the rest.


---

## What the material does

```
UV / Object ──► Mapping (board size) ──► Mapping (grain) ──► Image (sRGB)
                                                                  │
                                    ┌─────────────────────────────┤
                                    ▼                             ▼
                             Principled BSDF ◄── Base Color   Alpha (if present)
                                    ▲
                                    │ Roughness / Normal
   Mapping (noise) ──► Noise Texture ──► Map Range (clamped) ──┘
                          └──► Bump (micro relief) ──┘
```

- **Base Color** — your image, in `sRGB`, with `Smart` interpolation (no shimmering when tiled).
- **Real-world scale** — one board = `Board W × Board H` in meters. `Tiles U/V` says how many
  times the decor repeats across the part.
- **Grain** — rotation in 0/90/180/270° plus `Flip X/Y`. This matters when parts are cut from
  different places on the board: the grain must run the same way across the whole wardrobe.
- **Roughness variation** — noise stretched along the grain (`Grain Stretch`) goes through a
  `Map Range` with `clamp`, so it can never leave `[0, 1]`. `Variation = 0` gives a uniform gloss.
- **Micro relief** — the same noise drives a subtle `Bump` for the laminate surface.
- **Coat / Specular** — for glossy (`Coat > 0`) or matt decor boards.

---

## The panel

| Section | Contents |
|---------|----------|
| **Decor Image** | image path, material name, `Pack` |
| **Real World Scale** | board size presets (EGGER), W/H, coordinate mode, grain, `Flip X/Y`, `Tiles U/V` |
| **Laminate Surface** | Roughness, Variation, Specular, Coat, Coat Roughness — **applied instantly** |
| **Roughness Breakup** | Noise Scale, Detail, Grain Stretch, Contrast, Micro Bump |

Buttons: **Create Material**, **Refresh Active Material**, **Apply To Selected**,
**Load Settings From Material**.

### Live settings (no Refresh needed)

Both **Laminate Surface** (Roughness, Variation, Specular, Coat, Coat Roughness) **and**
**Coord / Grain / Tiles / Flip** apply **immediately** while you drag a slider or pick a
dropdown value. There is no need to press *Refresh Active Material* — in **Rendered** view
the change is visible as you move the mouse.

- Only socket values are touched (plus one link for UV/Object), so no node is created or
  destroyed and the material never recompiles or flickers.
- **Which material is updated?** First the material in the active Shader Editor, then a
  **pinned** one (the pin icon in the Shader Editor), then the active object's material.
  If a light or the camera is the active object in the 3D Viewport, either pin the material
  or re-activate the part.
- **Refresh Active Material** is still there for everything else (noise, texture,
  micro bump, rebuilding the graph).

### The create button and the image field

The **Decor Image → Image** field answers "which decor am I using". The create button
adapts to it:

| Image field state | Button label | What it does |
|---|---|---|
| empty / invalid path | *Choose Image and Create* | opens the file browser once and creates the material |
| valid image | *Create Material from Image* | **creates directly** — no second dialog |

---

## Board presets

| Name | Size | Typical use |
|------|------|-------------|
| `EGGER 2800 x 2070` | 2.80 × 2.07 m | standard particleboard / MDF board |
| `EGGER 2070 x 2800` | 2.07 × 2.80 m | same board, rotated |
| `EGGER 4100 x 1200` | 4.10 × 1.20 m | HPL / compact |
| `EGGER 2800 x 1200` | 2.80 × 1.20 m | thin back panel |
| `Square 1000 x 1000` | 1.00 × 1.00 m | tests and samples |
| `Custom` | any | whatever you type |

---

## UV or Object coordinates?

- **UV** (default) — 1 UV unit = the whole board. The part UVs must be within 0…1
  (`Add > Cube` gives you that by default). Most predictable for cut lists: every door gets
  its own slice of the decor.
- **Object** — coordinates are in meters, so the texture is "locked" to the object and does
  not depend on its UVs. Requires `Ctrl+A > Scale` on the object, otherwise the object scale
  multiplies the texture scale.

---

## Settings are stored in the material

Every parameter is written as `IDProperties` on the material's node tree (`decor_*`), so:

- **Load Settings From Material** restores the panel even after reloading the `.blend`,
- you can keep several materials with different decor settings and switch between them.

---

## Node Wrangler compatibility

All nodes get unique names (`Decor …`) and colours so they never clash with Node Wrangler's
own. Once the material exists you can still:

- `Ctrl+T` — add a `Texture Coordinate` + `Mapping` pair for manual control,
- `Ctrl+Shift+T` — add normal/roughness/AO maps if you have them,
- `Alt+S` / `Alt+X` — quick links and lazy node removal.

---

## Tests

The add-on ships with a headless test suite (151 checks: unit + integration).

```bash
# Full suite — replace the Blender path with yours
blender --background --factory-startup --python tests/run_tests.py

# Proves the sliders apply WITHOUT pressing Refresh (renders before/after)
blender --background --factory-startup --python tests/render_live_check.py

# Install / enable / disable through the real add-on pipeline
blender --background --factory-startup --python tests/check_addon_pipeline.py

# Install from the packaged zip (same as "Install from Disk")
blender --background --factory-startup --python tests/check_zip_install.py

# Syntax check without Blender
python tools/check_syntax.py
```

Results are written to `tests/test_results.txt`.
`tests/render_preview.py` renders a preview with a real EGGER `.webp` into `tests/output/`.

Building the release archive and verifying it:

```bash
python tools/make_zip.py     # writes dist/decor_material_addon-<version>.zip
python tools/verify_zip.py   # checks the archive matches the sources
```

---

## Project layout

```
decor_material_addon/     the add-on package (this is what gets installed)
├─ __init__.py            bl_info, register / unregister
├─ constants.py           board presets, formats, version helpers
├─ properties.py          DecorMaterialSettings (all panel settings)
├─ material_builder.py    node graph construction (idempotent) + settings persistence
├─ operators.py           create / refresh / load / apply
└─ ui.py                  3D Viewport and Shader Editor panels
tests/                    headless tests, zip test, preview renders
tools/                    check_syntax.py, make_zip.py, verify_zip.py
dist/                     ready-to-install zip
docs/                     images used by this README
```

---

## Known limitations (v1)

- Decor images are picked locally; there is no downloader for the EGGER website.
- No normal/roughness/AO map generation from the photo (only procedural micro relief).
- No automatic UV unwrapping of the furniture — that stays a standard Blender workflow.
- `Tiles U/V` describe how many times the decor repeats, while `Board W/H` is the size of one
  repetition. They are independent on purpose.

---

## Roadmap

See [TODO.md](TODO.md) — Phase 2 (decor library with thumbnails, batch assign) and
Phase 3 (normal map from luminance, Asset Browser integration).

---

## License

[GNU General Public License v3.0 or later](LICENSE) — the same license Blender itself and
most Blender add-ons use.

---

## Credits

- Thumbnail and tutorial video: the author of this add-on.
- Inspired by the workflow of [Node Wrangler](https://docs.blender.org/manual/en/latest/addons/node/node_wrangler.html)
  (bundled with Blender).
- EGGER decor names and board sizes are trademarks of their respective owners; this add-on is
  not affiliated with EGGER.
