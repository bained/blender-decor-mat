"""Node tree construction for decor materials.

The whole node logic lives here as pure functions so it can be unit tested
headless and reused by operators or by the panel's "Refresh" button.

Node layout (left to right):

    TexCoord --> Mapping (plate) --> Image (sRGB) -------------> Base Color
                    |                                            (Alpha)
                    +--> Mapping (noise) --> Noise --> Map Range --> Roughness
                                                        |
                                                        +--> Bump --> Normal
"""

import math
import os

import bpy
from bpy_extras.node_utils import connect_sockets

from .constants import (
    COLORSPACE_SRGB,
    NODE_NAMES,
    PROP_KEYS,
    sanitize_material_name,
    version_at_least,
)

# Roughness variation is driven by the noise "Fac" output, which is roughly
# centred around 0.5. These are the input bounds of the Map Range node.
_NOISE_FROM_MIN = 0.30
_NOISE_FROM_MAX = 0.70

# X distance between the columns of nodes.
_COL = 220.0


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def ensure_material_nodes(material):
    """Make sure the material has a node tree and return it."""
    if material.node_tree is None:
        # `use_nodes` is deprecated in favour of an always-on node tree in 6.0;
        # only touch it on versions that still need it.
        if hasattr(material, "use_nodes") and not version_at_least(6, 0):
            try:
                material.use_nodes = True
            except (AttributeError, TypeError):
                pass
    return material.node_tree


def node_input(node, name):
    """Return the input socket called `name`, or None (name based lookups are version safe)."""
    socket = node.inputs.get(name)
    return socket


def set_input(node, name, value):
    """Set a default value on an input socket if it exists."""
    socket = node_input(node, name)
    if socket is not None:
        socket.default_value = value
        return socket
    return None


def _get_or_new(nodes, node_idname, name):
    """Return the existing node with `name` or create a fresh one.

    Blender silently de-duplicates node names (e.g. "Principled BSDF.001"), so
    before renaming a node we give any name clash a harmless alternative name.
    Without this the lookup would miss the node on the next refresh and create
    a duplicate.
    """
    node = nodes.get(name)
    if node is not None and node.bl_idname != node_idname:
        # The node type changed between versions - replace it.
        nodes.remove(node)
        node = None
    if node is None:
        node = nodes.new(node_idname)
        # Renaming a node whose name is already taken results in "...001".
        node.name = "Decor Temp"
        node.name = name
    return node


def _link(links, node_out, node_in):
    """Link two sockets, removing any previous link into `node_in` first."""
    if node_out is None or node_in is None:
        return
    for old in tuple(node_in.links):
        links.remove(old)
    connect_sockets(node_out, node_in)


def unlink_input(node, name):
    """Remove every link going into the named input socket."""
    socket = node_input(node, name)
    if socket is None:
        return
    for link in tuple(socket.links):
        node.id_data.links.remove(link)


def set_image(image_node, image, interpolation="Linear", extension="REPEAT"):
    """Assign an image to a texture node, handle missing images gracefully."""
    image_node.image = image
    try:
        image_node.interpolation = interpolation
    except TypeError:
        pass
    try:
        image_node.extension = extension
    except TypeError:
        pass


def _image_has_alpha(image):
    """Return True when the image data actually contains an alpha channel."""
    if image is None:
        return False
    if getattr(image, "channels", 4) != 4:
        return False
    # CHANNEL_PACKED keeps alpha in a separate channel file, which we do not load.
    return getattr(image, "alpha_mode", "STRAIGHT") != "NONE"


# ---------------------------------------------------------------------------
# Image loading
# ---------------------------------------------------------------------------

