"""Operators for the Decor Material add-on."""

import bpy
from bpy.props import BoolProperty, FloatProperty, StringProperty

from .constants import (
    FILTER_GLOB,
    PLATE_SIZE_BY_KEY,
    is_usable_image_path,
)
from .material_builder import (
    assign_material,
    create_decor_material,
    is_decor_material,
    read_settings,
    refresh_decor_material,
)

MATERIAL_OBJECT_TYPES = {"MESH", "CURVE", "SURFACE", "FONT"}


def _mesh_objects(context):
    """Return the selected objects that can receive a material."""
    return [obj for obj in context.selected_objects if obj.type in MATERIAL_OBJECT_TYPES]


class DECOR_OT_create_from_image(bpy.types.Operator):
    """Create a decor material from a local image with real world scale"""

    bl_idname = "decor.create_from_image"
    bl_label = "Create Decor Material"
    bl_description = "Build a decor material from an image, scaled to the real board size"
    bl_options = {"REGISTER", "UNDO"}

    filepath: StringProperty(
        name="Image File",
        description="Decor image (.png, .jpg, .webp, .tif ...)",
        subtype="FILE_PATH",
    )
    filter_glob: StringProperty(
        default=FILTER_GLOB,
        options={"HIDDEN"},
    )
    material_name: StringProperty(
        name="Material Name",
        description="Material name (empty = derived from the file name)",
        default="",
    )
    plate_width: FloatProperty(
        name="Board Width",
        description="Physical width of the decor image in meters",
        default=0.0,
        min=0.0,
        unit="LENGTH",
        precision=4,
    )
    plate_height: FloatProperty(
        name="Board Height",
        description="Physical height of the decor image in meters",
        default=0.0,
        min=0.0,
        unit="LENGTH",
        precision=4,
    )
    assign_to_object: BoolProperty(
        name="Assign to Active Object",
        description="Assign the new material to the active object",
        default=True,
    )

    def invoke(self, context, event):
        settings = context.scene.decor_material
        # The scene settings are the single source of truth. When the operator is
        # called from the UI (panel button, search menu, keymap) no size was
        # given, so the panel values are inherited here.
        if self.plate_width <= 0.0:
            self.plate_width = settings.plate_width
        if self.plate_height <= 0.0:
            self.plate_height = settings.plate_height
        if not self.filepath:
            self.filepath = settings.image_path
        if not self.material_name:
            self.material_name = settings.material_name
        self.assign_to_object = settings.assign_to_object

        # Only browse for a file when we do not already have a usable one.
        # If the panel above already points at an existing image, the button
        # creates the material straight away - no second file dialog.
        if self._has_usable_image():
            return self.execute(context)

        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def _has_usable_image(self):
        """True when `filepath` points at an existing, supported image file."""
        return is_usable_image_path(self.filepath)

    def execute(self, context):
        settings = context.scene.decor_material

        # A board size of 0 means "not supplied by the caller" - inherit the
        # panel value so the operator can never reset the panel by accident.
        if self.plate_width <= 0.0:
            self.plate_width = settings.plate_width
        if self.plate_height <= 0.0:
            self.plate_height = settings.plate_height

        # Push the operator values back into the scene settings, so the panel
        # shows exactly what produced the material and "Refresh" keeps working.
        settings.image_path = self.filepath
        settings.material_name = self.material_name
        settings.assign_to_object = self.assign_to_object

        # Keep the preset selector truthful: if the typed size differs from the
        # chosen board, fall back to CUSTOM *before* writing the manual size.
        if settings.plate_preset != "CUSTOM":
            preset = PLATE_SIZE_BY_KEY.get(settings.plate_preset)
            if preset and (abs(preset[0] - self.plate_width) > 1e-6
                           or abs(preset[1] - self.plate_height) > 1e-6):
                settings.plate_preset = "CUSTOM"

        settings.plate_width = self.plate_width
        settings.plate_height = self.plate_height

        try:
            material = create_decor_material(settings)
        except RuntimeError as exc:
            self.report({"WARNING"}, str(exc))
            return {"CANCELLED"}

        assigned = 0
        if self.assign_to_object:
            target = context.active_object
            if target is not None and target.type in MATERIAL_OBJECT_TYPES:
                if assign_material(target, material):
                    assigned += 1

        context.view_layer.update()
        if assigned:
            self.report({"INFO"}, "Created '%s' and assigned it to the active object" % material.name)
        else:
            self.report({"INFO"}, "Created material '%s'" % material.name)
        return {"FINISHED"}



class DECOR_OT_refresh_material(bpy.types.Operator):
    """Rebuild the decor node tree of the active material from the panel settings"""

    bl_idname = "decor.refresh_material"
    bl_label = "Refresh Material"
    bl_description = (
        "Re-apply the current settings to the active material. "
        "If the material was not made by this add-on, the decor nodes are added in place"
    )
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        material = active_material(context)
        if material is None:
            self.report({"WARNING"}, "Select an object with a material first")
            return {"CANCELLED"}

        settings = context.scene.decor_material
        if not settings.image_path and not is_decor_material(material):
            self.report({"WARNING"}, "Choose a decor image first")
            return {"CANCELLED"}

        try:
            material = refresh_decor_material(material, settings)
        except RuntimeError as exc:
            self.report({"WARNING"}, str(exc))
            return {"CANCELLED"}

        self.report({"INFO"}, "Refreshed material '%s'" % material.name)
        return {"FINISHED"}


class DECOR_OT_load_from_material(bpy.types.Operator):
    """Load the decor settings stored on the active material into the panel"""

    bl_idname = "decor.load_from_material"
    bl_label = "Load From Material"
    bl_description = "Read the settings saved inside the active material into the panel"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        material = active_material(context)
        if material is None or not is_decor_material(material):
            self.report({"WARNING"}, "The active material was not created by this add-on")
            return {"CANCELLED"}

        settings = context.scene.decor_material
        if not read_settings(settings, material.node_tree):
            self.report({"WARNING"}, "No decor settings found on '%s'" % material.name)
            return {"CANCELLED"}

        self.report({"INFO"}, "Loaded settings from '%s'" % material.name)
        return {"FINISHED"}


class DECOR_OT_apply_to_selected(bpy.types.Operator):
    """Assign the active material to every selected object"""

    bl_idname = "decor.apply_to_selected"
    bl_label = "Apply To Selected"
    bl_description = "Assign the active material to all selected mesh objects"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        material = active_material(context)
        if material is None:
            self.report({"WARNING"}, "No active material")
            return {"CANCELLED"}

        objects = _mesh_objects(context)
        if not objects:
            self.report({"WARNING"}, "Select at least one mesh object")
            return {"CANCELLED"}

        count = sum(1 for obj in objects if assign_material(obj, material))
        self.report({"INFO"}, "Assigned '%s' to %d object(s)" % (material.name, count))
        return {"FINISHED"}


def active_material(context):
    """Return the material currently being edited (shader editor or object slot)."""
    # Reuse the property-group resolver so the live sliders and the operators
    # always agree on which material is "the active one" (it also understands
    # the Shader Editor "Pin" state).
    from .properties import _active_material
    return _active_material(context)


CLASSES = (
    DECOR_OT_create_from_image,
    DECOR_OT_refresh_material,
    DECOR_OT_load_from_material,
    DECOR_OT_apply_to_selected,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)