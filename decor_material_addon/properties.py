"""Properties for the Decor Material add-on.

A single `DecorMaterialSettings` group holds everything needed to build a decor
material. It lives on the Scene so the panel keeps its state between operator
calls, and every value is also written into the material's node tree so a
material can be refreshed later (even after reloading the .blend).
"""

import bpy
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    PointerProperty,
    StringProperty,
)

from .constants import (
    COORD_MODE_ITEMS,
    FILTER_GLOB,  # noqa: F401  (re-exported for the file browser filters)
    ORIENTATION_ITEMS,
    PLATE_PRESET_ENUM,
    PLATE_SIZE_BY_KEY,
)


def _active_material(context):
    """Return the material being edited right now, or None.

    Resolution order (same idea as Blender's own "active material" notions):

    1. the material shown by the node editor (`space_data.id`),
    2. the pinned material of any node editor area in the workspace,
    3. the active object's active material,
    4. the first material slot of the active object.

    Kept local (instead of importing `operators.active_material`) because
    `operators` imports this module - importing it here would be circular.
    """
    material = _material_from_space(getattr(context, "space_data", None))
    if material is not None:
        return material

    material = _material_from_pinned_editors(context)
    if material is not None:
        return material

    obj = getattr(context, "active_object", None)
    if obj is None:
        return None
    material = getattr(obj, "active_material", None)
    if material is not None:
        return material

    materials = getattr(getattr(obj, "data", None), "materials", None) or ()
    for slot in materials:
        if slot is not None:
            return slot
    return None


def _material_from_space(space):
    """Material exposed by a node editor space, if any."""
    space_id = getattr(space, "id", None) if space is not None else None
    if space_id is None:
        return None
    if isinstance(space_id, bpy.types.Material):
        return space_id
    if isinstance(space_id, bpy.types.ShaderNodeTree):
        return _material_owning_tree(space_id)
    return None


def _material_owning_tree(node_tree):
    """Find the material that owns `node_tree`.

    `node_tree.id_data` points back at the tree itself in 5.x, so the material
    has to be looked up by pointer.
    """
    target = node_tree.as_pointer()
    for material in bpy.data.materials:
        tree = material.node_tree
        if tree is not None and tree.as_pointer() == target:
            return material
    return None


def _material_from_pinned_editors(context):
    """Material pinned in a Shader Editor ("Pin" icon), across all windows.

    Pinning is how you keep working on one material while the 3D Viewport has
    some other object (a light, a camera...) active - so it takes priority over
    the active object here.
    """
    window_manager = getattr(context, "window_manager", None)
    for window in getattr(window_manager, "windows", None) or ():
        screen = getattr(window, "screen", None)
        if screen is None:
            continue
        for area in getattr(screen, "areas", None) or ():
            for sub_space in getattr(area, "spaces", None) or ():
                if getattr(sub_space, "type", "") != "NODE_EDITOR":
                    continue
                if not getattr(sub_space, "pin", False):
                    continue
                material = _material_from_space(sub_space)
                if isinstance(material, bpy.types.Material):
                    return material
    return None


def _on_surface_update(self, context):
    """Live-apply the surface sliders to the active material.

    Roughness, Variation, Specular and Coat live in the material itself, so they
    can be pushed straight into the node sockets on every slider drag. That is
    what makes the Rendered viewport react instantly without pressing
    "Refresh Active Material".
    """
    _live_apply(self, context, "surface")


def _on_coordinates_update(self, context):
    """Live-apply Coord / Grain / Tiles / Flip (and the board size) to the material."""
    _live_apply(self, context, "coordinates")


def _live_apply(settings, context, kind):
    """Push the current settings into the active material's nodes.

    `kind` selects the cheap partial update to run: "surface" (ranges and BSDF
    values) or "coordinates" (mapping values and the UV/Object source).
    """
    if context is None or settings is None:
        return
    material = _active_material(context)
    if material is None:
        return

    # Imported lazily: the builder does not depend on this module, but keeping
    # the import inside the callback also avoids any start-up import ordering
    # surprises when Blender registers the add-on.
    from .material_builder import apply_coordinate_settings, apply_surface_settings

    if kind == "coordinates":
        apply_coordinate_settings(material, settings)
    else:
        apply_surface_settings(material, settings)

    # Make sure the change is visible even if the depsgraph was not tagged.
    view_layer = getattr(context, "view_layer", None)
    if view_layer is not None:
        view_layer.update()


def _on_plate_update(self, context):
    """Copy the preset board size into the manual width/height fields.

    `CUSTOM` keeps the current values; every other preset overwrites them, so
    switching e.g. from EGGER 2800x2070 to CUSTOM does not silently keep the old
    board size.
    """
    size = PLATE_SIZE_BY_KEY.get(self.plate_preset)
    if size and size[0] > 0.0 and size[1] > 0.0:
        self.plate_width = size[0]
        self.plate_height = size[1]


