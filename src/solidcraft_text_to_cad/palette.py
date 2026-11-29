"""Deterministic palette library for SolidCraft interiors.

One palette is a dict of role -> hex colour. Roles are the named
slots every InteriorSpec body draws from; no body gets a colour that
is not in the chosen palette. Palettes are pure data: same style name,
same hexes, every run. Nothing here is random and nothing is guessed.

Roles (all 19, every style defines every role):
  feature_wall, walls, floor, rug, sofa, cushion_1, cushion_2,
  cushion_3, wood, lamp_metal, lamp_shade, tree_pot, trunk,
  foliage_1, foliage_2, foliage_3, artwork_1, artwork_2, slab.
"""
from __future__ import annotations

import re

# Every style must define exactly these roles.
PALETTE_ROLES: tuple[str, ...] = (
    "feature_wall", "walls", "floor", "rug", "sofa",
    "cushion_1", "cushion_2", "cushion_3",
    "wood", "lamp_metal", "lamp_shade",
    "tree_pot", "trunk", "foliage_1", "foliage_2", "foliage_3",
    "artwork_1", "artwork_2", "slab",
)

_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")

SLAB_GREY = "#9C8E82"
TRUNK_BROWN = "#6B4226"
FOLIAGE_1 = "#2F7D4F"
FOLIAGE_2 = "#3E9B5F"
FOLIAGE_3 = "#57A773"
BRASS = "#D0AC58"

PALETTES: dict[str, dict[str, str]] = {
    # The showcase palette, exact hexes from docs/INTERIOR_DESIGN.md
    # and outputs/interior-test/build.py. Do not change: the default
    # InteriorSpec must reproduce the 52-body showcase room.
    "warm-terracotta": {
        "feature_wall": "#C96F4A",
        "walls": "#A3B18A",
        "floor": "#C89B6A",
        "rug": "#E2725B",
        "sofa": "#2A7F7F",
        "cushion_1": "#E9B44C",
        "cushion_2": "#E2725B",
        "cushion_3": "#F5E6C8",
        "wood": "#8B5E3C",
        "lamp_metal": "#D0AC58",
        "lamp_shade": "#F5E6C8",
        "tree_pot": "#C96F4A",
        "trunk": "#6B4226",
        "foliage_1": "#2F7D4F",
        "foliage_2": "#3E9B5F",
        "foliage_3": "#57A773",
        "artwork_1": "#2A7F7F",
        "artwork_2": "#E9B44C",
        "slab": "#9C8E82",
    },
    "forest": {
        "feature_wall": "#2E5339",
        "walls": "#CBD8BC",
        "floor": "#B99268",
        "rug": "#E8DCC3",
        "sofa": "#B4552D",
        "cushion_1": "#F2EAD8",
        "cushion_2": "#8FA98F",
        "cushion_3": "#D9A441",
        "wood": "#6B4A2F",
        "lamp_metal": "#C9A227",
        "lamp_shade": "#F2EAD8",
        "tree_pot": "#B4552D",
        "trunk": "#5C3A21",
        "foliage_1": "#1E4D2B",
        "foliage_2": "#2F7D4F",
        "foliage_3": "#57A773",
        "artwork_1": "#2E5339",
        "artwork_2": "#D9A441",
        "slab": "#9C8E82",
    },
    "coastal": {
        "feature_wall": "#2E6E8E",
        "walls": "#DCE9EE",
        "floor": "#D9B98A",
        "rug": "#E8D5A8",
        "sofa": "#1F4E79",
        "cushion_1": "#F4A261",
        "cushion_2": "#7FB3C8",
        "cushion_3": "#F5F0E6",
        "wood": "#A67C52",
        "lamp_metal": "#D0AC58",
        "lamp_shade": "#F5F0E6",
        "tree_pot": "#2E6E8E",
        "trunk": "#6B4226",
        "foliage_1": "#2F7D4F",
        "foliage_2": "#3E9B5F",
        "foliage_3": "#57A773",
        "artwork_1": "#1F4E79",
        "artwork_2": "#F4A261",
        "slab": "#9C8E82",
    },
    "desert": {
        "feature_wall": "#C08552",
        "walls": "#EAD9C2",
        "floor": "#A97C50",
        "rug": "#C96F4A",
        "sofa": "#7A5A3A",
        "cushion_1": "#E9B44C",
        "cushion_2": "#C96F4A",
        "cushion_3": "#F5E6C8",
        "wood": "#6B4226",
        "lamp_metal": "#D0AC58",
        "lamp_shade": "#F5E6C8",
        "tree_pot": "#C08552",
        "trunk": "#5C3A21",
        "foliage_1": "#5A7D4A",
        "foliage_2": "#6B9B5A",
        "foliage_3": "#8AB06B",
        "artwork_1": "#B4552D",
        "artwork_2": "#E9B44C",
        "slab": "#9C8E82",
    },
    "monochrome": {
        "feature_wall": "#3A3A3A",
        "walls": "#D9D9D9",
        "floor": "#9A8B7A",
        "rug": "#6E6E6E",
        "sofa": "#2B2B2B",
        "cushion_1": "#F5F5F5",
        "cushion_2": "#9A9A9A",
        "cushion_3": "#D0AC58",
        "wood": "#4A3F35",
        "lamp_metal": "#D0AC58",
        "lamp_shade": "#F5F5F5",
        "tree_pot": "#3A3A3A",
        "trunk": "#4A3F35",
        "foliage_1": "#3E6B4F",
        "foliage_2": "#4A7D5A",
        "foliage_3": "#5A8F6B",
        "artwork_1": "#2B2B2B",
        "artwork_2": "#D0AC58",
        "slab": "#8E8E8E",
    },
    "jewel": {
        "feature_wall": "#5B2A86",
        "walls": "#E6DFF2",
        "floor": "#B08D5F",
        "rug": "#A93226",
        "sofa": "#0F4C5C",
        "cushion_1": "#E9B44C",
        "cushion_2": "#D4A017",
        "cushion_3": "#F5E6C8",
        "wood": "#5C3A21",
        "lamp_metal": "#D4A017",
        "lamp_shade": "#F5E6C8",
        "tree_pot": "#5B2A86",
        "trunk": "#5C3A21",
        "foliage_1": "#1E6B3A",
        "foliage_2": "#2F7D4F",
        "foliage_3": "#57A773",
        "artwork_1": "#0F4C5C",
        "artwork_2": "#D4A017",
        "slab": "#9C8E82",
    },
}

