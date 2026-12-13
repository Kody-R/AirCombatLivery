# Test report — Rebel Livery Studio Mobile v0.1.0

## Release status

Source build candidate. No APK was compiled or installed in this environment. Android runtime and Galaxy A16 performance must be verified before release.

## Executed results

Command: `REBEL_NUMPY_ONLY=1 F22_TEST_GLB=/path/to/original/f22.glb python -m pytest -vv`

**248 passed in 42.25 seconds.** The final run included all 236 inherited desktop tests and 12 mobile-specific tests. No failures or skips in that run. The host interpreter was CPython 3.13 with NumPy 2.3.5, Pillow 12.3.0 and SciPy 1.17.0; this is not the pinned Android dependency environment. SciPy was disabled for engine execution and used only where tests compare against reference operations. Android build pins Python 3.12, NumPy 1.26.2 and Pillow 11.0.0. GitHub Actions uses the pinned host dependencies; that job has not yet run.

| Check | Result |
|---|---|
| Original v1.0.0 regression tests including real F-22 tests | 236 passed |
| Catalog counts (52/50/20/12) | Passed |
| Memory cap decisions | Passed |
| NumPy exact 2-nearest-neighbor query vs SciPy | Passed |
| NumPy nearest/bilinear interpolation vs SciPy | Passed |
| Radius-limited UV padding vs SciPy distance transform | Passed |
| All 20 signature previews | Passed |
| Authenticated API, unauthorized and foreign-origin requests rejected, static assets and pattern preview | Passed |
| Profile limit validation | Passed |
| Desktop v2 project checksum verification | Passed |
| Actual F-22 import, assisted selection, spatial bake, GLB download, geometry validation, project roundtrip, restart recovery | Passed |
| Two-material mobile API bake and protected radome rejection/preservation | Passed |
| Cooperative mobile cancellation and retained revision | Passed |
| JavaScript module syntax (mobile.js, viewer.js, camo-sample.js) | Passed |
| Python source compilation | Passed |
| Chromium mobile browser smoke | Blocked: `net::ERR_BLOCKED_BY_ADMINISTRATOR` before page loaded |
| Gradle wrapper JAR download | Blocked: container DNS/network unavailable |
| Actual Gradle/AGP/Kotlin APK compilation | Not executed: no Android SDK/Gradle distribution |
| Embedded CPython 3.12 ARM64 native wheel loading | Not executed |
| Android instrumentation, SAF import/export, sharing, gestures, device rotation | Not executed |
| Galaxy A16 performance, native WebGL, memory and 16 KiB-page compatibility | Not executed |

## Real F-22 mobile workflow

The original licensed F-22 fixture was imported into the authenticated mobile HTTP API using a simulated 4096 MiB RAM / 2000 MiB available device. The analysis selected material 0 / mesh 0 and excluded the remaining meshes. A Digital Splinter design with two gray colors, Military Matte finish and Top projection was baked at 1024px. The completed GLB passed the inherited structural/geometry validator. All seven other original meshes were unchanged and original source bytes were unchanged. The embedded-source desktop v2 `.livery` project round-tripped with the same layers and SHA-256; a newly created server recovered the saved revision. The original fixture is not included in the source ZIP. Attribution is in ATTRIBUTION.md. Shared UV behavior remains a limitation.

The cancellation test used a deterministic injected checkpoint runner, and the real inherited raster cancellation test passed. This establishes cooperative cancellation logic but not timing on a phone.

## Packaging and remaining work

- Gradle wrapper launch scripts/properties plus a checksum-verified first-run JAR bootstrap. The wrapper JAR binary is not included due to unavailable download; the CI builds/downloads it and uploads it as a separate artifact. This is not a fully offline build toolchain.
- GitHub Actions debug APK workflow and optional x86_64 emulator instrumentation workflow are included and unexecuted.
- Browser smoke script, Android instrumentation smoke, and detailed Galaxy A16 acceptance plan are included.
- Full SciPy binary integration is optional and unverified. The standard Android build uses the tested NumPy alternatives. Exact visual parity is not guaranteed for all texture patterns and UV tie cases.
- Desktop source engines retained, but mobile UI intentionally excludes desktop batch production, manual decals, UV repacking, advanced material maps, Blender photography and 4K/8K exports.
- The APK runtime requires current Android System WebView and compatible ARM64 native libraries. No claim of successful install, hardware performance, or support for all A16 RAM/OS variants is made.