def load_decor_image(filepath, pack=False, colorspace=COLORSPACE_SRGB):
    """Load the decor image, returning an image datablock.

    `check_existing=True` reuses an already loaded datablock, so several
    materials made from the same decor share one image in memory.

    Raises RuntimeError with a user readable message when the file is missing
    or cannot be read, so both the operators and the builder can report it.
    """
    if not filepath:
        raise RuntimeError("No image selected")
    path = bpy.path.abspath(filepath)
    if not os.path.isfile(path):
        raise RuntimeError("Image file not found: %s" % path)

    image = bpy.data.images.load(path, check_existing=True)
    if image is None:
        raise RuntimeError("Blender could not read the image: %s" % path)

    try:
        image.colorspace_settings.name = colorspace
    except TypeError:
        # Unknown colorspace for this build - keep the default.
        pass

    if pack and image.packed_file is None:
        try:
            image.pack()
        except RuntimeError:
            # An unsupported/broken file should not abort material creation.
            pass
    elif not pack and image.packed_file is not None:
        # Honour the toggle: an image reused from a packed datablock must be
        # unpacked again, otherwise "Pack" would look like it does nothing.
        try:
            image.unpack(method="USE_ORIGINAL")
        except (RuntimeError, TypeError):
            pass

    return image


# ---------------------------------------------------------------------------
# Transform maths
# ---------------------------------------------------------------------------

def grain_angle(orientation):
    """Return the grain rotation in radians for an orientation enum value."""
    try:
        degrees = float(orientation)
    except (TypeError, ValueError):
        degrees = 0.0
    return math.radians(degrees % 360.0)


def compute_plate_scale(plate_width, plate_height, tile_x=1.0, tile_y=1.0):
    """Return the Mapping scale that maps 1 unit to a real board.

    With UV coordinates one UV unit covers the whole board, so the scale is
    `1 / tiles`: two tiles means the decor repeats twice.
    With object coordinates a unit is one meter, so the scale is
    `1 / (board size) / tiles`.
    """
    width = max(float(plate_width), 0.001)
    height = max(float(plate_height), 0.001)
    scale_x = (tile_x if tile_x else 1.0) / width
    scale_y = (tile_y if tile_y else 1.0) / height
    return scale_x, scale_y


def compute_uv_scale(tile_x=1.0, tile_y=1.0):
    """Return the Mapping scale for UV space: one UV unit = one board repetition."""
    return (tile_x if tile_x else 1.0), (tile_y if tile_y else 1.0)


def compute_mapping_scale(coord_mode, plate_width, plate_height, tile_x=1.0, tile_y=1.0):
    """Mapping scale for the selected coordinate mode."""
    if coord_mode == "OBJECT":
        return compute_plate_scale(plate_width, plate_height, tile_x, tile_y)
    return compute_uv_scale(tile_x, tile_y)


def compute_flip(flip_x, flip_y):
    """Return the (x, y) sign multipliers used to mirror the decor."""
    return (-1.0 if flip_x else 1.0, -1.0 if flip_y else 1.0)


def compute_roughness_bounds(base_roughness, variation):
    """Clamp the Map Range output so Roughness always stays inside [0, 1]."""
    base = min(max(float(base_roughness), 0.0), 1.0)
    delta = max(float(variation), 0.0)
    return max(0.0, base - delta), min(1.0, base + delta)


def compute_noise_window(contrast):
    """Return the (from_min, from_max) window used to sample the noise "Fac" output.

    The noise is centred around 0.5. A higher contrast narrows the window, which
    pushes the result towards the outer roughness bounds.
    """
    contrast = max(float(contrast), 0.0)
    half = (_NOISE_FROM_MAX - _NOISE_FROM_MIN) * 0.5
    if contrast <= 0.0:
        window = half
    else:
        window = min(half / contrast, 0.49)
    from_min = 0.5 - window
    from_max = 0.5 + window
    if from_max - from_min < 1e-4:
        return _NOISE_FROM_MIN, _NOISE_FROM_MAX
    return from_min, from_max


