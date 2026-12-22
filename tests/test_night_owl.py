from pathlib import Path
import unittest
from unittest.mock import patch

from scripts import night_owl


def screen(name, x, active=True):
    return {"name": name, "active": active, "rect": {"x": x, "width": 1920}}


class StudioTests(unittest.TestCase):
    def test_home_and_office_use_geometry_without_pinning_connectors(self):
        for centre, right in [("HDMI-1", "DP-3-1"), ("DP-3-8", "HDMI-1")]:
            outputs = [screen(right, 3840), screen("eDP-1", 0), screen(centre, 1920),
                       screen("disconnected", 0, False)]
            targets = night_owl.destinations(outputs, "eDP-1")
            self.assertEqual([targets[n] for n in (3, 5, 6, 8, 9, 10)], ["eDP-1"] * 6)
            self.assertEqual([targets[n] for n in (2, 7)], [centre] * 2)
            self.assertEqual([targets[n] for n in (1, 4)], [right] * 2)

    def test_two_screens_prefer_external_then_focus(self):
        for left, right, focused, code in [
            ("eDP-1", "HDMI", "eDP-1", "HDMI"),
            ("HDMI", "eDP-1", "eDP-1", "HDMI"),
            ("DP-1", "HDMI", "DP-1", "DP-1"),
        ]:
            targets = night_owl.destinations([screen(left, 0), screen(right, 1920)], focused)
            self.assertEqual(targets[2], code)
            self.assertNotEqual(targets[1], code)
            self.assertEqual(targets[9], targets[1])

    def test_laptop_only_keeps_all_roles_together(self):
        targets = night_owl.destinations([screen("eDP-1", 0)], "eDP-1")
        self.assertEqual(set(targets.values()), {"eDP-1"})

    @patch.object(night_owl.subprocess, "run")
    def test_search_includes_all_new_keys(self, rofi):
        rofi.return_value.returncode = 1
        config = Path(__file__).resolve().parents[1]
        with patch.object(night_owl, "CONFIG", config):
            night_owl.shortcuts()
        rows = rofi.call_args.kwargs["input"].splitlines()
        keys = {row.split()[0] for row in rows}
        for key in ("P", "Shift+P", "N", "T", "I", "X", "Z", "Shift+W",
                    "Ctrl+Shift+H/J/K/L", "F12"):
            self.assertIn(f"Super+{key}", keys)
        for key in ("U", "G", "B", "M"):
            self.assertNotIn(f"Super+{key}", keys)
