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
