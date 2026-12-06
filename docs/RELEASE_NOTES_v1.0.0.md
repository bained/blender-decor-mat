# Decor Material v1.0.0

First public release. 🎉

Turn **one decor photo** (EGGER, HPL, laminate, veneer…) into a realistic furniture material
for particleboard / MDF parts — with real-world scale in meters, grain direction control and a
subtle laminate sheen.

▶️ **Video tutorial:** https://youtu.be/SKzaC8hkYpk

## Highlights

- **One image → one material.** Base Color in `sRGB`, packed into the `.blend` on request.
- **Real-world scale.** Board presets for EGGER (2800×2070, 4100×1200, …) plus a custom size.
  One board = 1 UV unit (or 1 metre in Object mode).
- **Grain direction.** 0/90/180/270° rotation and `Flip X/Y`, so the grain runs the same way
  across the whole wardrobe.
- **Live controls.** Roughness, Variation, Specular, Coat, Coat Roughness, Coord, Grain,
  Tiles and Flip update **instantly** — no Refresh needed, even in Rendered view.
- **Believable laminate.** Grain-stretched noise drives a clamped roughness breakup plus a
  subtle micro bump.
- **Node Wrangler friendly.** Clean, uniquely named nodes; `Ctrl+T`, `Ctrl+Shift+T`,
  `Alt+S`, `Alt+X` all keep working.
- **Settings travel with the material.** All values are stored on the node tree, so
  *Load Settings From Material* works even after reloading the `.blend`.

## Panel behaviour

| Image field | Button | Action |
|---|---|---|
| empty / invalid | *Choose Image and Create* | opens the file browser once |
| valid image | *Create Material from Image* | creates directly, no second dialog |

## Installation

1. Download `decor_material_addon-1.0.0.zip` below.
2. Blender → `Edit > Preferences > Add-ons > Install from Disk…`
3. Enable **Decor Material**.
4. The panel appears in the 3D Viewport and Shader Editor sidebars under **Decor Mat**.

## Requirements

- **Blender 5.x** — developed and tested on **Blender 5.2.3 LTS**.
  Blender 4.x is **not** supported.

## Known limitations

- Decor images are picked locally; no downloader for the EGGER website.
- No normal/roughness/AO maps derived from the photo (only procedural micro relief).
- No automatic UV unwrapping — that remains a standard Blender workflow.

## What's in the box

```
decor_material_addon-1.0.0.zip   the add-on (install this)
```

The repository also contains the headless test suite (151 checks), packaging helpers and the
preview renders.

## License

GPL-3.0-or-later — same as Blender itself.
