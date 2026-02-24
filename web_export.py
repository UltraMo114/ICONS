"""
web_export.py — Bridge between ICONS color science and modern CSS/Web workflows.

Converts ColorStimulus objects into:
- CSS custom properties (--color-*)
- Modern CSS color functions: oklch(), lab(), color(srgb ...)
- Design tokens (JSON) compatible with Tailwind / CSS-in-JS
- Inline style dicts for React/CSS-in-JS frameworks
"""

import json
import math
from typing import Any, Dict, List, Optional, Union

try:
    from .models import ColorStimulus, AppearanceData, DisplayRepresentation
except ImportError:
    from models import ColorStimulus, AppearanceData, DisplayRepresentation


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _round(value: float, decimals: int = 4) -> float:
    """Round a float, stripping unnecessary trailing zeros."""
    return round(value, decimals)


def _rgb_to_hex(rgb: List[float]) -> str:
    """Convert [0-1] RGB list to #rrggbb hex string."""
    r, g, b = [max(0, min(255, round(v * 255))) for v in rgb]
    return f"#{r:02x}{g:02x}{b:02x}"


def _rgb_to_css_rgb(rgb: List[float]) -> str:
    """Convert [0-1] RGB to CSS rgb() function string."""
    r, g, b = [_round(v, 4) for v in rgb]
    return f"rgb({_round(r*255, 1)} {_round(g*255, 1)} {_round(b*255, 1)})"


def _lab_to_css_lab(lab: List[float]) -> str:
    """Convert CIELAB [L*, a*, b*] to CSS lab() function (CSS Color Level 4)."""
    L, a, b = [_round(v, 2) for v in lab]
    return f"lab({L}% {a} {b})"


def _lab_to_css_oklch(lab: List[float], jch: List[float]) -> str:
    """
    Generate CSS oklch() approximation from JCh values.
    Note: oklch uses OKLab lightness (0-1), chroma, and hue.
    We map J (0-100) -> L (0-1), C stays as-is, h stays as-is.
    This is an approximation — sCAM J != OKLab L, but it's
    perceptually close enough for CSS preview purposes.
    """
    L = _round(jch[0] / 100.0, 4)
    C = _round(jch[1] / 100.0, 4)  # Normalize chroma for oklch scale
    h = _round(jch[2], 2)
    return f"oklch({L} {C} {h})"


def _rgb_to_css_color_srgb(rgb: List[float]) -> str:
    """Convert [0-1] RGB to CSS color(srgb r g b) function."""
    r, g, b = [_round(v, 4) for v in rgb]
    return f"color(srgb {r} {g} {b})"


def _sanitize_token_name(name: str) -> str:
    """Convert u_name or classification to a valid CSS/JS token name."""
    return name.lower().replace(" ", "-").replace("_", "-")


# ---------------------------------------------------------------------------
# Single color → CSS formats
# ---------------------------------------------------------------------------

def stimulus_to_css_values(stimulus: ColorStimulus) -> Dict[str, str]:
    """
    Extract all CSS-ready color representations from a ColorStimulus.

    Returns a dict with keys:
        hex, rgb, lab, oklch, color_srgb, classification, depth, ncs_hue
    """
    srgb_rep = stimulus.display_representations.get('sRGB')
    appearance = stimulus.appearance

    if srgb_rep is None or appearance is None:
        raise ValueError("ColorStimulus missing sRGB display or appearance data.")

    rgb = srgb_rep.rgb_values
    lab = appearance.lab_value
    jch = appearance.JCh

    return {
        'hex': _rgb_to_hex(rgb),
        'rgb': _rgb_to_css_rgb(rgb),
        'lab': _lab_to_css_lab(lab),
        'oklch': _lab_to_css_oklch(lab, jch),
        'color_srgb': _rgb_to_css_color_srgb(rgb),
        'is_out_of_gamut': srgb_rep.is_out_of_gamut,
        'classification': appearance.classification,
        'depth': appearance.depth_description,
        'ncs_hue': appearance.NCS_name,
    }


# ---------------------------------------------------------------------------
# CSS Custom Properties generation
# ---------------------------------------------------------------------------

def stimulus_to_css_custom_properties(
    stimulus: ColorStimulus,
    prefix: str = "color",
) -> str:
    """
    Generate CSS custom properties (variables) for a single ColorStimulus.

    Args:
        stimulus: The color to export.
        prefix: CSS variable prefix (default: "color").

    Returns:
        A string of CSS custom property declarations, e.g.:
            --color-hex: #ff6347;
            --color-rgb: rgb(255 99.2 71.2);
            --color-lab: lab(54.29% 80.81 69.88);
            --color-oklch: oklch(0.5429 0.8081 69.88);
            --color-name: Red;
            --color-depth: Deep;
    """
    vals = stimulus_to_css_values(stimulus)
    lines = [
        f"--{prefix}-hex: {vals['hex']};",
        f"--{prefix}-rgb: {vals['rgb']};",
        f"--{prefix}-lab: {vals['lab']};",
        f"--{prefix}-oklch: {vals['oklch']};",
        f"--{prefix}-srgb: {vals['color_srgb']};",
        f"--{prefix}-name: {vals['classification']};",
        f"--{prefix}-depth: {vals['depth']};",
        f"--{prefix}-ncs: {vals['ncs_hue']};",
    ]
    if vals['is_out_of_gamut']:
        lines.append(f"/* WARNING: out of sRGB gamut — hex/rgb are clipped */")
    return "\n".join(lines)


