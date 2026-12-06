"""Static data for the Decor Material add-on.

Single place to change: plate presets, supported formats, version helpers.
"""

import os

import bpy

# ---------------------------------------------------------------------------
# Versions
# ---------------------------------------------------------------------------

def version_tuple(version=None):
    """Return (major, minor, patch) for the running Blender (or the given tuple)."""
    if version is not None:
        return tuple(version)
    return tuple(bpy.app.version)


def version_at_least(*version):
    """Return True when the running Blender is >= the given version, e.g. version_at_least(5, 0)."""
    current = version_tuple()
    # Pad both tuples so (5, 0) and (5, 0, 0) compare correctly.
    length = max(len(current), len(version))
    padded_current = current + (0,) * (length - len(current))
    padded_target = tuple(version) + (0,) * (length - len(version))
    return padded_current >= padded_target


# ---------------------------------------------------------------------------
# Images
# ---------------------------------------------------------------------------

# Extensions that `bpy.data.images.load` reads reliably.
# WebP has been supported since 4.x (verified with a real EGGER .webp file).
IMAGE_EXTENSIONS = (
    ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp", ".exr", ".hdr", ".tga",
)

# File browser filter.
FILTER_GLOB = "*.png;*.jpg;*.jpeg;*.webp;*.tif;*.tiff;*.bmp;*.tga"

# Colorspace used for the decor base color map.
COLORSPACE_SRGB = "sRGB"

# Colorspace used for data maps (masks, roughness, normal) - no gamma correction.
COLORSPACE_DATA = "Non-Color"


# ---------------------------------------------------------------------------
# Node names (stable identifiers; used to find nodes again on refresh)
# ---------------------------------------------------------------------------

NODE_NAMES = {
    "texcoord": "Decor TexCoord",
    "mapping_tex": "Decor Mapping (plate)",
    "mapping_rot": "Decor Mapping (grain)",
    "image": "Decor Image",
    "bsdf": "Decor Principled",
    "output": "Decor Output",
    "noise": "Decor Roughness Noise",
    "noise_mapping": "Decor Noise Mapping",
    "map_range": "Decor Roughness Range",
    "bump": "Decor Micro Bump",
}

# Keys of the IDProperties stored on the material's node tree.
# They let the panel "refresh" a material even after the .blend was reloaded.
PROP_KEYS = {
    "image_path": "decor_image_path",
    "plate": "decor_plate",
    "plate_width": "decor_plate_width",
    "plate_height": "decor_plate_height",
    "coord_mode": "decor_coord_mode",
    "orientation": "decor_orientation",
    "flip_x": "decor_flip_x",
    "flip_y": "decor_flip_y",
    "tile_x": "decor_tile_x",
    "tile_y": "decor_tile_y",
    "base_roughness": "decor_base_roughness",
    "roughness_variation": "decor_roughness_variation",
    "noise_scale": "decor_noise_scale",
    "noise_detail": "decor_noise_detail",
    "noise_stretch": "decor_noise_stretch",
    "noise_contrast": "decor_noise_contrast",
    "use_luminance_mask": "decor_use_luminance_mask",
    "use_micro_bump": "decor_use_micro_bump",
    "bump_strength": "decor_bump_strength",
    "coat": "decor_coat",
    "coat_roughness": "decor_coat_roughness",
    "specular": "decor_specular",
    "pack_image": "decor_pack_image",
}


# ---------------------------------------------------------------------------
# Board / plate presets
# ---------------------------------------------------------------------------
# Standard EGGER board sizes (decor -> plate size in meters).
# The identifiers are stable (they are persisted inside .blend files).

PLATE_PRESETS = (
    ("CUSTOM", "Custom", "Custom size - enter width and height manually", 0.0, 0.0),
    ("EGGER_2800_2070", "EGGER 2800 x 2070", "Standard particleboard / MDF board 2800 x 2070 mm", 2.80, 2.07),
    ("EGGER_2070_2800", "EGGER 2070 x 2800", "Same board, rotated to 2070 x 2800 mm", 2.07, 2.80),
    ("EGGER_4100_1200", "EGGER 4100 x 1200", "HPL / compact board 4100 x 1200 mm", 4.10, 1.20),
    ("EGGER_2800_1200", "EGGER 2800 x 1200", "Thin back panel 2800 x 1200 mm", 2.80, 1.20),
    ("SQUARE_1000", "Square 1000 x 1000", "Square decor - 1 x 1 m (handy for tests)", 1.00, 1.00),
    ("SQUARE_500", "Square 500 x 500", "Square decor - 0.5 x 0.5 m", 0.50, 0.50),
)

# EnumProperty items: (identifier, label, description)
PLATE_PRESET_ENUM = tuple((key, label, desc) for key, label, desc, _w, _h in PLATE_PRESETS)

# Quick lookup: key -> (width_m, height_m)
PLATE_SIZE_BY_KEY = {key: (w, h) for key, _label, _desc, w, h in PLATE_PRESETS}


# ---------------------------------------------------------------------------
# Grain direction
# ---------------------------------------------------------------------------

ORIENTATION_ITEMS = (
    ("0", "0 deg", "Grain runs along the U axis (horizontal in UV space)"),
    ("90", "90 deg", "Grain runs along the V axis - rotated by 90 deg"),
    ("180", "180 deg", "Grain runs in the opposite direction"),
    ("270", "270 deg", "Grain runs along the V axis in the opposite direction"),
)


# ---------------------------------------------------------------------------
# Texture coordinate mode
# ---------------------------------------------------------------------------

COORD_MODE_ITEMS = (
    ("UV", "UV", "1 UV unit = the whole plate (part UVs should be 0..1)"),
    ("OBJECT", "Object", "Object coordinates in meters - independent of the part UVs "
                         "(requires Apply Scale on the object)"),
)


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

DEFAULT_MATERIAL_NAME = "Decor"
DEFAULT_PREFIX = "Decor_"


def sanitize_material_name(name, fallback=DEFAULT_MATERIAL_NAME):
    """Turn a file name into a sensible material name."""
    if not name:
        return fallback
    base = str(name).rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    if "." in base:
        base = base.rsplit(".", 1)[0]
    # Strip leading dots/dashes (e.g. from "_probe_egger").
    base = base.strip(" .-_")
    return base or fallback


def is_usable_image_path(path):
    """True when `path` points at an existing file with a supported extension.

    Used by the operator to decide whether it has to open the file browser:
    when the panel already holds a usable image, no second dialog is shown.
    """
    if not path:
        return False
    absolute = bpy.path.abspath(path)
    if not os.path.isfile(absolute):
        return False
    return os.path.splitext(absolute)[1].lower() in IMAGE_EXTENSIONS