# TASK-005 result - original project recovered; editor discovery repaired on F:

- Builder: Codex in VS Code
- Date: 2026-12-09, America/Anchorage
- Branch: `task/005-truevr-unity-launcher`
- Review: https://github.com/tj44456/muse-codex-bridge/pull/3
- Status: **partial / blocked on the missing runtime scene and headset test**

## Intent as understood

Repair the existing TrueVR launcher's editor discovery without replacing working ShaderGlass or altering the original project on D:. Verify the real launcher's file-resolution behavior and distinguish that result from running a reconstruction scene or testing a Quest headset.

## What was done

The owner's clarification prompted a targeted local history search. Six segments of the relevant Codex Half-SBS thread contained no original TrueVR reference. The original local November 11 ChatGPT export identified the actual folder, which was then verified on disk: `D:\Shaderglass shaders\TrueVR_Fixed_SelfContained`. Its `truevr.py`, `Start_TrueVR.bat` and Unity project exist. Only relevant path references were used; no historical command was executed and no raw conversation was published. The earlier missing-target report is retained as [superseded evidence](../archive/2026-12-09/task005-repair/superseded-initial-result.md), not the current blocker.

The current D: batch file already supplies the correct Unity path. The Python launcher independently searches only the standard C: Hub directory unless `UNITY_EDITOR` is set. With that variable unset, its actual `unity()` function returned no editor. This reproduces the Python discovery gap, not a claim that the already-correct batch override currently fails.

Copied 59 launcher/project source and configuration files to `F:\TrueVR-Task005-20261209`, and made a separate verified backup under this batch's private maintenance folder. Excluded generated Library, Logs, Temp and UserSettings plus the old shortcut targeting D:. Verified both copies against the originals before changing anything. Repaired only the F: copy's `truevr.py` and `Start_TrueVR.bat`. All 59 original files and backup files still match their initial hashes. No D: writes, ShaderGlass changes, driver/system changes, installations or Unity/editor/headset launches occurred.

## Repair and evidence

The repaired discovery accepts `--unity` or `UNITY_EDITOR`, then searches a bounded set of installation roots on C:, D:, E: and F:, with repeatable `--unity-root` for other locations. It selects the exact version in `ProjectSettings/ProjectVersion.txt`, rejecting stale explicit paths and version substitutions. A bad explicit project path no longer silently selects another project. Conflicting actions are rejected. Empty/missing enabled scenes are refused before a build starts. These checks validate file layout and version-directory naming; they are not a general executable-authenticity guarantee. The actual selected editor's valid Unity signature was checked separately.

`--inspect` exercises the normal discovery path without launching Unity or building. The F: `Start_TrueVR.bat --inspect` command completed with exit 0 and selected the existing `D:\Unity Installs\6000.3.5f2\Editor\Unity.exe`. Inspection correctly reported zero scene assets, zero enabled scenes and `build_ready=false`. The batch file's default double-click action still opens the project editor; it does not claim that a playable scene is configured. No default editor launch was used in this batch.

- [Normal batch entry-point receipt](../archive/2026-12-09/task005-repair/normal-entrypoint-inspection.json).
- [Sixteen passing disposable regression checks](../archive/2026-12-09/task005-repair/regression-checks.json), with subprocess launches mocked to fail. Includes fallback/version choice, overrides, stale/missing paths, malformed/missing version metadata, missing scripts/scenes, and conflicting actions. These are discovery/refusal checks, not graphics tests.
- [59-file preservation and copy hashes](../archive/2026-12-09/task005-repair/source-preservation.json).
- [Local source provenance and current-versus-historical distinction](../archive/2026-12-09/task005-repair/source-discovery.json).
- [Portable repaired launcher, tests and guide](../tools/task005/README.txt).
- [Earlier signed-editor and device observations](../archive/2026-12-09/task005-prerequisites.json), retained as timestamped history. Its missing-source field was superseded by the later recovery above.

## Acceptance tests

- [x] **1 - robust editor resolution:** passed in the repaired F: copy. The actual normal batch entry point resolves Unity 6000.3.5f2; the 16 isolated checks cover fallback and rejected cases. The original D: entry point is preserved and is not silently redirected.
- [ ] **2 - reconstruction layer launches:** untested and blocked. The recovered project has no `.unity` scene assets and `EditorBuildSettings.m_Scenes` is empty. Its build methods already require an enabled scene. A successful path check or an empty editor window would not establish a running reconstruction layer. No scene was invented to pass this criterion.
- [ ] **3 - Quest per-eye rendering, tracking and clean exit:** each untested. The earlier read-only existing ADB-server query returned zero devices; present-device inspection exposed only Oculus Virtual Audio. That does not rule out every wireless PCVR route. There is also no configured reconstruction scene to exercise.
- [x] **4 - before/after and preservation:** documented with original and repaired hashes, evidence, source, rollback instructions and explicit runtime limits.

## Failures and blockers

The original target is now located; that initial blocker is resolved. The remaining runtime blocker is the missing configured reconstruction scene, followed by an available observable Quest session. The fixed copy consists of reconstruction/focus/mirror components and build helpers; editor discovery alone does not connect them into a working XR application. A sibling original project DOES include a supported `TrueVR/Create Reconstruction Rig` menu and setup README. Its helper creates objects in the current scene, but does not create XR Origin, assign media/depth, invoke reconstruction or save/enable a scene. It depends on original component definitions absent from the simplified fixed copy and declares Unity6000.0.0f1. It is therefore a relevant existing setup route, not an already complete scene or a drop-in bootstrap for the repaired copy. See [read-only setup-route evidence](../archive/2026-12-09/task005-repair/existing-setup-route.json). No Unity license, compile, graphics, per-eye rendering, tracking or exit result was measured in this update. The original source and historical ZIP remain unchanged on D:.

## Next actions proposed

Maren: review the scoped path repair and use the identified original rig-builder/README when assigning reconstruction-scene setup or locating an existing completed scene. Reconcile its component/version differences before combining projects. Preserve acceptance tests 2 and 3. Test any eventual scene through the real launcher and available Quest connection; do not treat the passing inspection as headset success. No Unity download or driver installation is justified by current evidence.
