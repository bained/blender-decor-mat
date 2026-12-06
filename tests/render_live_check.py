"""Prove that the surface sliders apply without pressing "Refresh".

Renders the same door twice: once with the default surface and once after only
changing Roughness/Specular/Coat through the scene settings (no operator call).
The two renders must differ, which is only possible when the live `update`
callback reached the material.

    blender --background --factory-startup --python tests/render_live_check.py
"""

import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT_DIR = os.path.join(HERE, "output")
PROBE = os.path.join(ROOT, "_probe.txt")
# Bundled decor sample (procedural grain, committed with the repo).
IMAGE = os.path.join(HERE, "assets", "decor_test.png")

sys.path.insert(0, ROOT)
import decor_material_addon as addon  # noqa: E402

lines = []


def log(text):
    lines.append(str(text))
    print(text)


def render_to(path):
    scene = bpy.context.scene
    scene.render.filepath = path
    # A fixed seed keeps Cycles deterministic, so any pixel difference comes
    # from the material and not from sampling noise.
    try:
        scene.cycles.seed = 0
        scene.cycles.use_animated_seed = False
    except AttributeError:
        pass
    bpy.ops.render.render(write_still=True)
    return os.path.isfile(path)


def image_bytes(path):
    with open(path, "rb") as handle:
        return handle.read()


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    addon.register()

    if not os.path.isfile(IMAGE):
        log("SKIP: no test image at %s" % IMAGE)
        return 0

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    door = bpy.context.active_object
    door.scale = (0.30, 0.009, 0.90)
    door.location = (0.0, 0.0, 0.90)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    result = bpy.ops.decor.create_from_image(
        filepath=IMAGE, material_name="Decor_Sample", plate_width=2.80, plate_height=2.07,
    )
    log("CREATE: %r" % (result,))
    material = door.active_material
    if material is None:
        log("FAIL: no material")
        return 1

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    try:
        scene.cycles.device = "CPU"
        scene.cycles.samples = 24
        scene.cycles.use_denoising = False
    except AttributeError:
        pass
    scene.render.resolution_x = 420
    scene.render.resolution_y = 420

    world = bpy.data.worlds.new("LiveWorld")
    scene.world = world
    bg = world.node_tree.nodes.get("Background") if world.node_tree else None
    if bg is not None:
        bg.inputs["Color"].default_value = (0.5, 0.5, 0.55, 1.0)
        bg.inputs["Strength"].default_value = 0.7

    bpy.ops.object.light_add(type="AREA", location=(1.5, -2.0, 2.4))
    light = bpy.context.active_object
    light.data.energy = 400.0
    light.data.size = 1.8
    light.rotation_euler = (0.8, 0.0, 0.65)

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, 0.92))
    target = bpy.context.active_object
    bpy.ops.object.camera_add(location=(1.0, -2.2, 1.5))
    camera = bpy.context.active_object
    camera.data.lens = 80.0
    track = camera.constraints.new(type="TRACK_TO")
    track.target = target
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"
    scene.camera = camera

    bpy.context.view_layer.update()

    # Keep the door as the active object: the live callback resolves the
    # material through the active object, exactly like the panel does.
    bpy.ops.object.select_all(action="DESELECT")
    door.select_set(True)
    bpy.context.view_layer.objects.active = door

    before = os.path.join(OUT_DIR, "live_before.png")
    after = os.path.join(OUT_DIR, "live_after.png")
    log("RENDER BEFORE: %s" % render_to(before))

    # ---- the only change: the four sliders, NO operator call ------------
    settings = scene.decor_material
    settings.base_roughness = 0.75
    settings.roughness_variation = 0.05
    settings.specular = 0.05
    settings.coat = 1.0
    settings.coat_roughness = 0.30

    nodes = material.node_tree.nodes
    map_range = nodes.get("Decor Roughness Range")
    bsdf = nodes.get("Decor Principled")
    to_min = map_range.inputs["To Min"].default_value
    to_max = map_range.inputs["To Max"].default_value
    specular = bsdf.inputs["Specular IOR Level"].default_value
    coat = bsdf.inputs["Coat Weight"].default_value
    coat_roughness = bsdf.inputs["Coat Roughness"].default_value
    log("MAP RANGE To Min/Max: %.3f / %.3f" % (to_min, to_max))
    log("SPECULAR: %.3f" % specular)
    log("COAT WEIGHT: %.3f" % coat)
    log("COAT ROUGHNESS: %.3f" % coat_roughness)

    # The sockets must already hold the new values - that is the whole point.
    sockets_updated = (
        abs(to_min - 0.70) < 1e-4 and abs(to_max - 0.80) < 1e-4 and
        abs(specular - 0.05) < 1e-4 and abs(coat - 1.0) < 1e-4 and
        abs(coat_roughness - 0.30) < 1e-4
    )
    log("SOCKETS UPDATED WITHOUT REFRESH: %s" % sockets_updated)

    log("RENDER AFTER: %s" % render_to(after))

    differs = image_bytes(before) != image_bytes(after)
    log("IMAGES DIFFER: %s" % differs)
    ok = sockets_updated and differs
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
