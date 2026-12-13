# Physical-device acceptance plan

Target: Samsung Galaxy A16, actual RAM/storage variant recorded, ARM64 ABI, Android version and System WebView version recorded. This checklist is **unexecuted** until a real APK is compiled and tested. Use airplane mode (Wi-Fi off) after installation.

| ID | Test | Acceptance |
|---|---|---|
| A01 | Cold launch | Python loads, native libraries resolve, UI shows Ready within a reasonable measured time, no external network |
| A02 | Import through Files | Valid GLB selected with SAF, source bytes unchanged, invalid file rejected |
| A03 | Preview | Orbit, pinch zoom, pan; top/side/front views; fullscreen and back navigation |
| A04 | Camo gallery | 52 patterns searchable; signature list contains 20; 50 palettes; 12 catalog finishes plus legacy options |
| A05 | Draft | Preview sphere/cylinder/panel under six lights; Cancel leaves committed aircraft unchanged |
| A06 | Multi-material | Explicitly select two material groups and verify separately modeled canopy, radome, gear remain unchanged |
| A07 | Bake | Balanced 1024px or Lite if memory-constrained; export GLB and inspect in desktop app; compare source SHA-256 |
| A08 | Cancel | Cancel running bake; no completed partial GLB; committed project remains recoverable |
| A09 | Persist | Force-stop after applying design; reopen and restore last committed project; rebake |
| A10 | Desktop interchange | Import v2 .livery with embedded source, verify checksum and layer data; export .livery and load in desktop |
| A11 | Save/share | Save GLB via SAF to Downloads; share via Android chooser; cancel both actions cleanly |
| A12 | Rotation | Portrait/landscape/tablet emulator layout; camera and dialogs usable, controls within viewport |
| A13 | Memory | Repeated 512px/1024px bakes and 2048px only if offered; record duration, peak RSS via `adb shell dumpsys meminfo com.rebel.livery.mobile`, UI responsiveness and battery/thermal behavior |
| A14 | Low memory | Confirm profile clamped, oversized source rejected, project revision still present after low-memory kill |
| A15 | Offline/privacy | No external navigation or remote fetch; unauthenticated loopback request returns 403 |
| A16 | Large model | Try progressively larger supported GLBs, stop on memory or stability warning; record exact model limits |
| A17 | 16 KiB pages | `adb shell getconf PAGE_SIZE`; if 16384, verify runtime import of NumPy/Pillow and inspect APK native alignment before declaring compatibility |

Record screenshots, device version, app logcat, job time and outcomes in a local test log. Do not mark the Android build production-ready until A01–A12 pass on the physical device.

## v0.2.0 additional acceptance cases (not yet executed on device)

| ID | Test | Acceptance |
|---|---|---|
| A18 | Appearance library | Save/favorite, restart, reopen and confirm values |
| A19 | Layer editing | Append, duplicate, reorder, hide, opacity, undo and redo; force-stop and recover latest stack |
| A20 | Draft isolation | Preview different appearance without committing; confirm final export uses saved layers; repeat draft and record cache hit |
| A21 | Renderer | Try 15/30/60 FPS caps, low-memory textures and render scales; record frame time and temperature, not just desired FPS |
| A22 | Layout | Collapse panel, change toolbar, fullscreen edit, rotate and verify recovery |
| A23 | Update installation | Verify existing project data on same-signature APK update; if signature mismatch, export data first |
| A24 | Context recovery | On compatible emulator use WEBGL_lose_context test and verify viewer reloads; check failure message if unsupported |

## v0.3.0 additional acceptance cases (physical device pending)

| ID | Test | Acceptance |
|---|---|---|
| A25 | Marking gallery | All 39 artwork names, national/faction/emblem/nose/stencil tabs, search, preview, custom text and low visibility |
| A26 | PNG import | Select valid transparent PNG through Android picker; reject JPEG, oversized and fully transparent PNG; reopen library offline |
| A27 | Manual placement | Tap visible eligible mesh, test canopy/radome/gear rejection and no-hit cancellation, rotate camera and retap |
| A28 | Mirrors | Symmetric model allows opposite verified hit; absent/protected opposite side rejects entire addition |
| A29 | Packages | Save and reapply named anchor package, reject invalid anchor without partial commit |
| A30 | Weather | Compare six presets, independent sliders, reorder and hide layer, verify preceding paint survives |
| A31 | Layer edits | Change decal scale/rotation/opacity and weather intensities, undo, force-stop, restore revision |
| A32 | Export | Bake 512px draft then 1024px final, verify actual markings, source checksum and protected meshes in desktop |
| A33 | Interchange | Round-trip imported PNG and new wear layer through patched desktop v1.0.0; check old project import |
| A34 | Performance | Repeat decal/wear exports; collect time, peak RSS and cancellation latency, verify no partial result |
| A35 | Thumbnails | Final bake creates correct revision thumbnail, older revisions and draft-only projects remain accessible |

Use Balanced 1024px, 30 FPS and 75% render scale initially. Use Lite 512px if memory warning, thermal throttling, renderer loss, or long delays occur. Do not assume 2048px is safe on every A16 variant. 

## v0.4.0 graphics acceptance cases (physical device pending)

| ID | Test | Acceptance |
|---|---|---|
| A36 | Photography | Use all 7 standard cameras and custom angles, compare transparent alpha, scene backgrounds, lighting and composition. |
| A37 | Photo profiles | Save a profile, restart, reload, verify parameters. Import/choose/delete a custom photo backdrop. |
| A38 | Material layer | Select airframe, inspect protected canopy, edit base color/roughness/metallic; import normal map and adjust strength. Inspect baked GLB in PBR viewer and compare protected geometry. |
| A39 | Texture exports | Save original and modified maps, compare channels and factors with package manifest. |
| A40 | Asset wizard | Generate and save card, portrait, blueprint, contact sheet and ZIP. Open ZIP, validate manifest and GLB. |
| A41 | Cancellation | Cancel CPU render and ZIP job; verify no partial output, reopen committed project. |
| A42 | Performance | Record elapsed time and peak RSS for 384/512/1024 photo and 3-view package, repeated cache hit, material bake. Test 2048 only when offered. |
| A43 | Update | Same signature upgrade preserves older project and markings; verify new project opens in patched desktop. |
| A44 | Native transfers | PNG and ZIP save/share, cancel picker, reopen exported files, rotate during idle and completed jobs. |

Suggested measurements: device model/RAM, Android/WebView versions, input GLB bytes, triangle count, profile, elapsed seconds, before/after RSS (`adb shell dumpsys meminfo com.rebel.livery.mobile`), peak observed RAM, temperature, cancellation latency, success/failure. Test with airplane mode. Host measurements are not a substitute for these physical-device tests.
