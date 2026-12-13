# v0.6.0 Test Report — Rendering & Lighting Overhaul

## Completed host verification

- NumPy fallback full regression suite: **312 passed in 229.25 seconds**, exit code 0. Enabled `REBEL_NUMPY_ONLY=1`, `DESKTOP_V100_ZIP` and `F22_TEST_GLB` using the actual desktop v1.0.0 source archive and original F-22 model. The three new Python tests cover validated legacy preference migration, environment / material response, photo profile/cache / alpha / source integrity. The final manifest version and stronger glow assertion were separately checked with the targeted rendering suite and asset bundle test: 4 passed in 5.17 seconds. Earlier inherited-only run: 309 passed in 197.31 seconds, exit code 0.
- Node JS syntax checks for all frontend modules; viewer scheduler and camouflage sample tests passed. New `tests/rendering_studio_test.mjs` passed: viewport budget, animation gating, scheduler, recording-GL bloom sequencing, feedback-loop avoidance, cleanup, reuse, allocation failure. Recording GL is a test double, not actual browser rendering.
- Optional native Linux EGL / Mesa OpenGL ES 3.2 test: aircraft and postprocess vertex/fragment shaders compiled and linked; executing composite shader with a known HDR input yielded pixel RGBA [212,86,43,255] with glow off and [218,113,43,255] with strength 1. This checks native shader execution, not Android WebView or full GPU pipeline performance.
- Actual F-22 CPU rendering sample: Mirror Gold, Mirror Silver, Neon Circuit at 512px, legacy and new photo lighting. Each baked model passed structural validation; excluded mesh definitions and source SHA-256 unchanged. Sample is in docs/rendering_samples, licensed CC BY-NC-SA 4.0 (see ATTRIBUTION).
- Compared against v0.5.0 source archive: no source files removed, customization/bake engines and desktop compatibility patch unchanged; Android app ID unchanged; SDK setup command retained. Version code 7 and release 0.6.0.

## Reproduce

```bash
python -m pip install -r requirements-test.txt
REBEL_NUMPY_ONLY=1 python -m pytest -q
for f in app/src/main/assets/web/*.js; do node --input-type=module --check < "$f"; done
node tests/viewer_scheduler_test.mjs
node tests/camo_sample_test.mjs
node tests/rendering_studio_test.mjs
# Optional Linux with libEGL and ES3 context:
python tests/native_shader_smoke.py app/src/main/assets/web/viewer.js
```

Set `F22_TEST_GLB` and `DESKTOP_V100_ZIP` to the corresponding original files to include the conditional real-model and desktop tests. They are not bundled with the project; GitHub CI may skip these tests. The Node tests are included in GitHub Actions.

## Unverified / limitations

No Android SDK here; APK compilation, included Android instrumentation test and Galaxy A16 tests unexecuted. Chromium in this environment was unable to create a WebGL2 context, so the real browser pipeline and interaction are unverified. Shader native tests and GL doubles are not substitutes for device GPU validation. No measured A16 FPS, memory or thermal claims. CPU reflection lighting uses triangle normals/scalar material values and generated emissive maps sharing base UVs; no full normal-map/metallic-roughness-map PBR evaluation in photography. GPU reflection lighting is analytic, not real HDRI/cubemap convolution/ray tracing; iridescence and anisotropy approximate. Bloom requires compatible WebGL2 support and is disabled under low memory and battery saving. Animation changes only the viewport, not exported GLB animation. All v0.5.0 export and project semantics remain unchanged. Additional effects-design features (embossed normals, rarity, combination editor, collection management) are outside this rendering-focused release.