def _apply_coordinates(nodes, links, settings, texcoord):
    """Shared coordinate logic used by the builder and the live update.

    Touches only socket values and the single TexCoord -> Mapping link, so it is
    safe to call on every dropdown click or slider drag (even in Rendered mode).
    Returns False when the decor nodes are not there yet.
    """
    mapping_tex = nodes.get(NODE_NAMES["mapping_tex"])
    mapping_rot = nodes.get(NODE_NAMES["mapping_rot"])
    noise_map = nodes.get(NODE_NAMES["noise_mapping"])
    if texcoord is None or mapping_tex is None or mapping_rot is None:
        # Not a decor material: leave it alone (Refresh adds the nodes in place).
        return False

    vector_type = "POINT" if settings.coord_mode == "UV" else "TEXTURE"
    for mapping in (mapping_tex, mapping_rot, noise_map):
        if mapping is not None:
            mapping.vector_type = vector_type

    # Swap the coordinate source: UV or Object (Generated as a last resort).
    output_name = "UV" if settings.coord_mode == "UV" else "Object"
    vector_output = texcoord.outputs.get(output_name) or texcoord.outputs.get("Generated")
    _link(links, vector_output, mapping_tex.inputs["Vector"])

    scale_x, scale_y = compute_mapping_scale(
        settings.coord_mode, settings.plate_width, settings.plate_height,
        settings.tile_x, settings.tile_y,
    )
    flip = compute_flip(settings.flip_x, settings.flip_y)
    mapping_tex.inputs["Scale"].default_value = (scale_x * flip[0], scale_y * flip[1], 1.0)

    mapping_rot.inputs["Rotation"].default_value = (0.0, 0.0, grain_angle(settings.orientation))
    mapping_rot.inputs["Scale"].default_value = (1.0, 1.0, 1.0)
    return True


def apply_coordinate_settings(material, settings):
    """Live-apply the coordinate controls (Coord, Grain, Tiles, Flip, board size).

    This is the cheap path used by the live `update` callbacks: no node is
    created or removed, so nothing flickers and no material is recompiled.
    Returns True when the material was updated.
    """
    if material is None or material.node_tree is None:
        return False
    tree = material.node_tree
    texcoord = tree.nodes.get(NODE_NAMES["texcoord"])
    return _apply_coordinates(tree.nodes, tree.links, settings, texcoord)


# ---------------------------------------------------------------------------
# Node graph
# ---------------------------------------------------------------------------

def _build_coordinates(nodes, links, settings, texcoord):
    """Create the TexCoord -> Mapping (board scale) -> Mapping (grain) chain."""
    mapping_tex = _get_or_new(nodes, "ShaderNodeMapping", NODE_NAMES["mapping_tex"])
    mapping_tex.label = "Board scale"
    mapping_tex.location = (-900.0, 260.0)

    mapping_rot = _get_or_new(nodes, "ShaderNodeMapping", NODE_NAMES["mapping_rot"])
    mapping_rot.label = "Grain direction"
    mapping_rot.location = (-680.0, 260.0)

    _link(links, mapping_tex.outputs["Vector"], mapping_rot.inputs["Vector"])

    # Values (vector type, board scale, grain rotation, UV/Object source) come
    # from the shared function, so the build and the live update cannot drift apart.
    _apply_coordinates(nodes, links, settings, texcoord)
    return mapping_rot.outputs["Vector"]


def _build_texture(nodes, links, settings, image, vector_output):
    """Image texture node with sRGB colorspace, plugged into the coordinates."""
    tex = _get_or_new(nodes, "ShaderNodeTexImage", NODE_NAMES["image"])
    tex.label = "Decor"
    tex.location = (-420.0, 320.0)
    if image is not None:
        # 'Smart' avoids shimmering when the decor is tiled more than once.
        set_image(tex, image, interpolation="Smart", extension="REPEAT")
    _link(links, vector_output, tex.inputs["Vector"])
    return tex


