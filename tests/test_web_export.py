import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[1]))
import unittest
import json

from colorstimuli import srgb_to_colorstimulus, xyz_to_colorstimulus
from display import DisplayModel
import numpy as np

from web_export import (
    stimulus_to_css_values,
    stimulus_to_css_custom_properties,
    palette_to_css_custom_properties,
    stimulus_to_design_token,
    palette_to_tailwind_theme,
    stimulus_to_style_dict,
    palette_to_css_stylesheet,
    palette_to_json,
)


class TestWebExportHelpers(unittest.TestCase):
    """Test the internal helper conversions via the public API."""

    @classmethod
    def setUpClass(cls):
        cls.red = srgb_to_colorstimulus([1.0, 0.0, 0.0])
        cls.white = srgb_to_colorstimulus([1.0, 1.0, 1.0])
        cls.black = srgb_to_colorstimulus([0.0, 0.0, 0.0])
        cls.mid_grey = srgb_to_colorstimulus([0.5, 0.5, 0.5])

    def test_css_values_red_hex(self):
        vals = stimulus_to_css_values(self.red)
        self.assertEqual(vals['hex'], '#ff0000')
        self.assertEqual(vals['classification'], 'Red')

    def test_css_values_white_hex(self):
        vals = stimulus_to_css_values(self.white)
        self.assertEqual(vals['hex'], '#ffffff')

    def test_css_values_black_hex(self):
        vals = stimulus_to_css_values(self.black)
        self.assertEqual(vals['hex'], '#000000')
        self.assertFalse(vals['is_out_of_gamut'])

    def test_css_values_contains_all_keys(self):
        vals = stimulus_to_css_values(self.red)
        expected_keys = {'hex', 'rgb', 'lab', 'oklch', 'color_srgb',
                         'is_out_of_gamut', 'classification', 'depth', 'ncs_hue'}
        self.assertEqual(set(vals.keys()), expected_keys)

    def test_css_values_lab_format(self):
        vals = stimulus_to_css_values(self.red)
        self.assertTrue(vals['lab'].startswith('lab('))
        self.assertTrue(vals['lab'].endswith(')'))

    def test_css_values_oklch_format(self):
        vals = stimulus_to_css_values(self.red)
        self.assertTrue(vals['oklch'].startswith('oklch('))
        self.assertTrue(vals['oklch'].endswith(')'))

    def test_css_values_color_srgb_format(self):
        vals = stimulus_to_css_values(self.red)
        self.assertTrue(vals['color_srgb'].startswith('color(srgb '))


class TestCSSCustomProperties(unittest.TestCase):
    """Test CSS custom property generation."""

    @classmethod
    def setUpClass(cls):
        cls.red = srgb_to_colorstimulus([1.0, 0.0, 0.0])
        cls.blue = srgb_to_colorstimulus([0.0, 0.0, 1.0])

    def test_single_stimulus_properties(self):
        css = stimulus_to_css_custom_properties(self.red)
        self.assertIn('--color-hex:', css)
        self.assertIn('--color-rgb:', css)
        self.assertIn('--color-lab:', css)
        self.assertIn('--color-oklch:', css)
        self.assertIn('#ff0000', css)

    def test_custom_prefix(self):
        css = stimulus_to_css_custom_properties(self.red, prefix="brand")
        self.assertIn('--brand-hex:', css)
        self.assertNotIn('--color-hex:', css)

    def test_palette_root_block(self):
        palette = [self.red, self.blue]
        css = palette_to_css_custom_properties(palette)
        self.assertIn(':root {', css)
        self.assertIn('--palette-0-hex:', css)
        self.assertIn('--palette-1-hex:', css)


class TestDesignTokens(unittest.TestCase):
    """Test design token generation."""

    @classmethod
    def setUpClass(cls):
        cls.red = srgb_to_colorstimulus([1.0, 0.0, 0.0])
        cls.green = srgb_to_colorstimulus([0.0, 1.0, 0.0])

    def test_single_token_structure(self):
        token = stimulus_to_design_token(self.red)
        self.assertIn('name', token)
        self.assertIn('value', token)
        self.assertIn('css', token)
        self.assertIn('meta', token)
        self.assertEqual(token['value'], '#ff0000')

    def test_custom_token_name(self):
        token = stimulus_to_design_token(self.red, token_name="primary")
        self.assertEqual(token['name'], 'primary')

    def test_token_css_formats(self):
        token = stimulus_to_design_token(self.red)
        css = token['css']
        self.assertIn('hex', css)
        self.assertIn('rgb', css)
        self.assertIn('lab', css)
        self.assertIn('oklch', css)
        self.assertIn('color_srgb', css)

    def test_tailwind_theme(self):
        palette = [self.red, self.green]
        theme = palette_to_tailwind_theme(palette)
        self.assertIsInstance(theme, dict)
        self.assertEqual(len(theme), 2)
        # All values should be hex strings
        for val in theme.values():
            self.assertTrue(val.startswith('#'))

    def test_tailwind_custom_names(self):
        palette = [self.red, self.green]
        theme = palette_to_tailwind_theme(palette, token_names=["danger", "success"])
        self.assertIn('danger', theme)
        self.assertIn('success', theme)


class TestCSSInJS(unittest.TestCase):
    """Test CSS-in-JS style dict generation."""

    @classmethod
    def setUpClass(cls):
        cls.red = srgb_to_colorstimulus([1.0, 0.0, 0.0])

    def test_style_dict_default(self):
        style = stimulus_to_style_dict(self.red)
        self.assertIn('color', style)
        self.assertEqual(style['color'], '#ff0000')

    def test_style_dict_custom_property(self):
        style = stimulus_to_style_dict(self.red, property_name="backgroundColor")
        self.assertIn('backgroundColor', style)
        self.assertNotIn('color', style)

    def test_style_dict_prefer_oklch(self):
        style = stimulus_to_style_dict(self.red, prefer="oklch")
        self.assertTrue(style['color'].startswith('oklch('))


class TestStylesheetAndJSON(unittest.TestCase):
    """Test full stylesheet and JSON export."""

    @classmethod
    def setUpClass(cls):
        cls.palette = [
            srgb_to_colorstimulus([1.0, 0.0, 0.0]),
            srgb_to_colorstimulus([0.0, 0.0, 1.0]),
        ]

    def test_stylesheet_with_utility_classes(self):
        css = palette_to_css_stylesheet(self.palette)
        self.assertIn(':root {', css)
        self.assertIn('.bg-palette-0', css)
        self.assertIn('.text-palette-1', css)

    def test_stylesheet_without_utility_classes(self):
        css = palette_to_css_stylesheet(self.palette, include_utility_classes=False)
        self.assertIn(':root {', css)
        self.assertNotIn('.bg-', css)

    def test_json_export(self):
        json_str = palette_to_json(self.palette)
        data = json.loads(json_str)
        self.assertIsInstance(data, list)
        self.assertEqual(len(data), 2)
        self.assertIn('name', data[0])
        self.assertIn('value', data[0])


if __name__ == "__main__":
    unittest.main()
