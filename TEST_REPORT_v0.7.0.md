# v0.7.0 — Advanced Skin Workshop test report

## Completed host verification

- Full Python regression suite: **318 passed in 244.63 seconds** (312 inherited + 6 new), with `REBEL_NUMPY_ONLY=1`, `DESKTOP_V100_ZIP` and `F22_TEST_GLB` set to the genuine desktop v1.0.0 archive and original F-22 source. Host Python 3.13.5; Android Python 3.12 build remains unverified. The six workshop tests additionally passed in a focused run before final sample/normal refinements (6 passed in 26.08s). The final full suite includes those refinements.
- New tests cover deterministic distinct relief normals and raised/recessed inversion, cancellation, sequential effects mixing, custom emissive map/tint/threshold-mask processing, roughness/metallic and generated normal GLB export, protected surface rejection, project/draft/source isolation, persistent preview cache, collector file import/export and card artwork, animation preference validation, exact desktop engine interchange. A separate check verified custom normal replacement pixels and all six rarity levels.
- Real F-22 workshop bake: 1024px Neon Circuit + Hologrid with Carbon fiber relief and Legendary collection metadata, approximately 7.02s on host. Both emissive and normal maps generated at 1024x1024; structural validator passed, original source SHA-256 and excluded mesh definitions unchanged. This is not a Galaxy A16 benchmark. Original source is attributed in ATTRIBUTION.md.
- All frontend JS syntax checks, viewer scheduler, camouflage sample and rendering studio Node tests passed after system battery-saver changes. Rendering studio checks include animation policy, viewport budget, bloom pass ordering and cleanup; GL test doubles do not verify GPU output.
- Native OpenGL ES 3.2 Mesa shader test: updated aircraft vertex and fragment shaders plus bloom/composite shaders compile/link. Composite sample readback changed from [212,86,43,255] to [218,113,43,255] with bloom enabled. Native shader compilation is not a full animation-mode pixel test or Android performance validation.
- Static HTML validation: no duplicate IDs or missing literal JS control IDs. Android instrumentation test expanded (workshop config, control presence and test fixture relief layer) but not executed here.
- All 156 source files from v0.6.0 remain present. GitHub build workflow identical except artifact version. Application ID unchanged; versionCode 8. No new Android runtime dependencies. New sample sheets generated from actual procedural engine.

## Reproduce

```bash
python -m pip install -r requirements-test.txt
REBEL_NUMPY_ONLY=1 python -m pytest -q
for f in app/src/main/assets/web/*.js; do node --input-type=module --check < "$f"; done
node tests/viewer_scheduler_test.mjs
node tests/rendering_studio_test.mjs
node tests/camo_sample_test.mjs
python tests/native_shader_smoke.py app/src/main/assets/web/viewer.js # optional Linux EGL/Mesa
python scripts/workshop_samples.py
```
Set `DESKTOP_V100_ZIP` and `F22_TEST_GLB` for conditional tests; these original files are not bundled, so ordinary GitHub runs may skip them.

## Unverified / limitations

Chromium local browser smoke test failed before loading the app (`net::ERR_BLOCKED_BY_ADMINISTRATOR` on loopback URL). No Android SDK available here: APK, actual Android WebView, native document picker, power saver state, touchscreen mask drawing and physical Galaxy A16 measurements remain unverified. Follow the device testing plan. No promise of real device FPS. Surface relief is tangent-space normal mapping, not actual mesh displacement; the offline CPU photographer does not evaluate full normal/MR maps. The normal/imported MR texture cap is 1024px even under Performance profile; animation is viewport-only and is a procedural modulation of static emissive maps, not exported animation. Collection files include appearance settings and maps only. Effects blend sequentially; material-wide map overrides replace rather than alpha-blend existing normal and MR maps. Desktop patch provides baking, not mobile GUI. Preflight texture budget estimates output size, not peak memory. This is an Android Studio source release, not a compiled APK.
