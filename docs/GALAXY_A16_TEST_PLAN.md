# Physical-device acceptance plan

Target: Samsung Galaxy A16, actual RAM/storage variant recorded, ARM64 ABI, Android version and System WebView version recorded. This checklist is **unexecuted** until a real APK is compiled and tested. Use airplane mode (Wi-Fi off) after installation.

| ID | Test | Acceptance |
|---|---|---|
| A01 | Cold launch | Python loads, native libraries resolve, UI shows Ready within a reasonable measured time, no external network |
| A02 | Import through Files | Valid GLB selected with SAF, source bytes unchanged, invalid file rejected |
| A03 | Preview | Orbit, pinch zoom, pan; top/side/front views; fullscreen and back navigation |
| A04 | Camo gallery | 68 patterns searchable; signature list contains 50; 78 palettes; 15 catalog finishes plus legacy options |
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

## v0.5.0 Special Effects acceptance cases (physical device pending)

| ID | Test | Acceptance |
|---|---|---|
| A45 | Catalog | All 30 presets, five categories, search, favorites, custom/recent profiles persist offline |
| A46 | Sample | 128/384px sphere/cylinder/panel, six lights, overlay, animated emission crossfade; reduced motion/battery mode |
| A47 | Draft | 512px effect preview leaves committed layers unchanged, original comparison, reject final download of draft |
| A48 | Layers | Add, edit, duplicate, opacity, reorder, hide and undo; restart and verify committed recovery |
| A49 | Premium | Mirror Gold/Silver/Black Chrome and Oil Slick; inspect metallic/roughness and optional glTF extensions in capable viewer |
| A50 | Emission | Verify selective emissive PNG has black non-glowing pixels, GLB references valid; native save/share |
| A51 | Assets | Dark reflection, showroom, collector card, ZIP with emissive map and metadata; preserve original and excluded meshes |
| A52 | Stress | Repeat 512/1024px bakes, measure elapsed/RSS, cancellation latency, cache hits and temperature; 2048 only if offered |
| A53 | Interchange | Save new v2 project and rebake in patched desktop v1.0.0; use baked GLB for older engines |

Record actual peak process RSS and WebView memory, not just raw texture bytes. No device run is claimed here.

## v0.6.0 Rendering Studio (unexecuted on device)

| ID | Test | Acceptance |
|---|---|---|
| R01 | Settings migration | Open existing v0.5.0 project and settings. Prior toolbar, FPS and layer stack retained; new rendering defaults present. |
| R02 | Metallic reflections | Bake Mirror Gold, Mirror Silver and a matte comparator. Orbit, rotate environment and compare roughness response. |
| R03 | HDR bloom | Bake Neon Circuit. Enable bloom and compare threshold/strength; diagnostics indicates HDR path or direct fallback without crash. |
| R04 | Preview animation | Enable pulse on emissive aircraft; check non-emissive model remains idle, minimize app and enable reduced motion; no persistent drawing while hidden. |
| R05 | Memory and thermal | Repeat orbit and 10 toggles/resizes (portrait/landscape), record frame time / Android memory / temperature. Enable low memory and battery modes; bloom/pulse disabled, viewport cap applied. |
| R06 | Photo controls | Generate legacy and studio lighting photos, with/without glow; transparent alpha retained; save and reload profile. |
| R07 | Source/export | Compare SHA-256 of source and baked GLB before/after toggling viewport settings. No layer modifications or project-format changes. |
| R08 | Context restoration | Rotate, background/reopen, test WebView loss recovery if reproducible. Verify source and committed project available and no crash. |


## v0.7.0 Advanced Skin Workshop test additions (unexecuted physical device)

- Test each of the ten relief types in Lite (512px), then Balanced (1024px); observe color and normal response under Studio and Inspection environments. Record time, free RAM, GPU draw time and thermal/battery state. Verify original checksum and excluded meshes with a desktop validator.
- Import emissive, metallic, roughness and normal PNG/JPEG/WebP files and exercise invalid/oversize rejection. Draw, erase, invert and threshold a UV illumination mask. Verify no glow outside the mask and source remains intact.
- Combine three effects; compare weights 0, .5 and 1. Save/reopen a combination, add draft, cancel, and confirm committed project unchanged until Add layer. Check undo/redo and reopen app.
- Save each rarity, filter a named collection, export JSON through Android SAF, delete/reimport it and check thumbnail/metadata. Import a collection with the same skin name and verify intended replacement. Open a collection-style card from Photography Studio and export its asset ZIP.
- Run all five animation modes with speed .1/1/3, direction -90/0/90 and intensity 0/.5/1. Turn Android system power saver on/off and switch app battery/low-memory modes. Background and resume app; verify animation and bloom suspend and resume as appropriate. Watch frame pacing and memory. No target FPS guarantee.
- Test the Android document picker and file share/save flow with `.rebel-skins.json`. Verify Android installation and project compatibility before uninstalling older version.

## v0.8.0 automotive paint validation (physical device pending)

- Back up a `.livery`, collector JSON and paint formula JSON before installing. Verify version 0.8.0 and offline startup. Start Balanced, 30 FPS, 75% render scale, low-memory enabled. Record Android/WebView versions, free RAM and storage, process RSS via `adb shell dumpsys meminfo com.rebel.livery.mobile` (if adb available), preview latency, bake time and any Android low-memory restart.
- Open Automotive Paint Studio. Browse all ten families, search, choose favorites, save and reload a custom formula. Export with native document picker and reimport. Reopen the app and verify persisted formulas. Check paint sample preview cancellation during rapid slider changes.
- Bake Racing Red, Candy Apple Red, Diamond White, Venom Shift, Disco Silver, Liquid Gold and Matte Graphite at 512/1024. Verify source checksum and excluded surfaces. Export base color, metallic, roughness and orange-peel normal maps. Compare on compatible external GLB renderer. Try 2048 only if device/profile budget permits; verify controlled refusal if over budget.
- Test all twelve graphics on uniquely unwrapped model, confirm axes; expect overlapping UV rejection on original F-22. Validate material map differences between graphics and main paint. Cancel spatial bake and verify no committed source modification.
- Disable low-memory for Showcase if RAM permits. Orbit chameleon and flake coatings under Automotive showroom and Classic garage. Inspect shift and sparkle, enable system power saver and confirm sparkle stops. Verify prior emissive animation, bloom, context recovery and existing controls. Measure frame responsiveness; do not infer real A16 performance from host tests.
- Generate photography and car-show card, asset ZIP, and restore a saved automotive project. Verify native save/share, app lifecycle, network offline. Record expected vs actual results; this plan has not been executed on a physical A16.

## v0.9.0 Hybrid Livery checks
- Open Automotive Paint Studio, expand Hybrid Livery Workshop, load Metallic Woodland; confirm 128px and 384px samples update.
- Change palette, custom HEX colors, pattern scale, coating and relief; save formula, restart and reload. Export/import formula package.
- With Lite/Balanced, draft Candy Carbon and Neon Digital; verify original compare and no committed changes. Add layer, export GLB and inspect its base, MR, normal and emissive maps.
- Test cancel during accent and relief generation; ensure prior final export remains. Confirm hybrid >1024px rejects with actionable error.
- Verify protected components, undo/redo, existing non-hybrid projects and native transfers. Inspect GPU sparkle and pigment shift with power saving enabled/disabled.
- Record actual peak memory, bake time, frame pacing and thermal behavior on device; host benchmarks are not phone measurements.
