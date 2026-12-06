"""Verify the add-on through Blender's real add-on pipeline.

This installs the add-on the same way "Install from Disk" does: the folder is
discovered by ``addon_utils.modules()`` and enabled with ``addon_utils.enable()``.
It catches the class of errors the old single-file script produced (broken
bl_info, missing annotations, ...).

    blender --background --factory-startup --python tests/check_addon_pipeline.py
"""

import os
import shutil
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


def addons_path():
    """Return a per-user scripts/addons directory so nothing is installed globally."""
    base = bpy.utils.user_resource(
        "SCRIPTS",
        path="addons",
        create=True,
    )
    return base


def main():
    target_root = addons_path()
    target = os.path.join(target_root, ADDON_NAME)
    source = os.path.join(ROOT, ADDON_NAME)

    if os.path.isdir(target):
        shutil.rmtree(target)
    shutil.copytree(
        source,
        target,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    log("INSTALLED TO: %s" % target)

    # Refresh the module cache so the new folder is discovered.
    try:
        bpy.utils.refresh_script_paths()
    except AttributeError:
        pass
    addon_utils.modules_refresh()

    found = {module.__name__ for module in addon_utils.modules()}
    log("DISCOVERED: %s" % (ADDON_NAME in found))

    info = None
    for module in addon_utils.modules():
        if module.__name__ == ADDON_NAME:
            info = dict(getattr(module, "bl_info", {}))
            break
    log("BL_INFO: %r" % (info,))

    ok = True
    if not info:
        log("FAIL: add-on not discovered by addon_utils.modules()")
        ok = False
    else:
        for field in ("name", "version", "blender", "category"):
            if field not in info:
                log("FAIL: bl_info missing %r" % field)
                ok = False
        version = info.get("blender")
        if not (isinstance(version, tuple) and len(version) >= 2):
            log("FAIL: bl_info['blender'] is not a valid version tuple: %r" % (version,))
            ok = False
        elif tuple(version)[:1] != (5,):
            log("FAIL: bl_info['blender'] should target Blender 5.x, got %r" % (version,))
            ok = False

    try:
        result = addon_utils.enable(ADDON_NAME, default_set=True, persistent=True)
        log("ENABLE: %r" % (result,))
    except Exception as exc:  # noqa: BLE001 - report anything Blender raises
        log("FAIL: enable raised %r" % (exc,))
        ok = False

    log("ENABLED CHECK: %r" % (addon_utils.check(ADDON_NAME),))
    log("OPERATOR: %s" % hasattr(bpy.types, "DECOR_OT_create_from_image"))
    log("PANEL: %s" % hasattr(bpy.types, "DECOR_PT_viewport"))
    log("SCENE PROP: %s" % hasattr(bpy.types.Scene, "decor_material"))

    # Add-on preferences must not explode when Blender draws them.
    prefs = bpy.context.preferences.addons.get(ADDON_NAME)
    log("PREFS: %r" % (prefs is not None,))

    try:
        addon_utils.disable(ADDON_NAME, default_set=True)
        log("DISABLE: ok")
    except Exception as exc:  # noqa: BLE001
        log("FAIL: disable raised %r" % (exc,))
        ok = False
    log("AFTER DISABLE OPERATOR: %s" % hasattr(bpy.types, "DECOR_OT_create_from_image"))

    # Clean up the test installation so it cannot shadow the project copy.
    try:
        addon_utils.enable(ADDON_NAME)  # make sure nothing holds the files
        addon_utils.disable(ADDON_NAME)
    except Exception:  # noqa: BLE001
        pass
    shutil.rmtree(target, ignore_errors=True)
    log("CLEANED: %s" % (not os.path.isdir(target)))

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