# Short aliases accepted wherever a style name is: "terracotta" alone
# means warm-terracotta, "sage" means forest, and so on.
_STYLE_ALIASES: dict[str, str] = {
    "terracotta": "warm-terracotta",
    "warm": "warm-terracotta",
    "sage": "forest",
    "green": "forest",
    "blue": "coastal",
    "sand": "desert",
    "grey": "monochrome",
    "gray": "monochrome",
    "graphite": "monochrome",
    "purple": "jewel",
    "amethyst": "jewel",
}

# Mood words map to a style. A mood never invents a new palette.
MOOD_TO_STYLE: dict[str, str] = {
    "calm": "forest",
    "serene": "forest",
    "peaceful": "forest",
    "relaxing": "forest",
    "warm": "warm-terracotta",
    "cozy": "warm-terracotta",
    "cosy": "warm-terracotta",
    "earthy": "desert",
    "bright": "coastal",
    "fresh": "coastal",
    "airy": "coastal",
    "sunny": "desert",
    "bold": "jewel",
    "dramatic": "jewel",
    "rich": "jewel",
    "minimal": "monochrome",
    "modern": "monochrome",
    "neutral": "monochrome",
}

DEFAULT_STYLE = "warm-terracotta"


def _normalise(name: str) -> str:
    return re.sub(r"[\s_]+", "-", name.strip().lower())


def valid_styles() -> list[str]:
    """Style names, in definition order."""
    return list(PALETTES)


def list_palettes() -> list[dict]:
    """Every style with its roles: [{"name": ..., "roles": {role: hex}}]."""
    return [{"name": name, "roles": dict(roles)} for name, roles in PALETTES.items()]


def get_palette(style: str) -> dict[str, str]:
    """Exact style lookup. Unknown style raises, never substitutes."""
    key = _normalise(style)
    key = _STYLE_ALIASES.get(key, key)
    if key not in PALETTES:
        raise ValueError(
            f"Unknown palette style {style!r}. Valid styles: "
            + ", ".join(valid_styles())
            + ". Use pick_palette(style=...) with one of those, or a "
            "mood word: " + ", ".join(sorted(MOOD_TO_STYLE))
        )
    return dict(PALETTES[key])


def pick_palette(style: str | None = None, mood: str | None = None) -> tuple[str, dict[str, str]]:
    """Resolve a style name or a mood word to (style, palette).

    No arguments returns the default, warm-terracotta. An explicit
    style wins over a mood. An unknown style or mood raises ValueError
    listing the valid options; it never silently substitutes another
    palette.
    """
    if style:
        key = _STYLE_ALIASES.get(_normalise(style), _normalise(style))
        return key, get_palette(style)
    if mood:
        key = _normalise(mood)
        if key not in MOOD_TO_STYLE:
            raise ValueError(
                f"Unknown mood {mood!r}. Valid moods: "
                + ", ".join(sorted(MOOD_TO_STYLE))
                + ". Valid styles: " + ", ".join(valid_styles())
            )
        resolved = MOOD_TO_STYLE[key]
        return resolved, dict(PALETTES[resolved])
    return DEFAULT_STYLE, dict(PALETTES[DEFAULT_STYLE])


def validate_palette(palette: dict[str, str]) -> list[str]:
    """Problems with a palette dict: missing roles, bad hexes, bad roles.

    Empty list means the palette is usable. Unknown extra roles are
    reported, not dropped silently.
    """
    problems: list[str] = []
    for role in PALETTE_ROLES:
        if role not in palette:
            problems.append(f"missing role {role!r}")
        elif not isinstance(palette[role], str) or not _HEX_RE.match(palette[role]):
            problems.append(f"role {role!r} has bad hex {palette[role]!r} (want #rrggbb)")
    for role in palette:
        if role not in PALETTE_ROLES:
            problems.append(f"unknown role {role!r}")
    return problems
