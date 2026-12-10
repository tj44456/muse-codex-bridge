#!/usr/bin/env python3
"""Existing TrueVR launcher with bounded editor discovery and no-launch inspection."""
import argparse
import json
import os
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "TrueVR_Reconstruction_Unity6_PC_Quest"
VERSION = re.compile(r"^\d+\.\d+\.\d+[abfp]\d+$")


def log(message):
    print("[TrueVR] " + message, flush=True)


def isproject(path):
    return (path / "Assets").is_dir() and (path / "Packages/manifest.json").is_file()


def locate(explicit=None):
    # An explicit wrong path must not silently open a different project.
    candidates = [Path(explicit)] if explicit else [HERE / NAME, HERE.parent / NAME, Path.cwd() / NAME, HERE]
    checked = []
    for candidate in candidates:
        candidate = candidate.expanduser().resolve()
        if candidate in checked:
            continue
        checked.append(candidate)
        if isproject(candidate):
            return candidate, checked
    return None, checked


def project_version(project):
    file = project / "ProjectSettings/ProjectVersion.txt"
    if not file.is_file():
        raise ValueError("ProjectSettings/ProjectVersion.txt is missing; editor compatibility is unknown.")
    match = re.search(r"^m_EditorVersion:\s*(\S+)\s*$", file.read_text(encoding="utf-8-sig"), re.M)
    if not match or not VERSION.fullmatch(match.group(1)):
        raise ValueError("Project editor version is missing or invalid.")
    return match.group(1)


def editor_version(path):
    # Only standard version/Editor/Unity.exe installs are auto-selected.
    value = path.parent.parent.name if path.parent.name.lower() == "editor" else ""
    return value if VERSION.fullmatch(value) else None


def default_roots():
    roots = [Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Unity/Hub/Editor"]
    for drive in "CDEF":
        roots.extend([Path(drive + ":/Unity Installs"), Path(drive + ":/Program Files/Unity/Hub/Editor")])
    return list(dict.fromkeys(roots))


def resolve_editor(expected, explicit=None, roots=None, environment=None):
    environment = os.environ if environment is None else environment
    selected = explicit or environment.get("UNITY_EDITOR")
    if selected:
        path = Path(selected).expanduser().resolve()
        if path.name.lower() != "unity.exe" or not path.is_file():
            raise ValueError("Explicit Unity editor is missing or is not Unity.exe: " + str(path))
        if editor_version(path) != expected:
            raise ValueError("Explicit editor version does not match project " + expected + "; no automatic project upgrade. Use a version/Editor/Unity.exe installation.")
        return path, "--unity" if explicit else "UNITY_EDITOR", [path]
    checked = []
    for root in default_roots() if roots is None else roots:
        root = Path(root).expanduser().resolve()
        direct = root / expected / "Editor/Unity.exe"
        candidates = [direct]
        if root.is_dir():
            # One level, no recursive whole-drive scans or network queries.
            candidates.extend(sorted(root.glob("*/Editor/Unity.exe"), key=lambda p: str(p).casefold()))
        for path in candidates:
            if path not in checked:
                checked.append(path)
            if path.is_file() and editor_version(path) == expected:
                return path, "bounded installation-root discovery", checked
    raise ValueError("Unity " + expected + " was not found. Use --unity PATH or --unity-root ROOT; no version substitution was made.")


def inspect(project, editor=None, roots=None):
    required = ["Assets/TrueVR/Scripts/StereoDepthReconstructor.cs", "Assets/TrueVR/Scripts/AutoFocusConvergence.cs"]
    missing = [name for name in required if not (project / name).is_file()]
    if missing:
        raise ValueError("Required TrueVR files missing: " + ", ".join(missing))
    expected = project_version(project)
    executable, reason, checked = resolve_editor(expected, editor, roots)
    scenes = list((project / "Assets").rglob("*.unity"))
    settings = project / "ProjectSettings/EditorBuildSettings.asset"
    settings_text = settings.read_text(encoding="utf-8-sig") if settings.is_file() else ""
    enabled = re.findall(r"- enabled:\s*1\s*\n\s*path:\s*([^\r\n]+)", settings_text)
    return {
        "project": str(project), "project_version": expected,
        "editor": str(executable), "resolution": reason,
        "checked_candidates": [str(path) for path in checked],
        "scene_asset_count": len(scenes), "enabled_scene_count": len(enabled),
        "enabled_scene_paths": enabled,
        "build_ready": bool(enabled) and all((project / name).is_file() for name in enabled),
        "editor_started": False, "reconstruction_runtime_verified": False,
        "scope": "File/discovery inspection only; no Unity, build, network, device or graphics session is started."
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project")
    parser.add_argument("--unity", help="Exact version/Editor/Unity.exe override")
    parser.add_argument("--unity-root", action="append", help="Additional installation root; repeatable")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--open", action="store_true")
    actions.add_argument("--build-windows", action="store_true")
    actions.add_argument("--build-quest", action="store_true")
    actions.add_argument("--inspect", action="store_true", help="Report discovery and readiness without launching")
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args(argv)
    project, checked = locate(args.project)
    if not project:
        log("Unity project not found. Checked: " + "; ".join(map(str, checked)))
        return 2
    try:
        roots = [Path(value) for value in args.unity_root] + default_roots() if args.unity_root else None
        result = inspect(project, args.unity, roots)
    except (ValueError, OSError) as error:
        log(str(error))
        return 3
    if args.inspect:
        print(json.dumps(result, indent=2))
        return 0
    log("Using Unity project: " + str(project))
    log("Required TrueVR files found.")
    log("Unity Editor: " + result["editor"])
    if not result["build_ready"]:
        log("No complete enabled scene is configured; reconstruction playback/build is not ready.")
    if args.build_windows or args.build_quest:
        if not result["build_ready"]:
            return 4
        platform = "Windows" if args.build_windows else "Quest"
        return subprocess.run([result["editor"], "-batchmode", "-quit", "-projectPath", str(project),
            "-executeMethod", "TrueVR.EditorTools.TrueVRBuildAutomation.Build" + platform,
            "-logFile", str(HERE / ("unity_" + platform.lower() + ".log"))], check=False).returncode
    if args.open:
        subprocess.Popen([result["editor"], "-projectPath", str(project)], shell=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
