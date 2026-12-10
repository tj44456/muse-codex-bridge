# TASK-008 result - Ty Windows and Quest playback observation and permission repair

- Builder: Codex
- Date: 2026-12-09 (America/Anchorage)
- Branch: `task/008-ty-protected-playback`
- Review: prepared for Maren; no actual Maren review received for this batch.

## Intent as understood
Ty directly requested implementation of supported protected SDR/HDR improvements for Windows Ty and Ty Quest after the service comparisons in TASK-002. Preserve working features and sign-ins, use measured evidence, and do not reboot Windows. This owner assignment authorizes implementation; TASK-002's earlier read-only evidence is retained unchanged.

## What was done
Windows Ty 2.23 adds Watch playback and Stop watch: up to 120 seconds, 8 video slots and 128 retained events, numeric observations and a native schema validator. It preserves partial evidence and refuses stale-document samples. Conflicting diagnostic work is gated. The original short checks, native media paths, resource controls, shared-media controls, password code and narrow Widevine repair remain.

Installed and reopened only the Ty app using its existing per-user installer. All 44 payload files match the release receipt/MSIX; Status Ok. Default-browser settings stayed unchanged; the previous version and verified backup remain. No Windows reboot/update, framework installation, driver/codec/CDM replacement or paid request occurred. The browser profile was retained; actual service sign-in is not independently certified by that check.

Quest Ty 1.2 / code 3 adds the same bounded observer, a manual ad-to-main marker, safe copied reports and clearer decoder capabilities. Protected-media decisions now bind to the requesting WebView, navigation, top HTTPS origin and requesting origin; canceled/stale/duplicate decisions cannot grant. Existing first-party grants remain; cross-origin grants require explicit consent for the pair. Navigation cleanup no longer targets a replacement document. Keystore, password, local-media and VR source files were preserved.

Quest APK uses the existing signing certificate; no headset was installed or changed. The SDK's device-list command unexpectedly restarted a preexisting host ADB server because client 41 differed from server 40; it listed no devices. This was not an OS reboot, and no further ADB operation followed.

## Evidence
Evidence and applicable source patches are under `archive/2026-12-09/task008/`.

| Check | Actual outcome |
|---|---|
| Windows guarded build | 24 C++ regression executables and 20 shared-watch JS checks passed; power requests released |
| Isolated Edge owned SDR video | 11 checks passed, including advancing time and decoded frames during passive observation |
| Installed native watch entry point | 8 checks passed on actual 2.23 executable, including exact synthetic events, bounded finish and stale-page rejection |
| Retained installed browser tools | 13 checks passed; owned-origin cache isolation, retained markers, navigation and PDF header |
| Retained JS suites | 5 suites passed |
| Portable Windows copy |ZIP extracted to another F: folder; installer ValidateOnly passed |
| Evidence guards |Existing report refused without activation; Python -O verification refused |
| Quest host checks | 272 Java, 20 shared JS and 56 synthetic password-form checks passed |
| Quest package |Signature continuity, manifest/permissions, CRC, 18 frozen inputs and 411 DEX class references checked |
| Source handoff |Windows 15-file and Quest 15-file patch application round trips passed |
| Live Hulu/Prime and physical HDR |Not established by this batch |

The first Windows candidate was rejected by the unchanged source-consistency fence after a harness correction during compilation. A full fresh build passed before installation. Review fixed two potential fixture false positives and the Quest navigation-cleanup issue. Rejected/interim builds were not installed.

## Acceptance tests
- [x] Bounded passive watch, explicit controls, native validation, lifecycle and privacy tests.
- [x] Windows installed collector and isolated actual SDR decode exercised.
- [x] Quest stale/canceled/cross-context permission decisions rejected in host tests; compiled APK.
- [x] Package/signing identities and existing features preserved; versioned releases, backups and guides delivered locally.
- [x] Commercial/device/HDR unknowns remain explicitly separate from diagnostic/capability success.
- [ ] Same included Hulu/Prime movie successfully plays in updated Ty: still requires owner/service observation.
- [ ] Headset runtime and physical HDR: no Quest connected; not tested.

## Failures and blockers
No source evidence establishes Hulu's P-DEV313 root cause or a general codec/CDM fix. The owner reported the same movie works in regular Edge; this is useful comparison evidence, not a measured repair in Ty. The new watch increases observation coverage only. No arbitrary protection bypass or universal-service guarantee was introduced. The exact final Windows/Quest artifact hashes are in delivery.json.

## Next actions proposed
Use Watch playback before Hulu's ad-to-movie transition, stop after the outcome, and review the saved bounded report. Test the signed Quest APK in place when a headset is available; do not uninstall or clear its storage. Maren should review the actual source patches and evidence, then record a real review or a focused follow-up task. No review or achieved-goal record is fabricated here.
