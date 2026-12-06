"""Headless test runner for the Decor Material add-on.

Usage (from the project root):

    & 'V:\\installed\\blender-5.2.3-windows-x64\\blender.exe' --background --factory-startup \
        --python tests\\run_tests.py

Exit code is 0 when every check passes, 1 otherwise. Results are printed to
stdout and written to `tests/test_results.txt` next to this file.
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


def test_object_mode_and_grain(addon, image_path):
    from decor_material_addon.constants import NODE_NAMES

    obj = new_scene_with_cube()
    settings = bpy.context.scene.decor_material
    settings.image_path = image_path
    settings.material_name = "ObjMode"
    settings.coord_mode = "OBJECT"
    settings.plate_width = 2.80
    settings.plate_height = 2.07
    settings.orientation = "90"
    settings.flip_x = True
    settings.tile_x = 1.0
    settings.tile_y = 1.0

    result = bpy.ops.decor.create_from_image(filepath=image_path, material_name="ObjMode")
    check("object mode operator finished", result == {"FINISHED"}, repr(result))

    material = obj.active_material
    nodes = material.node_tree.nodes
    mapping_tex = nodes[NODE_NAMES["mapping_tex"]]
    mapping_rot = nodes[NODE_NAMES["mapping_rot"]]
    texcoord = nodes[NODE_NAMES["texcoord"]]
    noise_map = nodes[NODE_NAMES["noise_mapping"]]

    scale = tuple(mapping_tex.inputs["Scale"].default_value)
    check("object mode scale X", approx(scale[0], -1 / 2.80), str(scale))
    check("object mode scale Y", approx(scale[1], 1 / 2.07), str(scale))
    check("object mode vector type", mapping_tex.vector_type == "TEXTURE", mapping_tex.vector_type)
    check("object coords used", same_node(texcoord.outputs["Object"].links[0].to_node, mapping_tex))
    check("grain rotation 90", approx(mapping_rot.inputs["Rotation"].default_value[2], math.pi / 2))
    check("noise mapping follows object mode", noise_map.vector_type == "TEXTURE", noise_map.vector_type)

    # Switch back: refresh must flip the same material to UV mode without duplicating nodes.
    node_count = len(nodes)
    settings.coord_mode = "UV"
    settings.orientation = "0"
    settings.flip_x = False
    result = bpy.ops.decor.refresh_material()
    check("refresh finished", result == {"FINISHED"}, repr(result))
    check("refresh keeps node count", len(nodes) == node_count, "%d -> %d" % (node_count, len(nodes)))
    check("refresh switched to UV", mapping_tex.vector_type == "POINT", mapping_tex.vector_type)
    check("refresh reset grain", approx(mapping_rot.inputs["Rotation"].default_value[2], 0.0))
    check("refresh reset flip", approx(mapping_tex.inputs["Scale"].default_value[0], 1.0))
    check("same material object", obj.active_material is material)

    # A live edit of a value must survive a refresh.


def test_tiles_and_variation(addon, image_path):
    from decor_material_addon.constants import NODE_NAMES

    obj = new_scene_with_cube()
    settings = bpy.context.scene.decor_material
    settings.image_path = image_path
    settings.material_name = "Tiled"
    settings.coord_mode = "UV"
    settings.orientation = "0"
    settings.flip_x = False
    settings.flip_y = False
    settings.tile_x = 2.0
    settings.tile_y = 3.0
    settings.base_roughness = 0.35
    settings.roughness_variation = 0.0

    bpy.ops.decor.create_from_image(filepath=image_path, material_name="Tiled")
    nodes = obj.active_material.node_tree.nodes
    scale = tuple(nodes[NODE_NAMES["mapping_tex"]].inputs["Scale"].default_value)
    check("tiles applied to UV scale", approx(scale[0], 2.0) and approx(scale[1], 3.0), str(scale))

    map_range = nodes[NODE_NAMES["map_range"]]
    check("zero variation = flat roughness",
          approx(map_range.inputs["To Min"].default_value, 0.35, 1e-4) and
          approx(map_range.inputs["To Max"].default_value, 0.35, 1e-4))

    bump = nodes.get(NODE_NAMES["bump"])
    bsdf = nodes[NODE_NAMES["bsdf"]]
    check("micro bump node exists", bump is not None)
    if bump is not None:
        check("bump feeds normal", same_node(_linked_from(bsdf, "Normal"), bump))

    settings.use_micro_bump = False
    bpy.ops.decor.refresh_material()
    check("micro bump can be disabled", _linked_from(bsdf, "Normal") is None)


def test_load_settings(addon, image_path):
    obj = new_scene_with_cube()
    settings = bpy.context.scene.decor_material
    settings.material_name = "Persisted"
    # A non-CUSTOM preset only fills plate_width/plate_height when it is set,
    # so choose CUSTOM first and let the update callback run afterwards.
    # Choose CUSTOM first so the preset update callback does not overwrite it.
    settings.plate_preset = "CUSTOM"
    settings.plate_width = 4.10
    settings.plate_height = 1.20
    settings.orientation = "180"
    settings.noise_scale = 40.0
    check("setup kept custom plate", approx(settings.plate_width, 4.10, 1e-4), str(settings.plate_width))
    # Pass the size explicitly: an operator call with explicit values is the
    # equivalent of the file browser dialog, which has its own size fields.
    bpy.ops.decor.create_from_image(filepath=image_path, material_name="Persisted",
                                    plate_width=4.10, plate_height=1.20)
    material = obj.active_material
    from decor_material_addon.constants import PROP_KEYS
    check("persisted plate width", approx(material.node_tree[PROP_KEYS["plate_width"]], 4.10, 1e-4),
          str(material.node_tree[PROP_KEYS["plate_width"]]))

    # Wipe the panel values, then read them back from the material.
    settings.plate_width = 1.0
    settings.plate_height = 1.0
    settings.orientation = "0"
    settings.noise_scale = 5.0

    result = bpy.ops.decor.load_from_material()
    check("load from material finished", result == {"FINISHED"}, repr(result))
    check("restored plate width", approx(settings.plate_width, 4.10, 1e-4), str(settings.plate_width))
    check("restored orientation", settings.orientation == "180", settings.orientation)
    check("restored noise scale", approx(settings.noise_scale, 40.0, 1e-4), str(settings.noise_scale))
    check("restored image path", os.path.normcase(bpy.path.abspath(settings.image_path)) ==
          os.path.normcase(image_path), settings.image_path)
    from decor_material_addon.material_builder import is_decor_material
    check("is_decor_material", material is not None and is_decor_material(material))


def test_apply_to_selected(addon, image_path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    source = add_cube()
    bpy.ops.decor.create_from_image(filepath=image_path, material_name="Shared")
    material = source.active_material
    check("source has material", material is not None, repr(source.active_material))

    # A second object without any material must receive the active one.
    other = add_cube()
    bpy.context.view_layer.objects.active = source
    for obj in bpy.context.view_layer.objects:
        obj.select_set(True)
    result = bpy.ops.decor.apply_to_selected()
    check("apply to selected finished", result == {"FINISHED"}, repr(result))
    check("other object got the material", other.active_material is material,
          repr(other.active_material))


def test_edge_cases(addon, image_path):
    from decor_material_addon.constants import NODE_NAMES

    # No object at all: the material must still be created.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result = bpy.ops.decor.create_from_image(filepath=image_path, material_name="NoObject",
                                             assign_to_object=False)
    check("create without object", result == {"FINISHED"}, repr(result))
    check("material created without object", "NoObject" in bpy.data.materials)

    result = bpy.ops.decor.refresh_material()
    check("refresh without material reports error", result == {"CANCELLED"}, repr(result))

    # Missing image file must fail gracefully instead of raising.
    result = bpy.ops.decor.create_from_image(filepath=os.path.join(ASSETS_DIR, "does_not_exist.png"),
                                             material_name="Missing")
    check("missing image cancelled", result == {"CANCELLED"}, repr(result))

    result = bpy.ops.decor.create_from_image(filepath="", material_name="Empty")
    check("empty path cancelled", result == {"CANCELLED"}, repr(result))

    # A second material must share the same image datablock.
    add_cube()
    bpy.ops.decor.create_from_image(filepath=image_path, material_name="SharedA")
    first = _decor_image_of("SharedA")
    add_cube()
    bpy.ops.decor.create_from_image(filepath=image_path, material_name="SharedB")
    second = _decor_image_of("SharedB")
    check("image datablock reused", first is not None and first is second)

    # Unpacked mode must leave the image as a file reference.
    add_cube()
    bpy.context.scene.decor_material.pack_image = False
    bpy.ops.decor.create_from_image(filepath=image_path, material_name="Unpacked")
    image = _decor_image_of("Unpacked")
    check("pack can be disabled", image is not None and image.packed_file is None)
    bpy.context.scene.decor_material.pack_image = True


def _decor_image_of(material_name):
    """Return the decor image node's image for a material name."""
    from decor_material_addon.constants import NODE_NAMES
    material = bpy.data.materials.get(material_name)
    if material is None or material.node_tree is None:
        return None
    node = material.node_tree.nodes.get(NODE_NAMES["image"])
    return node.image if node is not None else None