def _build_roughness(nodes, links, settings, vector_output):
    """Noise -> Map Range chain that produces a subtle roughness breakup."""
    noise_map = _get_or_new(nodes, "ShaderNodeMapping", NODE_NAMES["noise_mapping"])
    noise_map.label = "Noise scale"
    noise_map.vector_type = "POINT" if settings.coord_mode == "UV" else "TEXTURE"
    noise_map.location = (-680.0, -160.0)
    _link(links, vector_output, noise_map.inputs["Vector"])

    # Stretch the noise along the grain (U), so it reads as veneer streaks.
    stretch = max(float(settings.noise_stretch), 1.0)
    noise_scale = max(float(settings.noise_scale), 0.001)
    noise_map.inputs["Scale"].default_value = (noise_scale * stretch, noise_scale, 1.0)

    noise = _get_or_new(nodes, "ShaderNodeTexNoise", NODE_NAMES["noise"])
    noise.label = "Roughness noise"
    noise.location = (-460.0, -160.0)
    set_input(noise, "Scale", 1.0)  # scaling is done by the Mapping node
    set_input(noise, "Detail", float(settings.noise_detail))
    set_input(noise, "Roughness", 0.55)
    set_input(noise, "Distortion", 0.15)
    _link(links, noise_map.outputs["Vector"], noise.inputs["Vector"])

    map_range = _get_or_new(nodes, "ShaderNodeMapRange", NODE_NAMES["map_range"])
    map_range.label = "Roughness range"
    map_range.location = (-200.0, -160.0)
    map_range.clamp = True
    _configure_roughness_range(map_range, settings)
    _link(links, noise.outputs["Fac"], map_range.inputs["Value"])
    return noise, map_range


def _configure_roughness_range(map_range, settings):
    """Push the roughness bounds into the Map Range node."""
    low, high = compute_roughness_bounds(settings.base_roughness, settings.roughness_variation)
    from_min, from_max = compute_noise_window(settings.noise_contrast)

    set_input(map_range, "From Min", from_min)
    set_input(map_range, "From Max", from_max)
    set_input(map_range, "To Min", low)
    # With zero variation both bounds are identical, so the result is a flat value.
    set_input(map_range, "To Max", max(high, low))


def apply_surface_settings(material, settings):
    """Update only the surface values that can change live (cheap + flicker free).

    This touches nothing but three default socket values:

    * the Roughness ``Map Range`` bounds (driven by Roughness + Variation),
    * the Principled ``Specular IOR Level`` and ``Coat Weight`` sockets.

    No node is created, removed or re-linked, so it is safe to call on every
    slider drag - even while the viewport is in ``Rendered`` mode - and it never
    triggers a "recompile" flash of the material.

    Returns True when the material was updated, False when it has no decor nodes.
    """
    if material is None or material.node_tree is None:
        return False
    nodes = material.node_tree.nodes

    map_range = nodes.get(NODE_NAMES["map_range"])
    bsdf = nodes.get(NODE_NAMES["bsdf"])
    if map_range is None and bsdf is None:
        # Not a decor material: leave it alone (Refresh adds the nodes in place).
        return False

    if map_range is not None:
        _configure_roughness_range(map_range, settings)

    if bsdf is not None:
        set_input(bsdf, "Specular IOR Level", float(settings.specular))
        set_input(bsdf, "Coat Weight", float(settings.coat))
        set_input(bsdf, "Coat Roughness", float(settings.coat_roughness))

    return True


