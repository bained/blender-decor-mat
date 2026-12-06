"""User interface for the Decor Material add-on.

Two panels share the same body: one in the 3D Viewport sidebar (where the
furniture parts live) and one in the Shader Editor sidebar (next to Node
Wrangler, which is what the workflow was modelled on).
"""

import bpy

from .constants import is_usable_image_path
from .material_builder import is_decor_material
from .operators import active_material


def _draw_image(layout, settings):
    col = layout.column(align=True)
    col.prop(settings, "image_path", text="")
    row = col.row(align=True)
    row.prop(settings, "material_name", text="Name")
    row.prop(settings, "pack_image", text="Pack", toggle=True)


def _draw_scale(layout, settings):
    col = layout.column(align=True)
    col.prop(settings, "plate_preset", text="Board")
    row = col.row(align=True)
    row.prop(settings, "plate_width", text="W")
    row.prop(settings, "plate_height", text="H")
    col.prop(settings, "coord_mode", text="Coords")

    # Grain direction + mirroring in one compact row.
    row = layout.row(align=True)
    row.prop(settings, "orientation", text="Grain")
    row.prop(settings, "flip_x", text="", icon="EVENT_SHIFT", toggle=True)
    row.prop(settings, "flip_y", text="", icon="EVENT_ALT", toggle=True)

    row = layout.row(align=True)
    row.prop(settings, "tile_x", text="Tiles U")
    row.prop(settings, "tile_y", text="Tiles V")

    hint = layout.column(align=True)
    hint.scale_y = 0.85
    hint.label(text="Coord, Grain, Tiles apply instantly", icon="PLAY")


def _draw_surface(layout, settings):
    # These sliders apply live, so the hint is there to reassure the user that
    # "Refresh Active Material" is not required for them.
    col = layout.column(align=True)
    col.prop(settings, "base_roughness", text="Roughness", slider=True)
    col.prop(settings, "roughness_variation", text="Variation", slider=True)
    col.prop(settings, "specular", text="Specular", slider=True)

    sub = col.column(align=True)
    sub.prop(settings, "coat", text="Coat", slider=True)
    if settings.coat > 0.0:
        sub.prop(settings, "coat_roughness", text="Coat Roughness", slider=True)

    hint = layout.column(align=True)
    hint.scale_y = 0.85
    hint.label(text="Applies instantly to the active material", icon="PLAY")


def _draw_noise(layout, settings):
    col = layout.column(align=True)
    col.prop(settings, "noise_scale", text="Noise Scale")
    col.prop(settings, "noise_detail", text="Detail")
    col.prop(settings, "noise_stretch", text="Grain Stretch")
    col.prop(settings, "noise_contrast", text="Contrast")

    row = col.row(align=True)
    row.prop(settings, "use_micro_bump", text="Micro Bump", toggle=True)
    if settings.use_micro_bump:
        row.prop(settings, "bump_strength", text="Strength")


def draw_decor_settings(layout, context):
    """Shared panel body - used by both panels."""
    settings = context.scene.decor_material

    header, panel = layout.panel("DECOR_PT_source", default_closed=False)
    header.label(text="Decor Image", icon="IMAGE_DATA")
    if panel:
        _draw_image(panel, settings)

    header, panel = layout.panel("DECOR_PT_scale", default_closed=False)
    header.label(text="Real World Scale", icon="MOD_MESHDEFORM")
    if panel:
        _draw_scale(panel, settings)

    header, panel = layout.panel("DECOR_PT_surface", default_closed=False)
    header.label(text="Laminate Surface", icon="NODE_MATERIAL")
    if panel:
        _draw_surface(panel, settings)

    header, panel = layout.panel("DECOR_PT_noise", default_closed=True)
    header.label(text="Roughness Breakup", icon="RNDCURVE")
    if panel:
        _draw_noise(panel, settings)


def _has_image_on_disk(path):
    """True when `path` points at an existing file with a supported extension."""
    return is_usable_image_path(path)


def _draw_actions(layout, context):
    settings = context.scene.decor_material
    material = active_material(context)
    has_image = _has_image_on_disk(settings.image_path)

    # -- Create -----------------------------------------------------------
    # With an image already chosen above, this creates the material directly.
    # Without one, it opens the file browser once.
    col = layout.column(align=True)
    if has_image:
        label = "Create Material from Image"
        op = col.operator("decor.create_from_image", text=label, icon="MATERIAL")
        op.material_name = settings.material_name
        op.plate_width = settings.plate_width
        op.plate_height = settings.plate_height
        op.filepath = settings.image_path
        op.assign_to_object = settings.assign_to_object
        col.prop(settings, "assign_to_object", text="Assign to Active Object")
    else:
        op = col.operator("decor.create_from_image", text="Choose Image and Create", icon="FILEBROWSER")
        op.material_name = settings.material_name
        op.plate_width = settings.plate_width
        op.plate_height = settings.plate_height
        op.assign_to_object = settings.assign_to_object
        col.prop(settings, "assign_to_object", text="Assign to Active Object")
        hint = layout.column(align=True)
        hint.scale_y = 0.85
        hint.label(text="No image selected yet", icon="INFO")

    # -- Material actions --------------------------------------------------
    # Separate blocks with a spacer so the buttons do not read as one stack.
    layout.separator(factor=1.2)

    sub = layout.column(align=True)
    sub.enabled = material is not None
    sub.operator("decor.refresh_material", text="Refresh Active Material", icon="FILE_REFRESH")

    layout.separator(factor=1.0)

    sub = layout.column(align=True)
    sub.enabled = material is not None
    sub.operator("decor.apply_to_selected", text="Apply To Selected", icon="LINKED")

    layout.separator(factor=1.0)
    sub = layout.column(align=True)
    sub.enabled = material is not None and is_decor_material(material)
    sub.operator("decor.load_from_material", text="Load Settings From Material", icon="IMPORT")

    if material is not None:
        info = layout.column(align=True)
        info.label(text="Active: %s" % material.name, icon="MATERIAL")
        if is_decor_material(material):
            image = material.node_tree.nodes.get("Decor Image")
            if image is not None and image.image is not None:
                width = image.image.size[0]
                height = image.image.size[1]
                info.label(text="Image: %d x %d px" % (width, height), icon="INFO")
        else:
            info.label(text="No decor nodes on this material", icon="INFO")


class DECOR_PT_viewport(bpy.types.Panel):
    """Decor Material panel in the 3D Viewport sidebar"""

    bl_idname = "DECOR_PT_viewport"
    bl_label = "Decor Material"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Decor Mat"

    def draw(self, context):
        layout = self.layout
        draw_decor_settings(layout, context)
        _draw_actions(layout, context)


class DECOR_PT_shader(bpy.types.Panel):
    """Decor Material panel in the Shader Editor sidebar"""

    bl_idname = "DECOR_PT_shader"
    bl_label = "Decor Material"
    bl_space_type = "NODE_EDITOR"
    bl_region_type = "UI"
    bl_category = "Decor Mat"

    @classmethod
    def poll(cls, context):
        space = context.space_data
        return space is not None and getattr(space, "tree_type", "") == "ShaderNodeTree"

    def draw(self, context):
        layout = self.layout
        draw_decor_settings(layout, context)
        _draw_actions(layout, context)


CLASSES = (
    DECOR_PT_viewport,
    DECOR_PT_shader,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)