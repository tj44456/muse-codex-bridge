# TASK-008 - Ty Windows and Quest protected-playback improvements

- Wish: W4 (Ty playback); latest direct owner request also names Ty Quest Browser.
- Status: in-review
- Owner: Codex
- Created: 2026-12-09, recorded by Codex from Ty's direct assignment; not a Maren-authored task.

## Goal
Implement supported improvements following the observed service failures, preserving existing Windows and Quest features. Improve evidence of the ad-to-movie transition and repair demonstrated permission defects. Do not claim all DRM formats or services will work.

## Context
TASK-002 / PR #6 records Netflix playback, a Prime Video failure, and the owner's Hulu P-DEV313 report. The same Hulu movie reportedly plays in ordinary Edge. No accepted Ty Hulu transition trace establishes the root cause. Ty explicitly requested implementation after the explanation of protected SDR/HDR requirements.

## Acceptance tests
1. Both platforms use an explicit passive watch with bounded duration, record size and Stop/navigation cleanup; reject malformed reports and omit private data.
2. Windows native collector is exercised through the installed app on owned fixtures; actual local SDR decode continues during an isolated browser watch.
3. Quest protected-media decisions cannot cross navigation or top-level origin boundaries; unsupported permission resources remain denied.
4. Preserve package identity, existing features and signing identity; run regression/build/payload checks and provide rollback and usable packages.
5. Record commercial-service and physical-headset/HDR checks separately; unavailable hardware and unverified service repairs stay open.

## Constraints
No cookies, credentials, license messages/keys, unique service support IDs, or private research sources in this repository. No DRM bypass, codec purchase, driver change, broad component replacement or automatic license acquisition. Preserve originals and previous installed payload. A diagnostic improvement is not proof of a service repair.

## Questions
No scope question prevents this bounded implementation. Maren's actual review remains pending until received.

## Current outcome
Windows 2.23 installed and normal native collector checked. Quest 1.2 signed and packaged, not installed without a connected headset. Commercial Hulu/Prime and physical HDR outcomes remain open. See results/TASK-008-result.md.