def _build_surface(nodes, links, settings, tex, map_range, noise):
    """Principled BSDF wiring: base color, alpha, roughness, bump, coat."""
    bsdf = _get_or_new(nodes, "ShaderNodeBsdfPrincipled", NODE_NAMES["bsdf"])
    bsdf.label = "Laminate"
    bsdf.location = (60.0, 260.0)

    output = _get_or_new(nodes, "ShaderNodeOutputMaterial", NODE_NAMES["output"])
    output.label = "Output"
    output.location = (400.0, 260.0)

    set_input(bsdf, "Metallic", 0.0)
    set_input(bsdf, "IOR", 1.5)
    set_input(bsdf, "Specular IOR Level", float(settings.specular))
    set_input(bsdf, "Coat Weight", float(settings.coat))
    set_input(bsdf, "Coat Roughness", float(settings.coat_roughness))
    set_input(bsdf, "Roughness", float(settings.base_roughness))

    if tex.image is not None:
        _link(links, tex.outputs["Color"], bsdf.inputs["Base Color"])
        # Only use the alpha channel when the decor image actually carries one.
        if _image_has_alpha(tex.image):
            _link(links, tex.outputs["Alpha"], bsdf.inputs["Alpha"])

    # "Roughness" is not declared in `ShaderNodeBsdfPrincipled.bl_rna` in some
    # builds, so look the socket up on the node instance instead.
    roughness = bsdf.inputs.get("Roughness")
    if map_range is not None and roughness is not None:
        _link(links, map_range.outputs["Result"], roughness)

    # Micro bump from the same noise field - gives the laminate its sheen.
    bump = _get_or_new(nodes, "ShaderNodeBump", NODE_NAMES["bump"])
    bump.label = "Micro bump"
    bump.location = (-200.0, -400.0)
    set_input(bump, "Strength", float(settings.bump_strength))
    set_input(bump, "Distance", 0.001)
    if settings.use_micro_bump and noise is not None and settings.bump_strength > 0.0:
        _link(links, noise.outputs["Fac"], bump.inputs["Height"])
        _link(links, bump.outputs["Normal"], bsdf.inputs["Normal"])
    else:
        unlink_input(bsdf, "Normal")
        unlink_input(bump, "Height")

    _link(links, bsdf.outputs["BSDF"], output.inputs["Surface"])
    return bsdf, output


def build_node_tree(material, settings, image=None):
    """Create or update the decor node graph on `material`.

    The function is idempotent: calling it again re-uses the existing nodes and
    only refreshes their values, so the panel can live-edit a material.
    Returns the material.
    """
    tree = ensure_material_nodes(material)
    nodes, links = tree.nodes, tree.links

    texcoord = _get_or_new(nodes, "ShaderNodeTexCoord", NODE_NAMES["texcoord"])
    texcoord.location = (-1120.0, 260.0)

    vector_output = _build_coordinates(nodes, links, settings, texcoord)
    tex = _build_texture(nodes, links, settings, image, vector_output)
    noise, map_range = _build_roughness(nodes, links, settings, vector_output)
    _build_surface(nodes, links, settings, tex, map_range, noise)

    _remove_stray_defaults(nodes)
    _style_nodes(nodes)
    return material


def _remove_stray_defaults(nodes):
    """Delete the default Principled/Output pair left over from a new material.

    A new material already contains "Principled BSDF" and "Material Output".
    Our own nodes get unique "Decor ..." names, so the untouched defaults would
    otherwise stay behind as unused duplicates in the graph.
    """
    for name in ("Principled BSDF", "Material Output"):
        node = nodes.get(name)
        if node is None:
            continue
        if node.bl_idname in {"ShaderNodeBsdfPrincipled", "ShaderNodeOutputMaterial"}:
            nodes.remove(node)


def _style_nodes(nodes):
    """Give the decor nodes a shared colour so they are easy to spot in the editor."""
    for node in nodes:
        if not node.name.startswith("Decor "):
            continue
        node.use_custom_color = True
        if node.bl_idname == "ShaderNodeBsdfPrincipled":
            node.color = (0.16, 0.24, 0.34)
        elif node.bl_idname in {"ShaderNodeTexImage", "ShaderNodeTexNoise"}:
            node.color = (0.30, 0.20, 0.10)
        else:
            node.color = (0.20, 0.20, 0.20)


# ---------------------------------------------------------------------------
# Settings persistence (IDProperties on the node tree)
# ---------------------------------------------------------------------------