class DecorMaterialSettings(bpy.types.PropertyGroup):
    """All settings required to build one decor material."""

    # -- Source image -------------------------------------------------------
    image_path: StringProperty(
        name="Image",
        description="Local decor image (.png, .jpg, .webp, .tif ...)",
        subtype="FILE_PATH",
        default="",
    )
    material_name: StringProperty(
        name="Material Name",
        description="Name of the created material (empty = derived from the image file name)",
        default="",
    )

    # -- Real world scale ---------------------------------------------------
    plate_preset: EnumProperty(
        name="Board Size",
        description="Physical size of one decor repetition (one board)",
        items=PLATE_PRESET_ENUM,
        default="EGGER_2800_2070",
        update=_on_plate_update,
    )
    plate_width: FloatProperty(
        name="Board Width",
        description="Physical width of the decor image in meters",
        default=2.80,
        min=0.001,
        soft_max=5.0,
        precision=4,
        unit="LENGTH",
    )
    plate_height: FloatProperty(
        name="Board Height",
        description="Physical height of the decor image in meters",
        default=2.07,
        min=0.001,
        soft_max=5.0,
        precision=4,
        unit="LENGTH",
    )
    coord_mode: EnumProperty(
        name="Coordinates",
        description="How the texture is projected onto the part",
        items=COORD_MODE_ITEMS,
        default="UV",
        update=_on_coordinates_update,
    )
    orientation: EnumProperty(
        name="Grain",
        description="Grain direction of the decor",
        items=ORIENTATION_ITEMS,
        default="0",
        update=_on_coordinates_update,
    )
    flip_x: BoolProperty(
        name="Flip X",
        description="Mirror the decor horizontally",
        default=False,
        update=_on_coordinates_update,
    )
    flip_y: BoolProperty(
        name="Flip Y",
        description="Mirror the decor vertically",
        default=False,
        update=_on_coordinates_update,
    )
    tile_x: FloatProperty(
        name="Tiles X",
        description="How many board repetitions fit across the part along U/X",
        default=1.0,
        min=0.01,
        soft_max=4.0,
        precision=3,
        update=_on_coordinates_update,
    )
    tile_y: FloatProperty(
        name="Tiles Y",
        description="How many board repetitions fit along V/Y",
        default=1.0,
        min=0.01,
        soft_max=4.0,
        precision=3,
        update=_on_coordinates_update,
    )

    # -- Surface ------------------------------------------------------------
    # These four are live-applied through `_on_surface_update`, so dragging them
    # updates the active material instantly (no "Refresh" needed).
    base_roughness: FloatProperty(
        name="Roughness",
        description="Base roughness of the laminated surface",
        default=0.33,
        min=0.0,
        max=1.0,
        precision=3,
        update=_on_surface_update,
    )
    roughness_variation: FloatProperty(
        name="Variation",
        description="Strength of the roughness breakup (0 = perfectly uniform)",
        default=0.10,
        min=0.0,
        max=0.5,
        precision=3,
        update=_on_surface_update,
    )
    specular: FloatProperty(
        name="Specular",
        description="Specular IOR level of the laminate",
        default=0.5,
        min=0.0,
        max=1.0,
        precision=3,
        update=_on_surface_update,
    )
    coat: FloatProperty(
        name="Coat",
        description="Clear coat weight (adds a lacquered highlight)",
        default=0.0,
        min=0.0,
        max=1.0,
        precision=3,
        update=_on_surface_update,
    )
    coat_roughness: FloatProperty(
        name="Coat Roughness",
        description="Roughness of the clear coat layer",
        default=0.05,
        min=0.0,
        max=1.0,
        precision=3,
        update=_on_surface_update,
    )

    # -- Roughness noise ----------------------------------------------------
    noise_scale: FloatProperty(
        name="Noise Scale",
        description="Number of noise cells per board repetition",
        default=12.0,
        min=0.1,
        soft_max=100.0,
        precision=2,
    )
    noise_detail: FloatProperty(
        name="Detail",
        description="Fine detail of the noise",
        default=6.0,
        min=0.0,
        soft_max=16.0,
        precision=2,
    )
    noise_stretch: FloatProperty(
        name="Grain Stretch",
        description="Stretch of the noise along the grain, mimics veneer streaks",
        default=8.0,
        min=1.0,
        soft_max=50.0,
        precision=2,
    )
    noise_contrast: FloatProperty(
        name="Contrast",
        description="Contrast of the roughness breakup",
        default=1.0,
        min=0.0,
        soft_max=3.0,
        precision=3,
    )
    use_luminance_mask: BoolProperty(
        name="Use Luminance Mask",
        description="Dark grain lines become slightly rougher than the light areas",
        default=False,
    )

    # -- Micro surface ------------------------------------------------------
    use_micro_bump: BoolProperty(
        name="Micro Bump",
        description="Add a very subtle bump from the same noise for a laminate sheen",
        default=True,
    )
    bump_strength: FloatProperty(
        name="Bump Strength",
        description="Strength of the micro bump",
        default=0.03,
        min=0.0,
        soft_max=0.5,
        precision=3,
    )

    # -- Output -------------------------------------------------------------
    pack_image: BoolProperty(
        name="Pack Image",
        description="Pack the image into the .blend so the file stays portable",
        default=True,
    )
    assign_to_object: BoolProperty(
        name="Assign to Active Object",
        description="Assign the new material to the active object",
        default=True,
    )


def register():
    bpy.utils.register_class(DecorMaterialSettings)
    bpy.types.Scene.decor_material = PointerProperty(
        type=DecorMaterialSettings,
        name="Decor Material",
        description="Settings for the Decor Material add-on",
    )


def unregister():
    del bpy.types.Scene.decor_material
    bpy.utils.unregister_class(DecorMaterialSettings)