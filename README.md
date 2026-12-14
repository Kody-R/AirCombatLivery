# Rebel Livery Studio Mobile v0.9.0 — Hybrid Livery Studio

Built on v0.8.0. Existing Android ID `com.rebel.livery.mobile`, versionCode 10, version 2 `.livery` projects, ARM64, private studio storage, and SDK workflow retained. See README_v0.8.0.md for the inherited 100-paint studio and earlier documents for other features.

## Hybrid workflow

Open Automotive Paint Studio > Hybrid Livery Workshop. Choose one of 16 starter combinations, or select any automotive paint and enable hybrid coating. Pick any existing camouflage pattern and palette, optionally supply 1–8 comma-separated HEX colors, and adjust coverage, scale and rotation. The pattern supplies the pigment before the candy absorption, metallic flake and pearl coating computations. Set pattern coverage to 0 for a pure automotive base. The existing graphics projection then adds stripes, flames or fades. Optional special-effect accent is composited over the graphics, with independently adjustable blend and emission. Select any relief style, depth, frequency and surface shading. Relief normals combine with optional orange-peel normals; existing selected-material normal map is replaced if a new normal map is generated. No geometry is changed.

The entire combination is a single editable automotive layer, using the existing layer manager, protected surface selection, undo/recovery, sample and 512px aircraft preview. Save formulas by name; the same `.rebel-paints.json` import/export carries hybrid settings. Existing non-hybrid formulas normalize and bake without hybrid processing. The hybrid picker and Hybrid combinations visual gallery contain 16 starters; the existing 100 automotive presets remain independent. The full collection totals 196 named base appearances (50 original + 30 effects + 100 automotive + 16 hybrid).

Hybrid camo is UV-space, using a bounded 512px source pattern resampled to output size. Geometry-projected graphics retain the existing overlapping UV limitations. All hybrid mobile bakes limited to 1024px, including the normal map. The existing output budget counts MR, relief/normal and emissive maps. Accent generation and relief have cooperative checkpoints, not hard preemption. One accent effect per hybrid formula. Accent blending affects color and emission, not its material-wide metallic/roughness parameters, which are controlled by the automotive coating. Material-wide properties still follow the last applicable enabled effect layer. The original model is never overwritten. No new dependencies or network required at runtime.

## Rendering and export

Existing automotive shader reads the same metadata; new hybrid maps are standard base-color, metallic/roughness, normal and optional emissive GLB maps. Clearcoat and iridescence continue to use standard extensions, with viewer-specific metadata for exact pigment shifts and sparkle. CPU photography and generated sphere samples are approximations, not physical automotive coating measurements. Hybrid pigment shifts and graphics-specific finish constraints remain those of v0.8.0. Export individual maps and asset ZIPs using the existing Material and Game Asset studios.

Desktop compatibility patch adds hybrid processing to exact desktop v1.0.0 and supported previous patches; the installer verifies file checksums. It does not add a desktop UI. The existing `.livery` container is retained; earlier unpatched engines should not rebake new hybrid layers.

## Samples and build

Actual generated samples and four F-22 bakes in `docs/hybrid_samples/`; regenerate with `python scripts/hybrid_samples.py [path-to-GLB]`. Model attribution in ATTRIBUTION.md; no source aircraft GLB bundled. See INSTALL.md and TEST_REPORT.md for installation and verification. Android compilation and physical device testing are not verified in the host environment.
