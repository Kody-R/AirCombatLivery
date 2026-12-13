# Rebel Livery Studio Mobile v0.1.0

Offline Android port of Rebel Livery Studio desktop v1.0.0. **Source preview, not a compiled or device-validated APK.** See INSTALL.md and TEST_REPORT.md before distributing.

## Start here

1. Unzip the project and upload its contents (including `.github`) to a GitHub repository.
2. Actions → **Build ARM64 Android APK** → Run workflow. Download the ARM64 debug APK artifact after the build succeeds.
3. Install the APK on the Galaxy A16; use Android's Files/document picker to open a GLB.
4. Choose Camo, preview a pattern, choose **Use design**, review paintable mesh/material pairs and the forward axis, then **Apply & bake**.
5. Inspect the result; Export → Save GLB or Share. Projects → Save / share .livery exports the editable desktop-compatible design.

## What is included

- Kotlin Activity, hardware-accelerated WebView, Chaquopy CPython 3.12, Android ARM64 build (optional x86_64 emulator build), local authenticated loopback HTTP API. No internet service, external browser, Docker or Termux required at runtime.
- Exact v1.0.0 Python engine library, with mobile numeric compatibility and early texture resize changes. Original 52 camouflage generators, 50 palettes, 20 signatures, 12 catalog finishes plus legacy finishes, 39 underlying marking generators. Mobile interface exposes suggested fictional markings, not the full manual markings library.
- Touch-first home/editor, 3D viewer and CPU fallback, one-finger orbit, pinch zoom, two-finger pan, camera views, fullscreen inspection, visual pattern/signature gallery, custom colors, advanced hybrid controls, sample objects and six lighting presets. 128px and 384px progressive preview, 24 MiB disk swatch cache.
- Assisted paint targets across multiple materials; protected components excluded by name, material and transparency heuristics; explicit confirmation, axis and spatial zone selection, UV diagnostics and optional markings.
- Non-destructive bake, original source checksum, output geometry checks, cooperative cancel, native Storage Access Framework import/save and FileProvider sharing. Local autosave at design commit, up to 20 saved revisions, recovery on restart, version 2 desktop `.livery` import/export.
- Lite 512px / Balanced 1024px / Performance 2048px, memory/GPU diagnostics. Actual limits depend on device and available memory; no 4K or 8K mobile exports. One bake at a time. Completed bake jobs are session-only; saved projects can be rebaked.

## Architecture

`app/src/main/java/.../MainActivity.kt` hosts the native shell and document actions. `app/src/main/python/mobile_server.py` starts a random-port, authenticated `127.0.0.1` server with an allowlisted mobile API. `app/src/main/python/livery/` contains the reused Python engine; `app/src/main/assets/web/` is the new mobile interface using the original 3D/sample viewers. The native shell supplies an HttpOnly session cookie, denies external WebView navigation and network requests, disables direct file access, and allows only a constrained local export transfer bridge. `web/` outside the app is the inherited desktop test fixture, not packaged into the mobile UI.

## Scientific dependency decision

The public Chaquopy repository lists ARM64 CPython 3.12 wheels for NumPy 1.26.2 and Pillow 11.0.0. Its SciPy index has no CPython 3.12 wheel. Rather than pin an unbuildable dependency or switch Python versions, `livery/numeric.py` replaces the engine's three SciPy uses (2D interpolation, exact two-neighbor tree search and radius-limited Euclidean UV padding) with NumPy implementations. If a compatible SciPy wheel is installed, the engine uses SciPy instead. To opt into a separately built/verified CPython 3.12 Android wheel, pass `-PscipyWheel=/absolute/path/to/wheel.whl` (experimental; not built or tested here). Tie-breaking for equidistant UV pixels can differ. Desktop appearance is not guaranteed pixel-identical on every pattern.

Reference links:
- https://chaquo.com/chaquopy/doc/current/android.html
- https://chaquo.com/pypi-13.1/numpy/
- https://chaquo.com/pypi-13.1/pillow/
- https://chaquo.com/pypi-13.1/scipy/
- https://gradle.org/release-checksums/

## Mobile scope and limits

This is a separate app, not a desktop feature-parity release. Fleet Command, production batch jobs, manual decal studio, full material-map editor, UV repacking UI, Blender/FFmpeg photography, complete layer editing and 8K textures are not exposed in v0.1.0. The reused engine files remain in the source. Desktop layer stacks are kept intact when importing and saving; mobile design application replaces the active stack after the user confirms paintable surfaces, retaining older revisions. Baking imported layers uses a copy with mobile resolution overrides. Combined components require manual desktop masks. Shared UVs can duplicate markings; inspect the result. Supported GLBs are static, self-contained single-buffer files with embedded images and usable UVs. No external textures, compressed mesh support or animation editing.

The application uses Android's INTERNET permission only for local loopback, and does not need network access after installation. Package downloads for building require internet. Native WebView, memory behavior, 16 KiB memory-page compatibility, APK build and Samsung hardware must be validated separately.
