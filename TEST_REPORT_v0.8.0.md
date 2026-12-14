# v0.8.0 release verification

## Executed host tests

`REBEL_NUMPY_ONLY=1 DESKTOP_V100_ZIP=/mnt/data/Rebel_Livery_Studio_v1.0.0.zip F22_TEST_GLB=/mnt/data/f-22_raptor_-_fighter_jet_-_free.glb python -m pytest -q`

**324 passed in 111.18 seconds (0:01:51)**, no failures or skips. Six new automotive tests also ran separately: 6 passed in 10.55s. They cover all 100 distinct rendered preset samples, deterministic maps and input bounds, cooperative cancellation, all twelve distinct spatial mask types, candy depth and undercoat changes, light-angle sample changes, material map export, protected target rejection, original file and excluded mesh preservation, native backend formula package/favorites/cache, draft isolation and project round-trip, car-show package/photography, desktop patch baking, and actual F-22 Liquid Gold at 1024px. Prior 318 Python tests passed including original F-22 and desktop tests. Instrumentation and UI source changes were made without an Android build.

All frontend JS syntax checks passed. `node tests/viewer_scheduler_test.mjs`, `node tests/rendering_studio_test.mjs`, `node tests/camo_sample_test.mjs` passed. `python tests/native_shader_smoke.py app/src/main/assets/web/viewer.js` compiled and linked both shader pairs in native Mesa OpenGL ES 3.2 and executed the inherited HDR composite readback. This does not exercise actual Android WebView rendering or prove automotive sparkle visual quality. Chromium Playwright smoke attempted; blocked before page load with `net::ERR_BLOCKED_BY_ADMINISTRATOR` at the local loopback URL. No actual touchscreen or Android UI execution claimed. Android instrumentation test extended for 100 presets, studio DOM IDs, formula sample PNG, layer addition and photo download; not executed. Android SDK unavailable; no APK was built. The physical Galaxy A16 testing plan is included, unexecuted.

## Actual samples

100 generated sphere samples and twelve panel layouts. Six actual F-22 GLB bakes at 1024px (Racing Red, Candy Apple Red, Midnight Blue, Venom Shift, Matte Graphite, Liquid Gold), all structurally validated and original bytes unchanged; rendered with approximate CPU photography. Model license see ATTRIBUTION.md. CPU comparison does not reproduce the real-time shader glints or full per-pixel PBR. No source GLB bundled.

## Limitations / design decisions

Virtual coatings approximate candy layering and clearcoat thickness. Graphics use scene-coordinate projection and require non-conflicting UVs (original F-22 requires repack for spatial graphics); independent finish applies to metallic/roughness maps, not separate per-graphic clearcoat or iridescence. The last enabled effect layer supplies material-wide properties. Partial MR opacity blends toward scalar values, not previous per-texel maps; color shifting and shader sparkle are material-wide. GLB stores standard static maps and optional extensions; exact custom pigment transitions and dynamic glints need Rebel viewer. 2048px is conditional on memory budget. Desktop patch tested for baking, not desktop GUI. No on-device benchmark.
