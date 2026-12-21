import importlib.util
from importlib.machinery import SourceFileLoader
from pathlib import Path
import subprocess
import unittest
from unittest.mock import call, patch


path = Path(__file__).resolve().parents[1] / "i3/volume"
spec = importlib.util.spec_from_loader("volume", SourceFileLoader("volume", str(path)))
volume = importlib.util.module_from_spec(spec)
spec.loader.exec_module(volume)


def sink(name, port, kind, bus="pci"):
    return {
        "name": name, "description": name, "active_port": port,
        "properties": {"device.bus": bus, "device.id": "48"},
        "ports": [{"type": kind, "name": port, "availability": "available"}],
        "volume": {"front-left": {"value_percent": "37%"}}, "mute": False,
    }


HEADSET = sink("MDR-1000X", "headset-output", "Headset", "bluetooth")
SPEAKERS = sink("internal", "[Out] Speaker", "Speaker")
HDMI = sink("display", "[Out] HDMI1", "HDMI")
CARD = {
    "name": "laptop", "index": 48, "active_profile": "HiFi (Headphones)",
    "ports": {"[Out] Speaker": {"availability": "availability unknown",
                                 "profiles": ["HiFi (Speaker)"]}},
    "profiles": {"HiFi (Speaker)": {"available": True}},
}


class VolumeTests(unittest.TestCase):
    def test_default_name_and_volume_stay_together_even_when_muted(self):
        for device, name in [(HEADSET, "MDR-1000X"), (HDMI, "HDMI 1"), (SPEAKERS, "Speakers"),
                             (sink("line", "[Out] Headphones", "Headphones"), "Headphones")]:
            with self.subTest(name=name), patch.object(volume, "pactl", return_value=device["name"]), \
                    patch.object(volume, "devices", return_value=[device]):
                full, short, _ = volume.status()
                self.assertIn(name, full)
                self.assertIn("37%", full)
                self.assertIn("37%", short)
                with patch.dict(device, mute=True):
                    muted, _, _ = volume.status()
                    self.assertIn(name, muted)
                    self.assertIn(volume.MUTED, muted)
                    self.assertNotIn("37%", muted)

    def test_cancel_or_select_output_by_menu_index(self):
        for result in (subprocess.CompletedProcess([], 1), subprocess.CompletedProcess([], 0, "1")):
            with patch.object(volume, "devices", side_effect=[[HDMI, HEADSET], []]), \
                    patch.object(volume, "pactl", return_value="MDR-1000X") as pactl, \
                    patch.object(subprocess, "run", return_value=result) as rofi:
                volume.click("2")
                rows = rofi.call_args.kwargs["input"].splitlines()
                self.assertIn("MDR-1000X", rows[0])
                self.assertIn("✓", rows[0])
                self.assertIn("HDMI 1", rows[1])
                expected = [call("get-default-sink")]
                if result.returncode == 0:
                    expected.append(call("set-default-sink", "display"))
                self.assertEqual(pactl.call_args_list, expected)

    def test_speakers_appear_after_switching_laptop_profile(self):
        with patch.object(volume, "devices", side_effect=[[HEADSET], [CARD], [HEADSET, SPEAKERS]]), \
                patch.object(volume, "pactl", return_value="MDR-1000X") as pactl, \
                patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "1")):
            volume.click("2")
        self.assertEqual(pactl.call_args_list, [
            call("get-default-sink"), call("set-card-profile", "laptop", "HiFi (Speaker)"),
            call("set-default-sink", "internal"),
        ])

    def test_missing_speakers_restore_previous_profile(self):
        with patch.object(volume, "devices", side_effect=[[HEADSET], [CARD]]), \
                patch.object(volume, "pactl", return_value="MDR-1000X") as pactl, \
                patch.object(volume, "PROFILE_TIMEOUT_SECONDS", 0), \
                patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "1")):
            with self.assertRaises(TimeoutError):
                volume.click("2")
        self.assertEqual(pactl.call_args, call("set-card-profile", "laptop", "HiFi (Headphones)"))

    def test_original_mouse_controls(self):
        with patch.object(volume, "pactl") as pactl, patch.object(subprocess, "Popen") as launch:
            for button in ("1", "3", "4", "5"):
                volume.click(button)
        self.assertEqual(launch.call_args.args[0], ["pavucontrol"])
        self.assertEqual(pactl.call_args_list, [
            call("set-sink-mute", "@DEFAULT_SINK@", "toggle"),
            call("set-sink-volume", "@DEFAULT_SINK@", "+5%"),
            call("set-sink-volume", "@DEFAULT_SINK@", "-5%"),
        ])