# Settings attribute name -> (IDProperty key, type of the IDProperty)
_PERSISTED = (
    ("image_path", "image_path", "str"),
    ("plate_preset", "plate", "str"),
    ("plate_width", "plate_width", "float"),
    ("plate_height", "plate_height", "float"),
    ("coord_mode", "coord_mode", "str"),
    ("orientation", "orientation", "str"),
    ("flip_x", "flip_x", "bool"),
    ("flip_y", "flip_y", "bool"),
    ("tile_x", "tile_x", "float"),
    ("tile_y", "tile_y", "float"),
    ("base_roughness", "base_roughness", "float"),
    ("roughness_variation", "roughness_variation", "float"),
    ("noise_scale", "noise_scale", "float"),
    ("noise_detail", "noise_detail", "float"),
    ("noise_stretch", "noise_stretch", "float"),
    ("noise_contrast", "noise_contrast", "float"),
    ("use_luminance_mask", "use_luminance_mask", "bool"),
    ("use_micro_bump", "use_micro_bump", "bool"),
    ("bump_strength", "bump_strength", "float"),
    ("coat", "coat", "float"),
    ("coat_roughness", "coat_roughness", "float"),
    ("specular", "specular", "float"),
    ("pack_image", "pack_image", "bool"),
)


def store_settings(settings, node_tree):
    """Write the settings into the node tree so the material can be refreshed later."""
    for attr_name, key_name, kind in _PERSISTED:
        value = getattr(settings, attr_name, None)
        if value is None:
            continue
        node_tree[PROP_KEYS[key_name]] = value


def read_settings(settings, node_tree):
    """Load persisted settings from a node tree. Returns True when data was found."""
    found = False
    for attr_name, key_name, kind in _PERSISTED:
        key = PROP_KEYS[key_name]
        if key not in node_tree.keys():
            continue
        value = node_tree[key]
        if kind == "float":
            value = float(value)
        elif kind == "bool":
            value = bool(value)
        else:
            value = str(value)
        try:
            setattr(settings, attr_name, value)
        except (AttributeError, TypeError):
            continue
        found = True
    return found


def is_decor_material(material):
    """Return True when the material was created by this add-on."""
    if material is None or material.node_tree is None:
        return False
    return PROP_KEYS["image_path"] in material.node_tree.keys()


# ---------------------------------------------------------------------------
# Public entry points
# ---------------------------------------------------------------------------

def create_decor_material(settings, material=None, image=None):
    """Build (or rebuild) a decor material from the given settings.

    When `material` is None a new material is created and named after the image
    file (or `settings.material_name` when it is set).
    When `image` is None the image is loaded from `settings.image_path`.

    Raises RuntimeError when the image cannot be loaded.
    Returns the created (or updated) material.
    """
    if image is None:
        image = load_decor_image(
            settings.image_path,
            pack=settings.pack_image,
            colorspace=COLORSPACE_SRGB,
        )

    if material is None:
        name = settings.material_name.strip() or sanitize_material_name(settings.image_path)
        material = bpy.data.materials.new(name=name)
        # A freshly created image material should use the decor viewport color.
        try:
            material.diffuse_color = (0.55, 0.42, 0.28, 1.0)
        except (AttributeError, TypeError):
            pass

    build_node_tree(material, settings, image)
    store_settings(settings, material.node_tree)
    return material


def refresh_decor_material(material, settings):
    """Re-apply settings to an existing decor material (keeps the same material)."""
    return create_decor_material(settings, material=material)


def assign_material(obj, material):
    """Assign the material to the object's active slot, appending one if needed."""
    if obj is None or material is None or getattr(obj, "data", None) is None:
        return False
    slots = getattr(obj.data, "materials", None)
    if slots is None:
        return False

    if len(slots) == 0:
        slots.append(material)
        try:
            obj.active_material_index = 0
        except (AttributeError, TypeError):
            pass
        return True

    # Reuse an existing empty slot before appending a new one.
    for index, slot in enumerate(slots):
        if slot is None:
            slots[index] = material
            obj.active_material_index = index
            return True

    obj.active_material = material
    if obj.active_material != material:
        slots.append(material)
        obj.active_material_index = len(slots) - 1
    return True