def palette_to_css_custom_properties(
    stimuli: List[ColorStimulus],
    prefix: str = "palette",
) -> str:
    """
    Generate a :root block with CSS custom properties for a list of colors.

    Each color is indexed: --palette-0-hex, --palette-1-hex, etc.
    """
    blocks = []
    for i, stim in enumerate(stimuli):
        block = stimulus_to_css_custom_properties(stim, prefix=f"{prefix}-{i}")
        blocks.append(block)
    inner = "\n".join(f"  {line}" for block in blocks for line in block.split("\n"))
    return f":root {{\n{inner}\n}}"


# ---------------------------------------------------------------------------
# Design Tokens (JSON) — Tailwind / Style Dictionary compatible
# ---------------------------------------------------------------------------

def stimulus_to_design_token(
    stimulus: ColorStimulus,
    token_name: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Convert a ColorStimulus into a design token dict.

    Compatible with Style Dictionary / Tailwind CSS theme format.
    """
    vals = stimulus_to_css_values(stimulus)
    name = token_name or _sanitize_token_name(
        stimulus.u_name or vals['classification']
    )

    return {
        'name': name,
        'value': vals['hex'],
        'css': {
            'hex': vals['hex'],
            'rgb': vals['rgb'],
            'lab': vals['lab'],
            'oklch': vals['oklch'],
            'color_srgb': vals['color_srgb'],
        },
        'meta': {
            'classification': vals['classification'],
            'depth': vals['depth'],
            'ncs_hue': vals['ncs_hue'],
            'is_out_of_gamut': vals['is_out_of_gamut'],
            'u_name': stimulus.u_name,
        },
    }


def palette_to_design_tokens(
    stimuli: List[ColorStimulus],
    token_names: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """Convert a list of ColorStimulus objects into design token dicts."""
    names = token_names or [None] * len(stimuli)
    return [
        stimulus_to_design_token(stim, name)
        for stim, name in zip(stimuli, names)
    ]


# ---------------------------------------------------------------------------
# Tailwind CSS theme export
# ---------------------------------------------------------------------------

def palette_to_tailwind_theme(
    stimuli: List[ColorStimulus],
    token_names: Optional[List[str]] = None,
) -> Dict[str, str]:
    """
    Generate a Tailwind CSS color theme object.

    Returns a dict like:
        {"red-deep": "#b22222", "blue-pale": "#add8e6", ...}

    Usable directly in tailwind.config.js:
        module.exports = { theme: { extend: { colors: <this dict> } } }
    """
    names = token_names or [None] * len(stimuli)
    theme = {}
    for stim, name in zip(stimuli, names):
        vals = stimulus_to_css_values(stim)
        key = name or _sanitize_token_name(
            f"{vals['classification']}-{vals['depth']}"
        )
        theme[key] = vals['hex']
    return theme


# ---------------------------------------------------------------------------
# CSS-in-JS style dict (React / styled-components / Emotion)
# ---------------------------------------------------------------------------

def stimulus_to_style_dict(
    stimulus: ColorStimulus,
    property_name: str = "color",
    prefer: str = "hex",
) -> Dict[str, str]:
    """
    Generate a CSS-in-JS compatible style dict for a single color.

    Args:
        stimulus: The color to export.
        property_name: CSS property name (e.g. "color", "backgroundColor").
        prefer: Which format to use — "hex", "rgb", "lab", "oklch", "color_srgb".

    Returns:
        e.g. {"color": "#ff6347"}
    """
    vals = stimulus_to_css_values(stimulus)
    value = vals.get(prefer, vals['hex'])
    return {property_name: value}


# ---------------------------------------------------------------------------
# Convenience: full CSS stylesheet export
# ---------------------------------------------------------------------------

def palette_to_css_stylesheet(
    stimuli: List[ColorStimulus],
    prefix: str = "palette",
    include_utility_classes: bool = True,
) -> str:
    """
    Generate a complete CSS stylesheet with custom properties and utility classes.

    Args:
        stimuli: List of colors to export.
        prefix: CSS variable prefix.
        include_utility_classes: If True, also generate .bg-* and .text-* classes.
    """
    # :root block with custom properties
    root_block = palette_to_css_custom_properties(stimuli, prefix=prefix)

    if not include_utility_classes:
        return root_block

    # Utility classes
    utility_lines = []
    for i, stim in enumerate(stimuli):
        vals = stimulus_to_css_values(stim)
        cls_name = _sanitize_token_name(vals['classification'])
        hex_val = vals['hex']
        utility_lines.append(
            f".bg-{prefix}-{i} {{ background-color: var(--{prefix}-{i}-hex, {hex_val}); }}"
        )
        utility_lines.append(
            f".text-{prefix}-{i} {{ color: var(--{prefix}-{i}-hex, {hex_val}); }}"
        )

    return root_block + "\n\n" + "\n".join(utility_lines)


# ---------------------------------------------------------------------------
# JSON export helpers
# ---------------------------------------------------------------------------

def palette_to_json(
    stimuli: List[ColorStimulus],
    token_names: Optional[List[str]] = None,
    indent: int = 2,
) -> str:
    """Export a palette as a JSON string of design tokens."""
    tokens = palette_to_design_tokens(stimuli, token_names)
    return json.dumps(tokens, indent=indent, ensure_ascii=False)