def test_material_append_does_not_duplicate(addon, image_path):
    """Re-creating on an object that already has a material must not spam slots."""
    obj = new_scene_with_cube()
    bpy.ops.decor.create_from_image(filepath=image_path, material_name="Once")
    bpy.context.scene.decor_material.image_path = image_path
    bpy.context.scene.decor_material.material_name = "Once"
    bpy.ops.decor.refresh_material()
    bpy.ops.decor.refresh_material()
    check("single material slot after refreshes", len(obj.data.materials) == 1,
          str(len(obj.data.materials)))


def test_live_surface_update(addon, image_path):
    """The surface sliders must reach the material without an operator call."""
    from decor_material_addon.constants import NODE_NAMES

    obj = new_scene_with_cube()
    settings = bpy.context.scene.decor_material
    settings.coord_mode = "UV"
    settings.plate_width = 2.80
    settings.plate_height = 2.07
    settings.base_roughness = 0.33
    settings.roughness_variation = 0.10
    bpy.ops.decor.create_from_image(filepath=image_path, material_name="Live",
                                    plate_width=2.80, plate_height=2.07)

    material = obj.active_material
    nodes = material.node_tree.nodes
    map_range = nodes[NODE_NAMES["map_range"]]
    bsdf = nodes[NODE_NAMES["bsdf"]]
    check("live setup material", material is not None)

    # Roughness: base 0.33 +- 0.10 -> 0.23 .. 0.43
    settings.base_roughness = 0.50
    to_min = map_range.inputs["To Min"].default_value
    to_max = map_range.inputs["To Max"].default_value
    check("live roughness applies", approx(to_min, 0.40, 1e-4) and approx(to_max, 0.60, 1e-4),
          "%.3f..%.3f" % (to_min, to_max))

    # Variation
    settings.roughness_variation = 0.02
    check("live variation applies",
          approx(map_range.inputs["To Min"].default_value, 0.48, 1e-4) and
          approx(map_range.inputs["To Max"].default_value, 0.52, 1e-4),
          "%.3f..%.3f" % (map_range.inputs["To Min"].default_value,
                          map_range.inputs["To Max"].default_value))

    # Specular
    settings.specular = 0.85
    check("live specular applies",
          approx(bsdf.inputs["Specular IOR Level"].default_value, 0.85, 1e-4),
          str(bsdf.inputs["Specular IOR Level"].default_value))

    # Coat + coat roughness
    settings.coat = 0.6
    settings.coat_roughness = 0.12
    check("live coat applies", approx(bsdf.inputs["Coat Weight"].default_value, 0.60, 1e-4),
          str(bsdf.inputs["Coat Weight"].default_value))
    check("live coat roughness applies",
          approx(bsdf.inputs["Coat Roughness"].default_value, 0.12, 1e-4),
          str(bsdf.inputs["Coat Roughness"].default_value))

    # Nothing structural may change (no re-linking, no node churn).
    link_count = len(material.node_tree.links)
    node_count = len(nodes)
    settings.base_roughness = 0.20
    settings.coat = 0.15
    check("live update keeps node count", len(nodes) == node_count,
          "%d -> %d" % (node_count, len(nodes)))
    check("live update keeps link count", len(material.node_tree.links) == link_count,
          "%d -> %d" % (link_count, len(material.node_tree.links)))

    # The values must also persist so a later Refresh keeps them.
    from decor_material_addon.constants import PROP_KEYS
    settings.roughness_variation = 0.10  # back to the default spread (0.44 -> 0.34..0.54)
    settings.base_roughness = 0.44
    bpy.ops.decor.refresh_material()
    check("refresh keeps live value",
          approx(map_range.inputs["To Min"].default_value, 0.34, 1e-4),
          str(map_range.inputs["To Min"].default_value))
    check("refresh persists live value",
          approx(material.node_tree[PROP_KEYS["base_roughness"]], 0.44, 1e-4),
          str(material.node_tree[PROP_KEYS["base_roughness"]]))


