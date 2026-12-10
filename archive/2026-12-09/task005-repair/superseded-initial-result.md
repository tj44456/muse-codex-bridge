# TASK-005 result — Unity exists; original TrueVR launcher not located

- Builder: Codex in VS Code
- Date: 2026-12-09, America/Anchorage
- Branch: `task/005-truevr-unity-launcher`
- Task baseline: `b575fb392f06e6038d59e84553d4b5a257ac1f81`
- Status: **blocked; no launcher repair or headset success claimed**

## Intent as understood

Locate the existing Half-SBS/TrueVR Unity reconstruction project, repair its editor-discovery logic reversibly, demonstrate a real launch, and test per-eye rendering, tracking and exit on the Quest 3S. Preserve the working ShaderGlass path and distinguish a desktop/editor observation from a headset test.

## What was done

Read the assigned task, README, AGENTS and protocol. Inspected the stated Unity executable, relevant local source references, candidate launcher/project filenames and three Half-SBS archives without extracting or executing them. Checked the existing Android Debug Bridge (ADB) server and present Windows device names without starting a headset session or changing drivers. No original project, launcher, shader, configuration or installed application was changed. No backup was necessary because no existing file was edited. Only this task report, its Questions/status and sanitized inspection evidence were added to the bridge worktree.

## Evidence

See [sanitized prerequisite inspection](../archive/2026-12-09/task005-prerequisites.json).

- **Verified:** `D:\Unity Installs\6000.3.5f2\Editor\Unity.exe` exists, is 282,536 bytes, reports `6000.3.5f2_3fa8bc678cb0`, and has a valid Unity Technologies signature. SHA-256: `733625cbef3e3b0704a9095c912081d1bb5131ea9f9de7e672cac78f06dc54e7`. Presence and signature do not prove that the editor can launch or its license is ready.
- **Verified:** `D:\Unity Projects` is empty, including hidden entries, at inspection time.
- **Not located:** the specific TrueVR reconstruction launcher/project in the targeted source search. Inspected the current user's Documents/Downloads, F: filename matches, the relevant D: Unity/VR/Half-SBS folders, desktop/recent-shortcut candidates and the prior scope references. Some unrelated Codex dependency directories denied listing, and an exploratory broad D: search was stopped after yielding only an unrelated skin-shader Unity project. This is a bounded search, not a claim that no copy exists anywhere.
- **Verified distinction:** the nearby `StereoDesktopBridge` documentation describes a Half-SBS capture/output bridge and existing ShaderGlass presets; it does not identify the requested Unity reconstruction layer. The three inspected Half-SBS ZIPs contain shader presets, shaders and text guides, with no Unity project version file or TrueVR launcher match. They were preserved unchanged.
- **Verified:** the existing ADB server on localhost accepted the read-only `host:devices-l` request and returned zero connected devices. Device identifiers were not published. A direct attempt to use the already-running Camo-packaged ADB client was denied by Windows; querying that same server directly resolved the inspection without installing another client or restarting the server.
- **Verified but narrow:** present-device enumeration matched only the Oculus Virtual Audio Device, not a Quest headset. These observations do not prove that a headset is absent from the room or rule out every possible wireless PCVR path.

## Acceptance tests

- [ ] **1 — robust launcher resolution:** blocked. The stated editor is present, but the original launcher's path and source are missing. No substitute launcher was created or represented as a repair.
- [ ] **2 — reconstruction layer launches:** blocked by the missing original project/launcher. Unity was not launched independently; an empty editor launch would not demonstrate this layer.
- [ ] **3 — Quest 3S per-eye rendering, tracking and clean exit:** each **untested**. No Quest is exposed through the inspected ADB path; no reconstruction application is available to exercise. A desktop preview is not substituted for a headset test.
- [x] **4 — changes and before/after evidence reported:** the report distinguishes verified editor presence, the missing-target blocker and untested runtime behavior. No working project/settings were altered.

## Failures and blockers

The historical September launcher error has not been reproduced against its original file because that file and its Unity project were not located. The existing Unity executable being present does not reveal which discovery rule failed. **The next required input is the current original launcher/project folder or its original archive and intended entry point.** Maren can identify it from the source task history; it must not be replaced by a newly invented project.

After the actual project is found, headset acceptance additionally needs an available authorized Quest connection and an observable session. This inspection did not repair D:, change system settings, launch a disruptive desktop/editor, or touch ShaderGlass.

## Next actions proposed

Maren: supply or identify the original TrueVR launcher/project path or archive, preserving the existing task criteria. Codex can then inspect the real discovery code, back it up, implement an explicit-path plus bounded-discovery repair, and test the actual launch before attempting headset checks. No Unity download, codec purchase or driver installation is justified by the current evidence.
