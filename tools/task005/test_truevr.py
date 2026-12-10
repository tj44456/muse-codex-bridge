"""Disposable filesystem fixtures; placeholder editors are never executed."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import truevr


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="truevr-path-tests-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.project = self.root / "project with spaces"
        for name in ["Assets/TrueVR/Scripts", "Packages", "ProjectSettings"]:
            (self.project / name).mkdir(parents=True)
        (self.project / "Packages/manifest.json").write_text('{"dependencies":{}}')
        (self.project / "ProjectSettings/ProjectVersion.txt").write_text("m_EditorVersion: 6000.3.5f2\n")
        (self.project / "ProjectSettings/EditorBuildSettings.asset").write_text("m_Scenes: []\n")
        for name in ["StereoDepthReconstructor.cs", "AutoFocusConvergence.cs"]:
            (self.project / "Assets/TrueVR/Scripts" / name).write_text("// fixture")
        self.editor = self.make_editor("6000.3.5f2")
        self.addCleanup(patch.stopall)
        patch.dict(truevr.os.environ, {"UNITY_EDITOR": ""}).start()
        patch.object(truevr, "default_roots", return_value=[self.root / "installs"]).start()
        self.spawn = patch.object(truevr.subprocess, "Popen", side_effect=AssertionError("unexpected launch")).start()
        self.run = patch.object(truevr.subprocess, "run", side_effect=AssertionError("unexpected build")).start()

    def make_editor(self, version):
        editor = self.root / "installs" / version / "Editor/Unity.exe"
        editor.parent.mkdir(parents=True)
        editor.write_bytes(b"not executable; resolution fixture only")
        return editor

    def test_custom_root_exact_version_not_newer(self):
        self.make_editor("6000.9.1f1")
        path, _, _ = truevr.resolve_editor("6000.3.5f2", environment={})
        self.assertEqual(path, self.editor)

    def test_explicit_override_wins_over_stale_environment(self):
        path, reason, _ = truevr.resolve_editor("6000.3.5f2", str(self.editor), environment={"UNITY_EDITOR": "missing.exe"})
        self.assertEqual((path, reason), (self.editor, "--unity"))

    def test_environment_override(self):
        path, reason, _ = truevr.resolve_editor("6000.3.5f2", environment={"UNITY_EDITOR": str(self.editor)})
        self.assertEqual((path, reason), (self.editor, "UNITY_EDITOR"))

    def test_bad_explicit_editor_does_not_fall_back(self):
        with self.assertRaisesRegex(ValueError, "Explicit Unity editor"):
            truevr.resolve_editor("6000.3.5f2", str(self.root / "missing.exe"), environment={})

    def test_stale_environment_does_not_silently_fall_back(self):
        with self.assertRaises(ValueError):
            truevr.resolve_editor("6000.3.5f2", environment={"UNITY_EDITOR": str(self.root / "missing.exe")})

    def test_wrong_version_rejected(self):
        other = self.make_editor("6000.9.1f1")
        with self.assertRaisesRegex(ValueError, "no automatic project upgrade"):
            truevr.resolve_editor("6000.3.5f2", str(other), environment={})

    def test_missing_root_rejected(self):
        with self.assertRaisesRegex(ValueError, "no version substitution"):
            truevr.resolve_editor("6000.3.5f2", roots=[self.root / "absent"], environment={})

    def test_invalid_explicit_project_does_not_fall_back(self):
        with patch.object(truevr, "HERE", self.project):
            project, checked = truevr.locate(str(self.root / "absent"))
        self.assertIsNone(project)
        self.assertEqual(len(checked), 1)

    def test_sibling_project_discovery(self):
        self.project.rename(self.root / truevr.NAME)
        with patch.object(truevr, "HERE", self.root / "launcher"):
            project, _ = truevr.locate()
        self.assertEqual(project, self.root / truevr.NAME)

    def test_missing_version_rejected(self):
        (self.project / "ProjectSettings/ProjectVersion.txt").unlink()
        with self.assertRaisesRegex(ValueError, "compatibility is unknown"):
            truevr.inspect(self.project)

    def test_invalid_version_rejected(self):
        (self.project / "ProjectSettings/ProjectVersion.txt").write_text("m_EditorVersion: latest\n")
        with self.assertRaisesRegex(ValueError, "invalid"):
            truevr.inspect(self.project)

    def test_missing_reconstruction_script_rejected(self):
        (self.project / "Assets/TrueVR/Scripts/StereoDepthReconstructor.cs").unlink()
        with self.assertRaisesRegex(ValueError, "Required TrueVR files missing"):
            truevr.inspect(self.project)

    def test_inspect_cli_is_no_launch_and_reports_missing_scene(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = truevr.main(["--project", str(self.project), "--inspect"])
        result = json.loads(output.getvalue())
        self.assertEqual(code, 0)
        self.assertFalse(result["build_ready"])
        self.assertFalse(result["editor_started"])
        self.spawn.assert_not_called()
        self.run.assert_not_called()

    def test_empty_build_refused_before_execution(self):
        with contextlib.redirect_stdout(io.StringIO()):
            code = truevr.main(["--project", str(self.project), "--build-windows"])
        self.assertEqual(code, 4)
        self.run.assert_not_called()

    def test_missing_enabled_scene_refused(self):
        (self.project / "ProjectSettings/EditorBuildSettings.asset").write_text("m_Scenes:\n- enabled: 1\n  path: Assets/Missing.unity\n")
        self.assertFalse(truevr.inspect(self.project)["build_ready"])

    def test_conflicting_actions_refused(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            truevr.main(["--inspect", "--open"])
        self.assertEqual(error.exception.code, 2)
        self.spawn.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
