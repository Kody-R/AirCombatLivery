# Rebel Livery Studio Mobile v0.6.0 — Rendering & Lighting Overhaul

Based on the verified v0.5.0 source ZIP. Preserves the complete offline editor (68 camouflage patterns, 78 palettes, 50 appearance presets, 15 catalog finishes, 30 special effects, 39 marking generators), v2 `.livery` projects, application ID `com.rebel.livery.mobile`, and private `studio` storage. Version code 7. No additional Android dependencies. The prior desktop compatibility patch and all existing bake/export features are retained; rendering is separate from the baked GLB.

## Rendering Studio (Settings)

- Seven reflection environments: Studio, Daylight, Overcast, Hangar, Dusk, Inspection, Dark showroom.
- Analytic HDR environment radiance using a sky/floor gradient and three directional light lobes. Roughness-dependent reflection width, Schlick Fresnel, scalar iridescence, clearcoat roughness and an approximate directional anisotropic response. This is **not** imported HDRI, ray tracing, physically convolved environment maps, or exact thin-film simulation. No external asset downloads.
- Reflection strength 0–1, rotation −180° to +180°, exposure .25–2.0. Persisted locally with validated migration of v0.5 preferences. Strength zero retains simplified ambient lighting.
- Optional floating-point scene buffer and two quarter-resolution buffers: bright-pass, horizontal blur, vertical blur, composite and tone mapping. Adjustable bloom threshold .25–4 and strength 0–1. Bloom is disabled by default, requires compatible WebGL2 float render target / filtering support, and falls back to direct rendering if allocation fails. Native shaders tested with Mesa, not Android WebView.
- Opt-in emissive pulse affects the aircraft viewport, only on models with emission. Static GLB output remains exactly the prior bake pipeline. Battery saver, low-memory mode, hidden page and reduced-motion settings suppress animation. The frame scheduler coalesces redraws and stops when idle. Max viewport 1.25 million pixels (420,000 in low-memory/battery mode); texture cap 512/1024 as before. Bloom off during low-memory/battery mode, offscreen buffers released when disabled or resized. Not a full GPU-memory limit: imported textures/mesh buffers and WebView overhead are additional.
- Software fallback retains base-color directional lighting; GPU-only properties/bloom are unavailable there. Shader compilation errors trigger fallback at creation. Context recovery reuses the existing model reload mechanism. Settings changes no longer reload the model unless viewer texture cap changes.

## Photography & graphics export

The original CPU orthographic renderer remains available. Optional Reflection studio lighting uses triangle normals, scalar metallic/roughness, reflectance, clearcoat and iridescence approximations, generated emission on matching UVs and tone mapping. Reflection strength and rotation are independent of viewport settings; UI defaults on, while API calls without new settings retain the legacy lighting. Highlight glow is a bounded 512px bright-pass/blur postprocess on nontransparent photographs; transparent PNG alpha is unchanged. It is not GPU HDR bloom and does not accurately simulate all PBR maps. Saved photo/export profiles retain new controls, the cache version is bumped, and asset manifests describe lighting. No effect on GLB material data. CPU cancellation checkpoints retained; extra postprocessing is cooperative.

`docs/rendering_samples/Rebel_v060_Rendering_Comparison.png` is actual CPU output using the attributed F-22 source and three existing effect presets at 512px. Not an Android screenshot. See ATTRIBUTION.md. The prior effects sample sheets and documentation remain bundled.

## Use and compatibility

See INSTALL.md for Termux and Android Studio build instructions, and docs/GALAXY_A16_TEST_PLAN.md for unexecuted device tests. Start Balanced, 30 FPS, 75% scale, bloom and animation off, then test individual features. Enabling low-memory mode disables bloom and pulse. The exact preinstalled SDK path correction remains in `.github/workflows/android-build.yml`. The native asset directory is updated to web-0.6.0; project data remains in `studio`. Debug APK signing caveats remain; export projects before uninstalling. The desktop patch is unchanged because bake and project semantics are unchanged; CPU rendering enhancements are mobile-only. See TEST_REPORT.md for actual results and limitations.

Earlier release details: README_v0.5.0.md, README_v0.4.1.md and preceding notes.
