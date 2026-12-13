# v0.3.0 — Advanced Livery Designer: verification report

## Completed host validation

Command: `F22_TEST_GLB=/mnt/data/f-22_raptor_-_fighter_jet_-_free.glb DESKTOP_V100_ZIP=/mnt/data/Rebel_Livery_Studio_v1.0.0.zip REBEL_NUMPY_ONLY=1 python -m pytest -q`

Result: **268 passed in 50.90 seconds, exit 0** on host Python 3.13. Inherited 256 cases plus 12 new cases. Optional real-model and desktop-source tests were enabled. The CI runner does not receive those two external test assets by default; corresponding tests skip when they are absent. No third-party aircraft GLB is bundled.

- All 39 marking previews served as PNGs; six weather presets enumerated.
- Artwork deduplication, favorites, package persistence, invalid PNG rejection and embedded decal survival after library deletion.
- Source-space decal ray hits and protected target rejection; safe mirror acceptance/rejection; transform and weather layer updates; undo/redo and recovery.
- Independent wear affects accumulated paint; deterministic weather effects preserve alpha; original source and separately modeled protected radome remain unchanged.
- Actual F-22: 1024px solid base, low-visibility Compass shield at upper-left-wing anchor, fade/grime/stain overlay; final GLB passed structural source validation and reported nonzero decal-painted texels; all meshes except selected airframe remained unchanged. Model is an existing user-supplied test asset; no physical-device or screenshot claim.
- Final project thumbnail generated from current completed export; version 2 project serialization/reimport preserved source hash and layers.
- Exact desktop v1.0.0 source compatibility patch installed in disposable copy with checksum checks and backups. Synthetic project with marking and independent wear baked using desktop SciPy engine; geometry and final texture pixels matched mobile fallback on that fixture. Does not guarantee exact matching for every UV atlas.
- Tiled decal projection checkpoint callbacks and cancellation test, stack artwork memory guard.
- JavaScript module syntax checks passed. Separate Node scheduler check passed: redraw requests coalesced and detached viewer not drawn. This is not a live WebGL test.

## Remaining verification

- Real Chromium smoke attempted; failed at initial localhost navigation `net::ERR_BLOCKED_BY_ADMINISTRATOR`. The browser did not execute the UI workflow. No bypass attempted.
- Android SDK unavailable; Kotlin compilation, ARM64 APK build and Android instrumentation not executed for v0.3.0. Updated instrumentation asserts library counts, authenticated marking PNG and WebView controls; GitHub Actions workflow retains the user's successful SDK path fix.
- Device RAM/thermal behavior, manual touchscreen placement, native PNG picker, dialogs, view orientation, exact mirrored positioning and project update signing need Galaxy A16 tests. No actual measured FPS, cancellation latency or peak memory claimed.
- Texture-space weather, panel edge emphasis, and projected decals are approximate. Shared UVs, asymmetric airframes, reversed normals, multi-instance meshes and combined geometry can limit appearance; review baked draft. Protection is by selected mesh/material pairs and heuristic categories, not semantic segmentation.
- Old desktop/mobile engines do not correctly rebake the new `wearOnly` extension. Optional exact desktop source patch provided. Legacy projects without new fields remain supported within mobile limits. No full desktop UI runtime or external glTF conformance validation.
- Package creation/persistence is tested, actual batch package application through the GUI remains unverified. Thumbnail generation is synchronous, may add latency; final GLB remains available if thumbnail fails.
