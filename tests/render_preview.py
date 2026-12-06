"""End-to-end check with a decor image, plus a preview render.

    blender --background --factory-startup --python tests/render_preview.py

Builds the material, verifies it, renders a preview of a wardrobe-like part and
writes the result to tests/output/.

Set DECOR_IMAGE to a real decor photo (for example an EGGER .webp) to preview
your own decor; otherwise the bundled sample is used.
"""

import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT_DIR = os.path.join(HERE, "output")
PROBE = os.path.join(ROOT, "_probe.txt")
IMAGE = os.environ.get("DECOR_IMAGE") or os.path.join(HERE, "assets", "decor_test.png")

sys.path.insert(0, ROOT)
import decor_material_addon as addon  # noqa: E402

lines = []


def log(text):
    lines.append(str(text))
    print(text)


def write_probe():
    with open(PROBE, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))


def run(argv=None):
    """Entry point that always leaves a readable report behind."""
    try:
        return main()
    except Exception:
        import traceback
        log("EXCEPTION:\n" + traceback.format_exc())
        return 1
    finally:
        write_probe()


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    addon.register()
    log("ADDON REGISTERED")

    if not os.path.isfile(IMAGE):
        log("MISSING IMAGE: %s" % IMAGE)
        return 1

    bpy.ops.wm.read_factory_settings(use_empty=True)
    log("ENGINE BEFORE: %r" % (bpy.context.scene.render.engine,))
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    door = bpy.context.active_object
    door.name = "Wardrobe_Door"
    # A wardrobe door: 0.6 x 1.8 x 0.018 m, origin at the bottom edge.
    door.scale = (0.30, 0.009, 0.90)
    door.location = (0.0, 0.0, 0.90)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    settings = bpy.context.scene.decor_material
    settings.plate_preset = "EGGER_2800_2070"
    settings.material_name = "Decor_Preview"
    settings.coord_mode = "UV"
    result = bpy.ops.decor.create_from_image(
        filepath=IMAGE,
        material_name="Decor_Preview",
        plate_width=2.80,
        plate_height=2.07,
    )
    log("CREATE RESULT: %r" % (result,))

    material = door.active_material
    log("MATERIAL: %r" % (material.name if material else None))
    if material is None:
        return 1

    tree = material.node_tree
    image_node = tree.nodes["Decor Image"]
    log("IMAGE: %r size=%s format=%s colorspace=%s packed=%s" % (
        image_node.image.name if image_node.image else None,
        tuple(image_node.image.size) if image_node.image else None,
        image_node.image.file_format if image_node.image else None,
        image_node.image.colorspace_settings.name if image_node.image else None,
        bool(image_node.image.packed_file) if image_node.image else None,
    ))
    log("NODES: %s" % ", ".join(sorted(n.name for n in tree.nodes)))
    log("LINKS: %d" % len(tree.links))

    # -- Render setup ------------------------------------------------------
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    log("ENGINE AFTER: %r" % (scene.render.engine,))
    try:
        scene.cycles.device = "CPU"
        scene.cycles.samples = 64
        scene.cycles.use_denoising = True
    except AttributeError:
        pass
    scene.render.resolution_x = 900
    scene.render.resolution_y = 900
    scene.render.film_transparent = False

    world = bpy.data.worlds.new("PreviewWorld")
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = (0.55, 0.57, 0.60, 1.0)
        bg.inputs["Strength"].default_value = 0.6

    bpy.ops.object.light_add(type="AREA", location=(1.6, -2.2, 2.6))
    key = bpy.context.active_object
    key.data.energy = 260.0
    key.data.size = 1.6
    key.rotation_euler = (0.75, 0.0, 0.62)

    # A soft fill light so the dark wood grain does not turn black.
    bpy.ops.object.light_add(type="AREA", location=(-2.0, -1.6, 2.0))
    fill = bpy.context.active_object
    fill.data.energy = 90.0
    fill.data.size = 2.5
    fill.rotation_euler = (0.85, 0.0, -0.95)

    # Camera framing the door from the front-right, like a furniture shot.
    # An empty at the door's centre + a Track To constraint keeps the framing
    # reliable regardless of the door dimensions.
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, 0.92))
    target = bpy.context.active_object
    target.name = "Preview_Target"

    bpy.ops.object.camera_add(location=(1.25, -2.6, 1.55))
    camera = bpy.context.active_object
    camera.data.lens = 80.0
    track = camera.constraints.new(type="TRACK_TO")
    track.target = target
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"
    scene.camera = camera
    log("CAMERA: lens=%.1f dist=%.2f" % (
        camera.data.lens,
        (camera.location - target.location).length,
    ))

    bpy.ops.object.select_all(action="DESELECT")
    door.select_set(True)
    bpy.context.view_layer.objects.active = door

    render_path = os.path.join(OUT_DIR, "decor_preview.png")
    scene.render.filepath = render_path
    bpy.ops.render.render(write_still=True)
    log("RENDER: %s exists=%s" % (render_path, os.path.isfile(render_path)))

    # -- Save a .blend with the material for manual inspection -------------
    blend_path = os.path.join(OUT_DIR, "decor_preview.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    log("BLEND: %s exists=%s" % (blend_path, os.path.isfile(blend_path)))

    return 0


if __name__ == "__main__":
    sys.exit(run())
