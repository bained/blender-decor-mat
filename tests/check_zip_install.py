"""Install the packaged zip the same way "Install from Disk" does.

    blender --background --factory-startup --python tests/check_zip_install.py

Uses ``bpy.ops.preferences.addon_install(filepath=...)`` on the archive in
``dist/``, then enables and disables it.
"""

import glob
import os
import sys

import addon_utils
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PROBE = os.path.join(ROOT, "_probe.txt")
ADDON_NAME = "decor_material_addon"

lines = []


def log(text):
    lines.append(str(text))
    print(text)


def main():
    archives = sorted(glob.glob(os.path.join(ROOT, "dist", "%s-*.zip" % ADDON_NAME)))
    if not archives:
        log("FAIL: no archive in dist/ - run tools/make_zip.py first")
        return 1
    archive = archives[-1]
    log("ARCHIVE: %s" % archive)

    result = bpy.ops.preferences.addon_install(filepath=archive)
    log("INSTALL: %r" % (result,))

    addon_utils.modules_refresh()
    discovered = {module.__name__ for module in addon_utils.modules()}
    log("DISCOVERED: %s" % (ADDON_NAME in discovered))

    result = bpy.ops.preferences.addon_enable(module=ADDON_NAME)
    log("ENABLE: %r" % (result,))
    log("OPERATOR: %s" % hasattr(bpy.types, "DECOR_OT_create_from_image"))
    log("PANEL: %s" % hasattr(bpy.types, "DECOR_PT_viewport"))

    result = bpy.ops.preferences.addon_disable(module=ADDON_NAME)
    log("DISABLE: %r" % (result,))
    log("OPERATOR AFTER DISABLE: %s" % hasattr(bpy.types, "DECOR_OT_create_from_image"))

    ok = (hasattr(bpy.types, "DECOR_PT_viewport") is False)
    log("RESULT: %s" % ("OK" if ok else "FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        import traceback
        lines.append("EXCEPTION:\n" + traceback.format_exc())
        code = 1
    with open(PROBE, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    sys.exit(code)