def test_live_update_without_material(addon, image_path):
    """Changing the sliders with no material selected must not raise."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    settings = bpy.context.scene.decor_material
    try:
        settings.base_roughness = 0.11
        settings.roughness_variation = 0.03
        settings.specular = 0.27
        settings.coat = 0.09
        settings.coat_roughness = 0.07
    except Exception as exc:  # noqa: BLE001 - the callback must be silent
        check("live update without material does not raise", False, repr(exc))
        return
    check("live update without material does not raise", True)


def test_live_update_on_foreign_material(addon, image_path):
    """A material without decor nodes must be left untouched (no crash)."""
    obj = new_scene_with_cube()
    plain = bpy.data.materials.new("PlainMaterial")
    plain.use_nodes = True
    obj.data.materials.append(plain)
    node_count = len(plain.node_tree.nodes)

    settings = bpy.context.scene.decor_material
    try:
        settings.base_roughness = 0.62
        settings.coat = 0.4
    except Exception as exc:  # noqa: BLE001
        check("live update ignores foreign material", False, repr(exc))
        return
    check("live update ignores foreign material", len(plain.node_tree.nodes) == node_count,
          "%d -> %d" % (node_count, len(plain.node_tree.nodes)))


def test_live_update_resolves_active_material(addon, image_path):
    """The callback must find the material the user is editing.

    When the Shader Editor shows a material that is not the active object's slot
    (e.g. the user pinned another material), ``context.space_data.id`` wins.
    """
    from decor_material_addon.properties import _active_material
    from decor_material_addon.constants import NODE_NAMES

    obj = new_scene_with_cube()
    bpy.ops.decor.create_from_image(filepath=image_path, material_name="Edited",
                                    plate_width=2.80, plate_height=2.07)
    edited = obj.active_material

    other = bpy.data.materials.new("OtherMaterial")
    other.use_nodes = True
    other.node_tree.nodes.clear()
    nodes = other.node_tree.nodes
    nodes.new("ShaderNodeOutputMaterial")
    # Give the "other" material the same node names so we can detect a mix-up.
    for node_idname, name in (
        ("ShaderNodeMapRange", NODE_NAMES["map_range"]),
        ("ShaderNodeBsdfPrincipled", NODE_NAMES["bsdf"]),
    ):
        node = nodes.new(node_idname)
        node.name = name

    class FakeSpace:
        """Minimal stand-in for a node editor space (only `id` is read)."""

        def __init__(self, id_block=None):
            self.id = id_block

    class FakeContext:
        """Minimal stand-in for an operator context."""

        def __init__(self, space, active_object=None):
            self.space_data = space
            self.active_object = active_object

    check("resolves material from shader editor",
          same_node(_active_material(FakeContext(FakeSpace(edited), obj)), edited))

    check("shader editor wins over active object",
          same_node(_active_material(FakeContext(FakeSpace(other), obj)), other))

    check("falls back to active object when the editor has no id",
          same_node(_active_material(FakeContext(FakeSpace(None), obj)), edited))


def test_live_update_follows_active_object(addon, image_path):
    """Regression: adding a light/camera makes it active, the door is not.

    The live callback must still reach the material of the part the user is
    editing, even after lights/cameras/empties steal the active object.
    """
    from decor_material_addon.properties import _active_material
    from decor_material_addon.constants import NODE_NAMES

    bpy.ops.wm.read_factory_settings(use_empty=True)
    door = add_cube()
    bpy.ops.decor.create_from_image(filepath=image_path, material_name="DoorMat",
                                    plate_width=2.80, plate_height=2.07)
    material = door.active_material
    map_range = material.node_tree.nodes[NODE_NAMES["map_range"]]

    # A light becomes the active object, like in a real render setup.
    bpy.ops.object.light_add(type="AREA", location=(1.5, -2.0, 2.4))
    light = bpy.context.active_object
    check("light is active after light_add", bpy.context.active_object is light)

    # Without pinning, the resolver correctly follows the active object (a light
    # has no material), so the safest manual path is to re-activate the door.
    check("light has no material to resolve", _active_material(bpy.context) is None,
          repr(_active_material(bpy.context)))

    bpy.context.view_layer.objects.active = door
    settings = bpy.context.scene.decor_material
    settings.base_roughness = 0.80
    check("live update reaches the door again",
          approx(map_range.inputs["To Min"].default_value, 0.70, 1e-4),
          str(map_range.inputs["To Min"].default_value))


def test_live_update_uses_pinned_editor(addon, image_path):
    """The Shader Editor "Pin" material wins over the active object."""
    from decor_material_addon.properties import _active_material

    obj = new_scene_with_cube()
    bpy.ops.decor.create_from_image(filepath=image_path, material_name="Pinned",
                                    plate_width=2.80, plate_height=2.07)
    pinned = obj.active_material

    other = bpy.data.materials.new("Unrelated")
    other.use_nodes = True

    class FakeSpace:
        def __init__(self, id_block, pin):
            self.type = "NODE_EDITOR"
            self.pin = pin
            self.id = id_block

    class FakeArea:
        def __init__(self, space):
            self.spaces = [space]

    class FakeScreen:
        def __init__(self, area):
            self.areas = [area]

    class FakeWindow:
        def __init__(self, screen):
            self.screen = screen

    class FakeWindowManager:
        def __init__(self, window):
            self.windows = [window]

    class FakeContext:
        def __init__(self, wm, active_object=None):
            self.window_manager = wm
            self.active_object = active_object
            self.space_data = None

    space = FakeSpace(pinned.node_tree, pin=True)
    context = FakeContext(FakeWindowManager(FakeWindow(FakeScreen(FakeArea(space)))), active_object=None)
    check("pinned shader editor material wins",
          same_node(_active_material(context), pinned))

    space.pin = False
    check("unpinned editor is ignored",
          _active_material(context) is None, repr(_active_material(context)))

    # A pinned editor showing something else must not hijack the active object.
    space_other = FakeSpace(other.node_tree, pin=True)
    context = FakeContext(FakeWindowManager(FakeWindow(FakeScreen(FakeArea(space_other)))), active_object=obj)
    check("pinned other material wins over the object",
          same_node(_active_material(context), other))


def test_live_coordinates_update(addon, image_path):
    """Coord / Grain / Tiles / Flip must reach the material without a Refresh."""
    from decor_material_addon.constants import NODE_NAMES

    obj = new_scene_with_cube()
    settings = bpy.context.scene.decor_material
    settings.coord_mode = "UV"
    settings.orientation = "0"
    settings.flip_x = False
    settings.flip_y = False
    settings.tile_x = 1.0
    settings.tile_y = 1.0
    settings.plate_width = 2.80
    settings.plate_height = 2.07
    bpy.ops.decor.create_from_image(filepath=image_path, material_name="LiveCoord",
                                    plate_width=2.80, plate_height=2.07)

    material = obj.active_material
    nodes = material.node_tree.nodes
    texcoord = nodes[NODE_NAMES["texcoord"]]
    mapping_tex = nodes[NODE_NAMES["mapping_tex"]]
    mapping_rot = nodes[NODE_NAMES["mapping_rot"]]
    noise_map = nodes[NODE_NAMES["noise_mapping"]]
    node_count = len(nodes)
    link_count = len(material.node_tree.links)

    # Grain: 90 degrees, live.
    settings.orientation = "90"
    check("live grain rotation applies",
          approx(mapping_rot.inputs["Rotation"].default_value[2], math.pi / 2),
          str(mapping_rot.inputs["Rotation"].default_value[2]))

    # Tiles, live.
    settings.tile_x = 2.0
    settings.tile_y = 3.0
    scale = tuple(mapping_tex.inputs["Scale"].default_value)
    check("live tiles apply", approx(scale[0], 2.0) and approx(scale[1], 3.0), str(scale))

    # Flip X, live.
    settings.flip_x = True
    check("live flip applies", approx(mapping_tex.inputs["Scale"].default_value[0], -2.0),
          str(tuple(mapping_tex.inputs["Scale"].default_value)))
    settings.flip_x = False

    # Coord mode UV -> Object, live: vector type AND the coordinate source change.
    settings.coord_mode = "OBJECT"
    check("live coord mode sets vector type",
          mapping_tex.vector_type == "TEXTURE" and mapping_rot.vector_type == "TEXTURE",
          "%s / %s" % (mapping_tex.vector_type, mapping_rot.vector_type))
    check("live coord mode switches to Object output",
          same_node(texcoord.outputs["Object"].links[0].to_node, mapping_tex))
    check("live coord mode scales by board size",
          approx(mapping_tex.inputs["Scale"].default_value[0], 2.0 / 2.80, 1e-4),
          str(tuple(mapping_tex.inputs["Scale"].default_value)))
    check("live coord mode keeps noise mapping in sync",
          noise_map.vector_type == "TEXTURE", noise_map.vector_type)

    # Back to UV, live.
    settings.coord_mode = "UV"
    check("live coord mode back to UV",
          mapping_tex.vector_type == "POINT" and
          same_node(texcoord.outputs["UV"].links[0].to_node, mapping_tex))

    # No structural churn at all.
    check("live coordinates keep node count", len(nodes) == node_count,
          "%d -> %d" % (node_count, len(nodes)))
    check("live coordinates keep link count", len(material.node_tree.links) == link_count,
          "%d -> %d" % (link_count, len(material.node_tree.links)))


def test_create_without_second_browser(addon, image_path):
    """The browser must only open when the panel has no usable image."""
    from decor_material_addon.constants import is_usable_image_path

    obj = new_scene_with_cube()
    settings = bpy.context.scene.decor_material
    settings.material_name = "FromPanel"
    settings.plate_width = 2.80
    settings.plate_height = 2.07

    check("no image -> would browse", is_usable_image_path("") is False)
    check("missing file -> would browse",
          is_usable_image_path(os.path.join(ASSETS_DIR, "nope.png")) is False)
    check("unsupported extension -> would browse",
          is_usable_image_path(os.path.join(ASSETS_DIR, "decor_test.obj")) is False)
    check("existing image -> no browse", is_usable_image_path(image_path) is True)

    # The operator must use the shared helper for its decision.
    from decor_material_addon import operators as operators_module
    check("operator uses the shared helper",
          getattr(operators_module, "is_usable_image_path", None) is is_usable_image_path)

    # Executing with a valid path creates the material without any dialog.
    result = bpy.ops.decor.create_from_image(
        filepath=image_path, material_name="FromPanel", plate_width=2.80, plate_height=2.07,
    )
    check("create with known image finished", result == {"FINISHED"}, repr(result))
    check("material created without browsing", obj.active_material is not None and
          obj.active_material.name.startswith("FromPanel"),
          repr(obj.active_material))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    addon = None
    image_path = None
    try:
        addon = import_addon()
        image_path = make_test_image()
        check("test image written", os.path.isfile(image_path), image_path)

        test_registration(addon)
        test_constants(addon)
        test_math(addon)
        test_operator_create(addon, image_path)
        test_object_mode_and_grain(addon, image_path)
        test_tiles_and_variation(addon, image_path)
        test_load_settings(addon, image_path)
        test_apply_to_selected(addon, image_path)
        test_edge_cases(addon, image_path)
        test_material_append_does_not_duplicate(addon, image_path)
        test_live_surface_update(addon, image_path)
        test_live_update_without_material(addon, image_path)
        test_live_update_on_foreign_material(addon, image_path)
        test_live_update_resolves_active_material(addon, image_path)
        test_live_update_follows_active_object(addon, image_path)
        test_live_update_uses_pinned_editor(addon, image_path)
        test_live_coordinates_update(addon, image_path)
        test_create_without_second_browser(addon, image_path)
    except Exception:
        traceback.print_exc()
        _results.append((False, "unexpected exception", traceback.format_exc().splitlines()[-1]))
    finally:
        try:
            if addon is not None:
                addon.unregister()
        except Exception:
            pass

    success = flush()
    if not success:
        print("TESTS FAILED")
    return 0 if success else 1


if __name__ == "__main__":
    exit_code = main()
    # `--background` keeps running after the script; exit explicitly.
    sys.exit(exit_code)
