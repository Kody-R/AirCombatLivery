# Mobile v0.4.1 validation — Camouflage & Showcase Collection

## Host tests
- Full Python regression suite: **302 passed in 187.66 seconds** (NumPy fallback enabled; actual F-22 and original desktop v1.0.0 source ZIP supplied to optional tests). See prior release reports for historical scope. Three new finish cases, sixteen additional pattern cases and six new focused tests extend the previous 277-case suite.
- Focused showcase tests: 6 passed in 12.41 seconds, including actual preset generation, deterministic structural diversity, PBR plating on selected meshes, preserved shared source materials, API categories, persistent saved looks, original catalog data and patched desktop interoperability.
- Actual pixel comparison: all 52 prior pattern swatches and all 20 prior signature swatches matched v0.4.0 byte-for-byte at 96px, same host libraries/NumPy backend, seed 42 / rotation 0 / scale 69 for pattern-only tests, stored settings for signatures. This is a sampled compatibility check, not exhaustive proof for all parameter combinations.
- New 16 patterns: grayscale, 128x128, seed 42, rotation 0, scale 69, max pairwise Pearson correlation approximately 0.335, each has at least three visible swatch colors in this test. Not a perceptual or all-seeds guarantee.
- JavaScript modules syntax validated, viewer scheduler Node test passed. DOM ID check: 274 unique IDs and all 217 literal JS ID references found.
- Gold/silver plated fixture exports validated: metallicFactor = 1, roughness preset stored, inherited metallic-roughness texture removed only for selected cloned material; geometry and unselected material/meshes preserved. CPU photography and sample lighting approximate; no true environment reflection simulation, brushed is a roughness approximation.
- Generated swatch sheets inspected. Full numerical audit included in docs/audit.

## Not verified
Android SDK compilation, actual APK installation, touch UI/browser runtime, Android instrumentation, Galaxy A16 performance and real-device polished-metal appearance have not been tested for v0.4.1. The working SDK setup and application ID are unchanged. No APK included. Full Android validation still required using the existing GitHub repository. No new Android dependencies.

## Reproduce
From the extracted root (host with NumPy, Pillow, SciPy and pytest installed):

```bash
REBEL_NUMPY_ONLY=1 F22_TEST_GLB=/path/to/original.glb DESKTOP_V100_ZIP=/path/to/Rebel_Livery_Studio_v1.0.0.zip python -m pytest -q
```

Optional fixture paths must be available for the full 302-case result. The original aircraft is not distributed with this source package. See `docs/CATALOG_AUDIT.md` for test method and caveats.
