#!/usr/bin/python3
"""Night Owl Studio commands for i3 and Rofi."""

import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time


CONFIG = Path.home() / ".config"
WORKSPACES = {"Chrome": (1, ""), "Project": (2, ""), "Outlook": (8, ""), "Teams": (9, "")}
CODE = 'workspace --no-auto-back-and-forth number "2: "'
WEB_APPS = {
    "Outlook": "faolnafnngnfdaknnbpnkhgohbobgegn",
    "Teams": "ompifgpmddkgmclendfeacglnodjjndh",
}
STARTUP_TIMEOUT_SECONDS = 15


def i3(message, command=None):
    args = ["i3-msg", "-t", message]
    if command:
        args.append(command)
    result = subprocess.run(args, check=True, text=True, capture_output=True)
    response = json.loads(result.stdout)
    if command and any(not item["success"] for item in response):
        raise RuntimeError(response)
    return response


def destinations(outputs, focused):
    screens = sorted(
        (output for output in outputs if output["active"]),
        key=lambda output: output["rect"]["x"] + output["rect"]["width"] / 2,
    )
    left, right = screens[0]["name"], screens[-1]["name"]
    if len(screens) == 2:
        # Keep code on the external display, whichever side it is on.
        external = [screen["name"] for screen in screens
                    if not screen["name"].startswith(("eDP", "LVDS", "DSI"))]
        code = external[0] if len(external) == 1 else focused
        other = right if code == left else left
        left = right = other
    else:
        code = screens[len(screens) // 2]["name"]
    return {1: right, 2: code, 3: left, 4: right, 5: left, 6: left,
            7: code, 8: left, 9: left, 10: left}


def arrange(only=None):
    workspaces = i3("get_workspaces")
    focused = next(ws["output"] for ws in workspaces if ws["focused"])
    targets = destinations(i3("get_outputs"), focused)
    for ws in workspaces:
        if only is not None and ws["num"] not in only:
            continue
        target = targets.get(ws["num"])
        if target and target != ws["output"]:
            i3("command", f'[con_id={ws["id"]}] move workspace to output {json.dumps(target)}')

    # i3 can replace empty workspaces when moving the last workspace off a screen.
    current = {ws["num"]: ws for ws in i3("get_workspaces")}
    if targets[1] != targets[9] and 9 in current:
        i3("command", f'[con_id={current[9]["id"]}] focus')
    if targets[1] != targets[2] and 1 in current:
        i3("command", f'[con_id={current[1]["id"]}] focus')
    code_output = json.dumps(targets[2])
    if 2 not in current:
        i3("command", f"focus output {code_output}")
    i3("command", CODE)
    if 2 in current and current[2]["output"] != targets[2]:
        i3("command", f"move workspace to output {code_output}; {CODE}")


def project(named=False, work=False):
    i3("command", CODE)
    picker = CONFIG / "scripts/fuzzy-select-project.sh"
    args = ["alacritty", "--title", "Project"]
    if work:
        args.extend(["--class", "Alacritty,start-work"])
    args.extend(["-e", "bash", str(picker)])
    if named:
        args.append("--name-session")
    subprocess.Popen(args)


def work_app(properties):
    instance = properties.get("instance", "")
    if instance == "start-work" and properties.get("class") == "Alacritty":
        return "Project"
    if instance == "google-chrome" and properties.get("class") == "Google-chrome":
        return "Chrome"
    for app, app_id in WEB_APPS.items():
        if instance in (f"crx_{app_id}", f"chrome-{app_id}-Default"):
            return app
    return None


def work_windows():
    windows = {}

    def visit(node, workspace=None):
        if node["type"] == "workspace":
            workspace = node["num"]
        app = work_app(node.get("window_properties") or {})
        # Prefer an existing window on its assigned workspace over a second browser elsewhere.
        if app and (app not in windows or workspace == WORKSPACES[app][0]):
            windows[app] = (node["id"], workspace)
        for child in node["nodes"] + node["floating_nodes"]:
            visit(child, workspace)

    visit(i3("get_tree"))
    return windows


def wait_for_windows(expected):
    deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
    windows = work_windows()
    while expected - windows.keys() and time.monotonic() < deadline:
        time.sleep(0.25)
        windows = work_windows()
    return windows


def open_work_apps():
    existing = work_windows()
    browser_apps = ("Chrome", *WEB_APPS)
    for app in browser_apps:
        if app not in existing:
            args = ["google-chrome", "--profile-directory=Default"]
            if app in WEB_APPS:
                args.append(f"--app-id={WEB_APPS[app]}")
            subprocess.Popen(args)

    windows = wait_for_windows(set(browser_apps))
    for app, (container, workspace) in windows.items():
        number, icon = WORKSPACES[app]
        if workspace != number:
            i3("command", f'[con_id={container}] move container to workspace number "{number}: {icon}"')
    arrange(only={number for number, _ in WORKSPACES.values()})
    if "Project" in windows:
        i3("command", f'[con_id={windows["Project"][0]}] focus')
    else:
        project(work=True)
        windows = wait_for_windows({"Project"})
    missing = WORKSPACES.keys() - windows.keys()
    if missing:
        raise RuntimeError("Start Work · windows not found: " + ", ".join(sorted(missing)))


def start_work():
    # A second launch can arrive before Chrome has mapped its first window.
    lock_path = Path(os.environ["XDG_RUNTIME_DIR"]) / "start-work.lock"
    with lock_path.open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        open_work_apps()


def shortcuts():
    rows = (CONFIG / "i3/SHORTCUTS.md").read_text().splitlines()
    lines = []
    for row in rows:
        if row.startswith("| "):
            key, action = row.strip("|").split("|")
            lines.append(f"{key.strip():32}  {action.strip()}")
    result = subprocess.run(
        ["rofi", "-dmenu", "-i", "-no-custom", "-no-show-icons", "-p", "Shortcuts",
         "-theme-str", "listview { lines: 9; } window { width: 92ch; }"],
        input="\n".join(lines), text=True, capture_output=True,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr)


if __name__ == "__main__":
    commands = {"project": project, "named": lambda: project(named=True),
                "arrange": arrange, "keys": shortcuts, "start-work": start_work}
    try:
        commands[sys.argv[1]]()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        subprocess.run(["rofi", "-e", f"Night Owl · {error}"], check=False)
        sys.exit(1)
