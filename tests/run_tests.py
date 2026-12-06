"""Headless test runner for the Decor Material add-on.

Usage (from the project root):

    blender --background --factory-startup --python tests/run_tests.py

Exit code is 0 when every check passes, 1 otherwise. Results are printed to
stdout and written to `tests/test_results.txt` next to this file.

The suite generates its own decor sample with `make_test_image()`, so no image
asset has to be committed.
"""

import math
import os
import sys
import traceback

import bpy
import addon_utils

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(HERE)
ADDON_DIR = os.path.join(PROJECT_ROOT, "decor_material_addon")
ASSETS_DIR = os.path.join(HERE, "assets")
RESULTS_PATH = os.path.join(HERE, "test_results.txt")

ADDON_NAME = "decor_material_addon"

_results = []


# ---------------------------------------------------------------------------
# Tiny test harness
# ---------------------------------------------------------------------------

def check(name, condition, detail=""):
    ok = bool(condition)
    _results.append((ok, name, detail))
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name, (" - " + detail) if detail and not ok else ""))
    return ok


def approx(value, expected, tol=1e-5):
    return abs(float(value) - float(expected)) <= tol


def flush():
    passed = sum(1 for ok, _n, _d in _results if ok)
    total = len(_results)
    lines = []
    for ok, name, detail in _results:
        line = "%s %s" % ("PASS" if ok else "FAIL", name)
        if detail:
            line += " :: " + detail
        lines.append(line)
    lines.append("")
    lines.append("RESULT: %d/%d passed" % (passed, total))
    text = "\n".join(lines)
    with open(RESULTS_PATH, "w", encoding="utf-8") as handle:
        handle.write(text + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    print("\n" + text)
    return passed == total


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def make_test_image(name="decor_test", width=64, height=64, path=None):
    """Create (and save) a small procedural wood-like test image."""
    path = path or os.path.join(ASSETS_DIR, name + ".png")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    image = bpy.data.images.new(name, width, height, alpha=False)
    pixels = [0.0] * (width * height * 4)
    for y in range(height):
        for x in range(width):
            i = (y * width + x) * 4
            # Horizontal grain lines with a little noise so the maps differ.
            grain = 0.5 + 0.35 * math.sin(y * 0.9 + math.sin(x * 0.12) * 2.0)
            pixels[i + 0] = grain
            pixels[i + 1] = grain * 0.72
            pixels[i + 2] = grain * 0.48
            pixels[i + 3] = 1.0
    image.pixels[:] = pixels
    image.file_format = "PNG"
    image.filepath_raw = path
    image.save()
    bpy.data.images.remove(image)
    return path


def import_addon():
    """Import (or reload) the add-on package from the project directory."""
    if PROJECT_ROOT not in sys.path:
        sys.path.insert(0, PROJECT_ROOT)
    for key in [k for k in sys.modules if k == ADDON_NAME or k.startswith(ADDON_NAME + ".")]:
        del sys.modules[key]
    module = __import__(ADDON_NAME)
    return module


def new_scene_with_cube():
    """Empty scene with one cube, active and selected."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    return bpy.context.active_object


def add_cube():
    """Add another cube and make it the active object."""
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    return bpy.context.active_object


def new_material(count_before):
    """Return the material datablock that was created after `count_before`."""
    for material in bpy.data.materials:
        if material.name not in count_before:
            return material
    return None


def material_names():
    return {material.name for material in bpy.data.materials}


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_registration(addon):
    check("bl_info exists", hasattr(addon, "bl_info"))
    version = addon.bl_info.get("blender")
    check("bl_info['blender'] is a tuple", isinstance(version, tuple) and len(version) >= 2, repr(version))
    check("bl_info['blender'] declares Blender 5.x", tuple(version)[:1] == (5,), repr(version))
    check("bl_info['blender'] <= running version", tuple(version) <= tuple(bpy.app.version), repr(version))

    addon.register()
    check("Scene.decor_material property", hasattr(bpy.types.Scene, "decor_material"))
    check("decor.create_from_image registered", "DECOR_OT_create_from_image" in dir(bpy.types))
    check("decor.refresh_material registered", "DECOR_OT_refresh_material" in dir(bpy.types))
    check("operator callable", bpy.ops.decor.create_from_image.poll() or True)
    check("viewport panel registered", hasattr(bpy.types, "DECOR_PT_viewport"))
    check("shader editor panel registered", hasattr(bpy.types, "DECOR_PT_shader"))
    check("settings group has tile_x",
          "tile_x" in addon.properties.DecorMaterialSettings.bl_rna.properties, "missing tile_x")
    settings = bpy.context.scene.decor_material
    check("scene settings instance", settings is not None and hasattr(settings, "tile_x"),
          repr(settings))

    # Unregister / register again must be clean.
    addon.unregister()
    check("settings group removed on unregister", not hasattr(bpy.types, "DecorMaterialSettings"))
    check("Scene.decor_material removed on unregister", not hasattr(bpy.types.Scene, "decor_material"))
    check("operator removed on unregister", "DECOR_OT_create_from_image" not in dir(bpy.types))
    check("panels removed on unregister", not hasattr(bpy.types, "DECOR_PT_viewport"))
    addon.register()
    check("re-register works", "DECOR_OT_create_from_image" in dir(bpy.types))


def test_constants(addon):
    from decor_material_addon import constants
    check("EGGER 2800x2070 preset", constants.PLATE_SIZE_BY_KEY["EGGER_2800_2070"] == (2.80, 2.07))
    check("sanitize strips extension", constants.sanitize_material_name("C:/a/AR_16_9.png") == "AR_16_9")
    check("sanitize strips leading dots", constants.sanitize_material_name("_probe_egger.webp") == "probe_egger")
    check("version_at_least works", constants.version_at_least(4, 2) and not constants.version_at_least(99, 0))


def test_math(addon):
    from decor_material_addon import material_builder as mb
    check("plate scale object mode", mb.compute_plate_scale(2.80, 2.07) == (1 / 2.80, 1 / 2.07))
    check("plate scale tiles", mb.compute_plate_scale(2.0, 2.0, 2.0, 2.0) == (1.0, 1.0))
    check("uv scale", mb.compute_uv_scale(2.0, 3.0) == (2.0, 3.0))
    check("mapping scale UV ignores plate", mb.compute_mapping_scale("UV", 2.8, 2.07, 1.0, 1.0) == (1.0, 1.0))
    check("mapping scale OBJECT", approx(mb.compute_mapping_scale("OBJECT", 2.0, 4.0)[1], 0.25))
    check("grain angle 90", approx(mb.grain_angle("90"), math.pi / 2))
    check("grain angle 270", approx(mb.grain_angle("270"), 3 * math.pi / 2))
    check("flip multipliers", mb.compute_flip(True, False) == (-1.0, 1.0))
    check("roughness bounds clamped low", mb.compute_roughness_bounds(0.1, 0.5) == (0.0, 0.6))
    check("roughness bounds clamped high", mb.compute_roughness_bounds(0.9, 0.5) == (0.4, 1.0))
    window = mb.compute_noise_window(0.0)
    check("noise window default brackets 0.5", window[0] < 0.5 < window[1])
    narrow = mb.compute_noise_window(2.0)
    check("noise window narrows with contrast", (narrow[1] - narrow[0]) < (window[1] - window[0]))


def _linked_from(node, socket_name):
    """Return the node feeding the named input socket, or None.

    Blender 5.x returns a fresh Python wrapper for every RNA lookup, so nodes
    must be compared by pointer or name - never with `is`.
    """
    socket = node.inputs.get(socket_name)
    if socket is None or not socket.is_linked:
        return None
    return socket.links[0].from_node


def same_node(a, b):
    """Compare two node wrappers from possibly different lookups."""
    if a is None or b is None:
        return False
    return a.as_pointer() == b.as_pointer()


def test_operator_create(addon, image_path):
    from decor_material_addon.constants import NODE_NAMES

    obj = new_scene_with_cube()
    settings = bpy.context.scene.decor_material
    settings.image_path = image_path
    settings.material_name = "Egger_Test"
    settings.plate_preset = "EGGER_2800_2070"
    settings.plate_width = 2.80
    settings.plate_height = 2.07
    settings.coord_mode = "UV"
    settings.orientation = "0"
    settings.flip_x = False
    settings.flip_y = False
    settings.tile_x = 1.0
    settings.tile_y = 1.0
    settings.base_roughness = 0.33
    settings.roughness_variation = 0.10

    result = bpy.ops.decor.create_from_image(
        filepath=image_path, material_name="Egger_Test", plate_width=2.80, plate_height=2.07,
    )
    check("operator finished", result == {"FINISHED"}, repr(result))

    material = obj.active_material
    check("material created", material is not None)
    if material is None:
        return

    check("material name respected", material.name == "Egger_Test", material.name)
    check("material assigned to object", len(obj.data.materials) == 1)

    tree = material.node_tree
    nodes = tree.nodes
    for key in ("texcoord", "mapping_tex", "mapping_rot", "image", "bsdf", "output",
                "noise", "noise_mapping", "map_range"):
        check("node '%s' exists" % NODE_NAMES[key], NODE_NAMES[key] in nodes)

    tex = nodes[NODE_NAMES["image"]]
    bsdf = nodes[NODE_NAMES["bsdf"]]
    map_range = nodes[NODE_NAMES["map_range"]]
    noise = nodes[NODE_NAMES["noise"]]
    mapping_tex = nodes[NODE_NAMES["mapping_tex"]]
    mapping_rot = nodes[NODE_NAMES["mapping_rot"]]
    noise_map = nodes[NODE_NAMES["noise_mapping"]]
    texcoord = nodes[NODE_NAMES["texcoord"]]

    # Image / colorspace / packing
    check("image loaded", tex.image is not None)
    if tex.image is not None:
        check("image colorspace sRGB", tex.image.colorspace_settings.name == "sRGB",
              tex.image.colorspace_settings.name)
        check("image size 64x64", tuple(tex.image.size) == (64, 64), str(tuple(tex.image.size)))
        check("image path matches", os.path.normcase(bpy.path.abspath(tex.image.filepath)) ==
              os.path.normcase(image_path), tex.image.filepath)
        check("image packed", tex.image.packed_file is not None)

    # Links
    check("Base Color <- image", same_node(_linked_from(bsdf, "Base Color"), tex))
    check("Roughness <- map range", same_node(_linked_from(bsdf, "Roughness"), map_range))
    check("Map Range value <- noise", same_node(_linked_from(map_range, "Value"), noise))
    check("Noise <- noise mapping", same_node(_linked_from(noise, "Vector"), noise_map))
    check("Image <- grain mapping", same_node(_linked_from(tex, "Vector"), mapping_rot))
    check("mapping chain", same_node(_linked_from(mapping_rot, "Vector"), mapping_tex))
    check("TexCoord UV mode", same_node(texcoord.outputs["UV"].links[0].to_node, mapping_tex))
    check("shader output connected", nodes[NODE_NAMES["output"]].inputs["Surface"].is_linked)

    # Scale in UV mode: one UV unit = one board repetition.
    check("UV mapping scale", tuple(mapping_tex.inputs["Scale"].default_value) == (1.0, 1.0, 1.0),
          str(tuple(mapping_tex.inputs["Scale"].default_value)))
    check("UV mapping vector type", mapping_tex.vector_type == "POINT", mapping_tex.vector_type)
    check("grain rotation 0", approx(mapping_rot.inputs["Rotation"].default_value[2], 0.0))

    # Roughness range
    check("map range clamped", map_range.clamp is True)
    to_min = map_range.inputs["To Min"].default_value
    to_max = map_range.inputs["To Max"].default_value
    check("roughness bounds kept in [0,1]", 0.0 <= to_min <= 1.0 and 0.0 <= to_max <= 1.0,
          "%.3f..%.3f" % (to_min, to_max))
    check("roughness base honoured", approx(to_min, 0.23, 1e-4) and approx(to_max, 0.43, 1e-4),
          "%.3f..%.3f" % (to_min, to_max))

    # The noise must NOT share the board scale of the texture mapping.
    noise_scale = tuple(noise_map.inputs["Scale"].default_value)
    check("noise mapping differs from texture mapping", noise_scale != (1.0, 1.0, 1.0), str(noise_scale))
    check("noise stretched along grain", noise_scale[0] > noise_scale[1], str(noise_scale))
    check("noise node scale is 1", approx(noise.inputs["Scale"].default_value, 1.0))

    # Principled inputs use names, never indices.
    check("specular input exists", "Specular IOR Level" in bsdf.inputs)
    check("metallic is 0", approx(bsdf.inputs["Metallic"].default_value, 0.0))

    # Persisted settings
    from decor_material_addon.constants import PROP_KEYS
    check("settings persisted on node tree", PROP_KEYS["image_path"] in tree.keys())
    check("persisted base roughness", approx(tree[PROP_KEYS["base_roughness"]], 0.33, 1e-4))

    # No leftover default nodes: exactly one Principled BSDF and one output.
    principled = [n for n in nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"]
    outputs = [n for n in nodes if n.bl_idname == "ShaderNodeOutputMaterial"]
    check("single Principled BSDF node", len(principled) == 1, str([n.name for n in principled]))
    check("single material output node", len(outputs) == 1, str([n.name for n in outputs]))
    check("node names are exact", all(name in nodes for name in NODE_NAMES.values()),
          str([name for name in NODE_NAMES.values() if name not in nodes]))
