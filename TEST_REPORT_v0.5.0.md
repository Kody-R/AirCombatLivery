# Mobile v0.5.0 validation — Special Effects Studio

## Verified host results
- Final complete Python regression run reported **309 passed in 211.54 seconds** (302 inherited, 7 new). Host CPython 3.13.5 with NumPy fallback explicitly enabled, real F-22 model and exact desktop v1.0.0 source ZIP supplied to optional tests. This is a host test result, not Android device certification.
- New tests cover deterministic distinct preset textures, numeric control validation, tiled cancellation, glTF extension values, metallic gold/silver, protected geometry, sample cache, persistent favorites/custom/recent, draft isolation, layer edits/undo/reimport, graphics ZIP and emissive PNG, photography and profile reuse, patched desktop interchange, and actual F-22 export.
- All 68 legacy pattern generators, 78 palettes, 50 signature appearances and 15 named finishes remain available; inherited catalog compatibility tests pass. No inherited source archive files were removed.
- Real F-22 Neon Circuit final export: structural geometry validation passed, excluded meshes unchanged, source bytes unchanged, selected airframe material has a nonzero emissive map. No original model is distributed.
- The desktop compatibility fixture generated matching material JSON and emissive texture pixels with the patched desktop engine. This is sampled interchange, not exhaustive compatibility.
- All Web JavaScript modules passed Node syntax checks and viewer scheduler test passed. Literal DOM IDs checked. Three actual texture/material/emissive sample sheets are included in docs/effects_samples.

## Unverified and limitations
- Chromium runtime attempt blocked at localhost navigation by the environment (ERR_BLOCKED_BY_ADMINISTRATOR). Android SDK unavailable. APK compilation, Android instrumentation, actual touch interaction, shader compilation on physical device, native file operations and Galaxy A16 performance remain unverified. GitHub workflow retains the working SDK PATH correction. No APK included.
- Existing GLB structural checks are not full Khronos conformance validation. Standard optional extensions are encoded but actual reflections, iridescence, coat, anisotropy and glow depend on receiving renderer. Mobile and CPU preview are approximations. Static emissive textures only; animated preview is an opt-in sample crossfade, not an exported animated effect.
- Whole selected UV mesh/material pairs only. Shared combined geometry cannot be semantically separated. Last enabled effect governs material-wide properties; later material overrides apply. Overlay texture is capped at 512px before resizing. Cancellation is cooperative. Old unpatched desktop applications cannot rebake new effect layers correctly.

## Reproduce
```
REBEL_NUMPY_ONLY=1 F22_TEST_GLB=/path/to/original.glb DESKTOP_V100_ZIP=/path/to/Rebel_Livery_Studio_v1.0.0.zip python -m pytest -q
for f in app/src/main/assets/web/*.js; do node --input-type=module --check < "$f"; done
node tests/viewer_scheduler_test.mjs
python scripts/effects_sample_sheets.py ./samples
```
See docs/GALAXY_A16_TEST_PLAN.md for physical device validation. Optional real model/desktop fixtures are needed to reproduce all 309 cases.
