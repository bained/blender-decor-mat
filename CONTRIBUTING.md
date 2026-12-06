# Contributing

Thanks for wanting to improve Decor Material!

## Reporting bugs

Please include:

- Blender version (`Help > About Blender`),
- operating system,
- the exact steps you took (panel values help a lot),
- the error from `Window > Toggle System Console` (Windows) or the terminal (Linux/macOS).

## Development setup

The add-on has no external dependencies — it only uses `bpy`.

```bash
git clone https://github.com/bained/blender-decor-mat.git
cd blender-decor-mat
```

Load it into Blender without installing:

```bash
blender --python-expr "import sys; sys.path.insert(0, r'<path-to-repo>'); import decor_material_addon as a; a.register()"
```

Or symlink/copy `decor_material_addon/` into your Blender `scripts/addons` folder and enable
**Decor Material** in Preferences.

## Before opening a pull request

Run the checks locally:

```bash
# 1. Syntax (fast, no Blender needed)
python tools/check_syntax.py

# 2. Headless test suite (151 checks)
blender --background --factory-startup --python tests/run_tests.py

# 3. Packaging still works
python tools/make_zip.py
python tools/verify_zip.py
```

The suite must stay green. If you add a feature, add a test for it in `tests/run_tests.py`.
If you change the UI or the node graph, also run `tests/render_live_check.py`, which proves
that the live sliders reach the material without pressing **Refresh**.

## Code style

- Python, 4-space indentation, lines ideally under 100 characters.
- **Code, comments and docstrings are in English.**
- Look sockets up **by name** (`bsdf.inputs["Specular IOR Level"]`), never by index —
  indices change between Blender versions.
- Anything that touches the node graph must stay **idempotent**: calling it twice must not
  duplicate nodes. Use `NODE_NAMES` from `constants.py` to find nodes again.
- Live updates must only touch socket values (no node creation/removal, no re-linking),
  so they are safe while the viewport is in `Rendered` mode.

## Versioning

`bl_info["version"]` in `decor_material_addon/__init__.py` is the single source of truth.
Bump it for every release — `tools/make_zip.py` uses it for the archive name, and the GitHub
release tag follows the same number (`v1.0.0`).

## License

By contributing you agree that your work is released under the
[GNU General Public License v3.0 or later](LICENSE).
