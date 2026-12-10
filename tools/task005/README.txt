TRUEVR EDITOR DISCOVERY REPAIR - 9 December 2026

The actual recovered project has a repaired, verified source copy at:
  F:\TrueVR-Task005-20261209

The original D:\Shaderglass shaders\TrueVR_Fixed_SelfContained is unchanged.
Only truevr.py and Start_TrueVR.bat differ in the F: copy. The original D: batch
file already set the correct Unity path; the Python discovery itself lacked
the custom installation-root lookup.

Check without opening Unity (normal batch entry point, tested):
  F:\TrueVR-Task005-20261209\Start_TrueVR.bat --inspect

This resolves the existing Unity6000.3.5f2 and reports project/scene readiness.
It does not start the editor, compile, build, contact a network or touch a device.
The actual project has zero scene assets and zero enabled build scenes. Its
reconstruction runtime and headset behavior are not ready/verified by this fix.

Supported discovery:
1. --unity full-path, or the existing UNITY_EDITOR environment variable.
2. Exact project version under bounded Unity installation roots on C,D,E,F.
3. Additional root via --unity-root, repeatable, for other install locations.

An editor must be Unity.exe in a version/Editor directory matching the project's
ProjectSettings/ProjectVersion.txt. A stale override or mismatched version is
reported instead of silently choosing another project/editor. These are path
and version-layout checks, not a general authenticity guarantee. The actual
selected Unity executable was independently signature-checked in this batch.

Opening the editor is separate from the no-launch check:
  Start_TrueVR.bat --open
Double-clicking the batch file opens the project editor as the original did.
This action was NOT tested in this batch and does not run a configured scene.
Windows/Quest build flags remain supported, but refuse before execution if no
complete enabled scene exists. No replacement scene was manufactured.

Portable source in this folder:
  truevr.py, Start_TrueVR.bat, test_truevr.py
Use the two launcher files beside an existing project named
TrueVR_Reconstruction_Unity6_PC_Quest, or pass --project explicitly.
The project source itself is retained locally, not embedded in this bridge.

Regression tests (disposable fixtures; no editor executed):
  python -B -m unittest -v test_truevr
Run from this tools/task005 directory. The actual batch test used the machine's
existing Python. No Python installation or global environment change was made.

Rollback of the F: repair:
Original truevr.py and Start_TrueVR.bat are preserved in the private backup:
  F:\logic-theorist\maintenance\muse-review-20261209\private-task005-source-backup
Copy just those two backed-up files back to F:\TrueVR-Task005-20261209 if reverting.
The backup's copy-manifest.json records original hashes. Do not change the
original D: project or ZIP, and do not delete project scenes or later user work.

Next work needs the intended reconstruction scene, a verified editor/build run,
and an observable Quest session. Path-resolution success is not headset success.

Existing setup route found (not executed):
The sibling D:\Shaderglass shaders\TrueVR_Reconstruction_Unity6_PC_Quest has
README_TRUEVR.txt and TrueVR/Create Reconstruction Rig editor menu. It needs
XR Origin, camera, media/depth inputs and scene saving/build configuration. Its
original component/version layout differs from the fixed copy; reconcile that
source before reusing the helper. It is not a ready-to-play saved scene.
