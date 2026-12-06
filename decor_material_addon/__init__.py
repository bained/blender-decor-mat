"""Decor Material - build furniture decor materials from a single image.

Modelled on the "Node Wrangler" workflow: load a local decor image (EGGER,
HPL, laminate...), project it with a real world board size in meters and add a
subtle, grain aware roughness breakup for a believable laminate sheen.

Blender 5.x add-on. Developed and tested on Blender 5.2.3 LTS.
"""

bl_info = {
    "name": "Decor Material",
    "author": "bained",
    "version": (1, 0, 0),
    "blender": (5, 0, 0),
    "location": "3D Viewport > Sidebar (N) > Decor Mat | Shader Editor > Sidebar (N) > Decor Mat",
    "description": "Create a real-world scaled decor material (EGGER boards) from a single image",
    "warning": "",
    "doc_url": "https://github.com/bained/blender-decor-mat#readme",
    "tracker_url": "https://github.com/bained/blender-decor-mat/issues",
    "support": "COMMUNITY",
    "category": "Material",
}

import importlib
import sys

if "bpy" in locals():  # pragma: no cover - reload support when run from the text editor
    importlib.reload(constants)  # noqa: F821
    importlib.reload(properties)  # noqa: F821
    importlib.reload(material_builder)  # noqa: F821
    importlib.reload(operators)  # noqa: F821
    importlib.reload(ui)  # noqa: F821
else:
    from . import constants, properties, material_builder, operators, ui

# Make submodules importable in a predictable order (helps the headless tests).
_MODULES = (constants, properties, material_builder, operators, ui)


def register():
    properties.register()
    operators.register()
    ui.register()


def unregister():
    ui.unregister()
    operators.unregister()
    properties.unregister()


if __name__ == "__main__":  # pragma: no cover - running the file directly
    register()
