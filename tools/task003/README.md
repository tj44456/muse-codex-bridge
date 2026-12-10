# Receiver verification harness

`verify_receiver.py` uses the existing four installed executables in **new disposable data homes**. It does not control production. It reuses the installed packages and source SDK/relay; no package is downloaded. It creates one disposable credential, revokes it, stops its workers and retains fixtures for inspection.

Supply a private JSON path file containing objects named `bridge`, `coder`, `observer`, and `software_input`, each with `exe` set to the verified existing executable path. Keep this file, all fixture directories and credentials out of Git.

```powershell
python verify_receiver.py --paths <PRIVATE-PATHS-JSON> --source-root <EXISTING-RECEIVER-SOURCE-ROOT> --fixture-parent <EMPTY-FIXTURE-PARENT> --report <REPORT-JSON>
```

The source root must contain the existing `receiver-software-input` folder. The test does not install or trust an unspecified replacement executable. Independently verify the paths and hashes before using it. The test parent must exist; each run creates a uniquely named child and does not remove old fixtures.

The harness exclusively creates the requested report before inspecting installation paths or starting a fixture. An existing report is refused and preserved. Each run also writes a uniquely named private fixture pointer beside the private path file, using exclusive creation; older pointers remain unchanged. `test_reuse_guard.py` tests the existing-report refusal with a disposable sentinel and zero receiver launches.

The known program only writes fixed bytes through Coder's existing virtual file interface. The observation fixture contains command-like text that must be refused. The uncertain fixture injects a lost response in the **source relay only after real admission**; it does not resend the request. It resolves the result by inspecting the installed controllers and expected output, leaving the original uncertain receipt unchanged. Inspect any timeout or failure before running again; do not use a second run to erase or replay uncertain work.

The recorded `submitting` value in the first output snapshot was an intermediate relay state, subsequently read back as `submitted` without a resend. See `final-fixture-inspection.json`. All evidence states retain their original timestamps.

The maintenance source snapshots under the archive describe the specific authorized Bridge-only repair already performed. They depend on the private local inventory and are supplied for review, not as an unattended installer or generic restart instruction.

The eleven installed-binary checks used the exact pre-guard source snapshot `audit-source/verify_receiver-before-reuse-guard.py.txt`. The later reuse guards were checked separately without rerunning live fixtures; see `reuse-guard-test.json`.
