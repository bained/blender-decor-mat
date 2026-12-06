"""Create the installable zip for the Decor Material add-on.

    python tools/make_zip.py

The archive contains a single top level folder (``decor_material_addon/``), which
is what Blender's "Install from Disk" expects.
"""

import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON_NAME = "decor_material_addon"
ADDON_DIR = os.path.join(ROOT, ADDON_NAME)
DIST_DIR = os.path.join(ROOT, "dist")
IGNORE_DIRS = {"__pycache__"}
IGNORE_SUFFIXES = (".pyc", ".pyo")


def iter_files(base):
    """Yield (absolute_path, archive_name) for every file in the add-on folder."""
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORE_DIRS)
        for name in sorted(filenames):
            if name.endswith(IGNORE_SUFFIXES):
                continue
            absolute = os.path.join(dirpath, name)
            relative = os.path.relpath(absolute, base)
            yield absolute, os.path.join(ADDON_NAME, relative).replace("\\", "/")


def read_version():
    """Read the version tuple from the add-on bl_info without importing bpy."""
    init_path = os.path.join(ADDON_DIR, "__init__.py")
    with open(init_path, encoding="utf-8") as handle:
        source = handle.read()
    marker = '"version":'
    start = source.index(marker) + len(marker)
    end = source.index(")", start) + 1
    version = source[start:end].strip()
    return tuple(int(part) for part in version.strip("()").replace(" ", "").split(","))


def main():
    if not os.path.isdir(ADDON_DIR):
        print("ERROR: add-on folder not found: %s" % ADDON_DIR)
        return 1

    os.makedirs(DIST_DIR, exist_ok=True)
    version = read_version()
    zip_name = "%s-%s.zip" % (ADDON_NAME, ".".join(str(part) for part in version))
    zip_path = os.path.join(DIST_DIR, zip_name)

    files = list(iter_files(ADDON_DIR))
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for absolute, archive_name in files:
            archive.write(absolute, archive_name)

    print("Wrote %s (%d files, %d bytes)" % (zip_path, len(files), os.path.getsize(zip_path)))
    for _absolute, archive_name in files:
        print("  " + archive_name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
