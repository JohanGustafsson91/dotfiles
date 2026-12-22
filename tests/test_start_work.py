import unittest
from unittest.mock import patch

from scripts import night_owl as studio


def window(instance, number, container, window_class="Google-chrome"):
    properties = {"class": window_class, "instance": instance}
    child = {"type": "con", "id": container, "window_properties": properties,
             "nodes": [], "floating_nodes": []}
    return {"type": "workspace", "num": number, "nodes": [child], "floating_nodes": []}


class StartWorkTests(unittest.TestCase):
    def test_browser_and_work_apps_are_distinct_from_personal_windows(self):
        tree = {"type": "root", "nodes": [
            window("trello.com_", 5, 50),
            window("chrome-bbdeiblfgdokhlblpgeaokenkfknecgl-Default", 3, 30),
            window("google-chrome", 1, 10),
            window("google-chrome", 7, 70),
            window("chrome-faolnafnngnfdaknnbpnkhgohbobgegn-Default", 8, 80),
            window("crx_ompifgpmddkgmclendfeacglnodjjndh", 9, 90),
            window("Alacritty", 2, 20, "Alacritty"),
        ], "floating_nodes": [window("start-work", 2, 21, "Alacritty")]}
        with patch.object(studio, "i3", return_value=tree):
            self.assertEqual(studio.work_windows(), {
                "Chrome": (10, 1), "Outlook": (80, 8), "Teams": (90, 9), "Project": (21, 2),
            })

    def test_partial_start_only_launches_missing_app_and_refocuses_project(self):
        opened = {"Chrome": (10, 1), "Outlook": (80, 8), "Project": (21, 2)}
        ready = {**opened, "Teams": (90, 9)}
        with patch.object(studio, "work_windows", side_effect=[opened, ready]), \
                patch.object(studio.subprocess, "Popen") as launch, \
                patch.object(studio, "arrange") as arrange, patch.object(studio, "i3") as ipc:
            studio.open_work_apps()
        launch.assert_called_once_with(["google-chrome", "--profile-directory=Default",
                                        "--app-id=ompifgpmddkgmclendfeacglnodjjndh"])
        arrange.assert_called_once_with(only={1, 2, 8, 9})
        ipc.assert_called_once_with("command", "[con_id=21] focus")

    def test_timeout_identifies_missing_app_and_keeps_project_available(self):
        opened = {"Chrome": (10, 1), "Teams": (90, 9)}
        with patch.object(studio, "STARTUP_TIMEOUT_SECONDS", 0), \
                patch.object(studio, "work_windows", side_effect=[
                    opened, opened, {**opened, "Project": (20, 2)}]), \
                patch.object(studio.subprocess, "Popen") as launch, \
                patch.object(studio, "arrange"), patch.object(studio, "i3"):
            with self.assertRaisesRegex(RuntimeError, "windows not found: Outlook$"):
                studio.open_work_apps()
        self.assertEqual([call.args[0][0] for call in launch.call_args_list],
                         ["google-chrome", "alacritty"])
