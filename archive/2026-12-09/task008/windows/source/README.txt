TASK-008 Windows source review bundle

This is source evidence, not an installer or a standalone complete project.
The patch contains six existing-file changes and nine new files. Apply it to
the preserved 2.22.0 source baseline before building with the existing guarded
build flow. New files are also supplied verbatim for review.

The patch was checked and applied with git apply in a disposable, normalized
copy; all 15 resulting text files matched the current reviewed source. The
manifest records before/after SHA-256 values; its source paths are project
relative. Build receipt validation now includes the new packaged JavaScript,
fixture and JavaScript regression test. Existing permissions remain unchanged.

Review findings: no blocking defect found in this scoped static review. Watch
playback starts a passive watch; Stop watch ends it and retains observations.
Native formatting accepts only known scalar fields and fixed labels from the
untrusted page report. Raw page JSON, exception text and event payloads are not
saved. Native media diagnostics remain separately bounded and sanitized.

The observer is bounded to 120 seconds, eight lifetime video slots and 128
retained events. It records before the ad/movie transition if started early.
It cannot prove a license grant, intended-title playback or HDR at the display.
Events before discovery can be missed; inaccessible frames remain unknown.
Final snapshots retain last-observed state rather than querying a stopped or
unloading page. A page can falsify its own JavaScript observations.

Checks performed by the observer author: 20 pure DOM/timer regression tests
passed. A second agent independently reviewed privacy, bounds and teardown.
This source bundle does not claim build, installation, real service playback,
Quest hardware or physical HDR validation. Separate batch evidence reports
those results when actually observed.

Packaging update: release output prefers F: then Downloads, avoiding the drive
awaiting filesystem maintenance. Existing archives are preserved. The native
fixture activation harness uses a unique evidence directory and refuses to
overwrite an existing activation/report pair before activating the app.
