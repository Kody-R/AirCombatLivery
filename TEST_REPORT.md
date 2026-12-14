# v0.9.0 Hybrid Livery Studio — verification

## Executed on host

Full Python suite with `REBEL_NUMPY_ONLY=1`, `DESKTOP_V100_ZIP` set to the actual desktop v1.0.0 source ZIP and `F22_TEST_GLB` set to the original F-22: **330 passed in 115.52 seconds, exit 0**. No skips or failures in this final run. 324 inherited + 6 new tests. An earlier targeted run had one erroneous test assertion for the nesting of the metallic/roughness map; corrected assertion in final run.

New tests: 16 unique generated samples, validation and unchanged standard formulas, repeatable pigment composition, relief + orange-peel normal map combination, selective emissive tint, cancellation, GLB map references, original/source protection, authenticated mobile API and cache, portable formula persistence and project round-trip, draft isolation, exact desktop engine compatibility on a synthetic fixture, and real F-22 export. Four additional 1024px F-22 bakes for the sample sheet passed structural validation and original source byte comparison.

JavaScript syntax check passed for all mobile scripts; viewer scheduler, rendering studio, and camo sample Node tests passed. Native Mesa OpenGL ES 3.2 aircraft and composite shaders compiled and linked; composite pixel sample changed from `[212,86,43,255]` to `[218,113,43,255]` with bloom. No change to viewer shader in this release. The final gallery-only JS edit was syntax-checked. Android instrumentation test updated to assert 16 hybrid presets and new control IDs, but not executed here. No Android APK build or WebView touchscreen runtime test performed. Physical Galaxy A16 performance is not measured. See docs/GALAXY_A16_TEST_PLAN.md.

## Known limitations

Hybrid formulas are one automotive layer with one optional accent. Accent material properties are not blended independently; the base automotive coating determines material properties. Pattern pigment generation uses a 512px source resized to the texture; hybrid mobile export limited to 1024px. Relief and orange peel use normal maps, not geometry changes. Existing UV overlap limitations, viewer-specific sparkle and angle-dependent pigment approximations remain. CPU photography cannot fully show all GPU material effects. Older desktop engines need included compatibility patch to rebake new formulas. No additional external dependencies.
