"""Verify the dist archive matches the current add-on sources."""

import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON = "decor_material_addon"
ZIP = os.path.join(ROOT, "dist", "%s-1.0.0.zip" % ADDON)

markers = {
    "properties.py": ("_on_surface_update", "_material_owning_tree", "_material_from_pinned_editors"),
    "material_builder.py": ("apply_surface_settings",),
    "ui.py": ("Applies instantly to the active material",),
    "operators.py": ("from .properties import _active_material",),
}

lines = []
with zipfile.ZipFile(ZIP) as archive:
    names = archive.namelist()
    lines.append("ARCHIVE: %s" % ZIP)
    for name in sorted(names):
        lines.append("  %-42s %6d bytes" % (name, archive.getinfo(name).file_size))

    lines.append("")
    lines.append("MARKER CHECK (new live-update code present in the archive):")
    ok = True
    for filename, needles in markers.items():
        member = "%s/%s" % (ADDON, filename)
        if member not in names:
            lines.append("  MISSING FILE %s" % member)
            ok = False
            continue
        source = archive.read(member).decode("utf-8")
        for needle in needles:
            found = needle in source
            ok = ok and found
            lines.append("  %-40s %s" % (needle[:38], "OK" if found else "NOT FOUND"))

    lines.append("")
    lines.append("IDENTICAL TO SOURCE FILES:")
    for name in sorted(names):
        member = name.replace("\\", "/")
        if not member.startswith(ADDON + "/"):
            continue
        relative = member[len(ADDON) + 1:]
        disk = os.path.join(ROOT, ADDON, relative.replace("/", os.sep))
        if not os.path.isfile(disk):
            lines.append("  %-30s only in archive" % relative)
            continue
        with open(disk, "rb") as handle:
            same = handle.read() == archive.read(member)
        ok = ok and same
        lines.append("  %-30s %s" % (relative, "identical" if same else "DIFFERS"))
    lines.append("")
    lines.append("RESULT: %s" % ("UP TO DATE" if ok else "OUT OF DATE - rerun tools/make_zip.py"))

with open(os.path.join(ROOT, "_v.txt"), "w", encoding="utf-8") as handle:
    handle.write("\n".join(lines))
print("\n".join(lines))
sys.exit(0 if ok else 1)
