# Rebel Livery Studio Mobile v0.8.0 — Automotive Paint Studio

Based on the exact v0.7.0 mobile ZIP. Android app ID `com.rebel.livery.mobile`, versionCode 9, ARM64, offline runtime, version 2 `.livery` format, existing private studio storage and working SDK setup remain. All 68 camouflage patterns, 78 palettes, 50 original appearance presets, 30 special effects, 15 finishes, 39 markings and 10 relief generators are retained. See README_v0.7.0.md and older documentation for inherited capabilities.

## Automotive Paint Studio

100 named presets (ten in each of Solid Gloss, Metallic, Pearlescent, Candy, Chameleon, Heavy Metal Flake, Satin & Frozen, Matte, Chrome & Plated, Prismatic). The engine treats each as an editable formula with base/undercoat/pearl colors, two to four shift colors, flake color/density/size, metallic, roughness, gloss, clearcoat, candy absorption approximation, pearl/shift strengths, orange-peel relief, seed and graphics. Gloss controls clearcoat roughness independently of base roughness. Clearcoat coverage approximates the effect of thickness, not physical thickness in microns. The layered-coating model uses colored absorption over a reflective undercoat, a base texture with flake details, metallic/roughness maps and an optional normal map. Not measured real-world paint formulations.

Use a new independent paint layer; the last enabled effect/automotive layer sets the applicable material-wide properties. Graphics have separate color/metallic/roughness values. Base-color layers blend by opacity; partial automotive map opacity blends against scalar values, not prior spatial maps. Full-opacity automotive coatings replace the MR map. Optional orange-peel normals override the original normal map on the selected material only. All original material objects, source files and geometry remain untouched. Automotive layers are encoded as a version 2 `specialEffect.automotive` payload, using a legacy internal effect carrier for compatibility with the existing layer manager. Older engines without the patch do not understand automotive layers: export baked GLBs instead.

## Graphics

Twelve layouts plus None: single/double/offset/tapered stripes, hot rod/tribal/ghost flames, two/three-tone, nose-to-tail and wingtip fades, pinstriping. Position uses normalized scene coordinates and selectable aircraft forward axis. Bake uses the existing UV coverage rasterizer; if over 2% conflicting texels (or 16 texels for tiny fixtures), the job rejects the graphics rather than silently assigning inconsistent paint. UVs outside 0–1 also require repacking. The original F-22 has shared UVs; use solid paint or repack with the desktop engine for spatial layouts. Flat sample panels are illustrative, not actual aircraft projection.

## Rendering / exports

GPU viewer reads automotive metadata to approximate view-angle pigment shifts and view-dependent flake glints. Glints do not require an animation loop and are suspended in low-memory or power saving modes. Ordinary camera movement redraws the surface. Automotive showroom and Classic garage are procedural environments. CPU photography has approximate triangle-level reflections and color shift, not full per-pixel PBR, independent graphic material shading or dynamic sparkle. No external HDR assets are needed. Standard GLB uses core base-color and metallic/roughness maps, optional normal map, KHR_materials_clearcoat and KHR_materials_iridescence. The exact custom pigments and procedural glints are viewer-specific metadata, not standard glTF behaviors. Candy appearance is approximated; the aircraft is opaque (not transmissive). Standard texture/ZIP export carries the actual baked maps and GLB. Car-show cards are available from Photography > card layout. External renderers may differ.

## Local storage / mobile safeguards

Searchable visual gallery and favorites; random color/preset/seed generation, 64 saved formulas, native `.rebel-paints.json` package export and import. Packages contain formulas including layout settings, not aircraft geometry. 16 MiB persistent preview cache; 128/384px sample previews and 512px draft aircraft. Map generation uses 128-row tiles and cooperative cancellation, single existing worker. Spatial automotive layout limited to 1024px; 2048px solid automotive layers are available only when the device and existing 32 MiB estimated output budget allow (adding orange peel may require lower resolution). This budget is not peak memory. The old draft cache and rendering frame caps remain. No new runtime dependencies.

## Build and tests

See INSTALL.md, TEST_REPORT.md, docs/GALAXY_A16_TEST_PLAN.md. SDK setup uses the preinstalled `cmdline-tools/latest/bin` unchanged. Desktop compatibility patch targets exact desktop v1.0.0 plus supported prior patches; it provides bake support, not mobile UI/shader features. Android APK compilation, actual device performance and native WebView/SAF interactions remain unverified here.

## Actual generated sample sheets

`docs/automotive_samples/` contains the 100-paint catalog, twelve graphics layouts and six actual F-22 bakes rendered in the offline CPU photography engine. Generate with `python scripts/automotive_samples.py [path-to-GLB]`. F-22 demonstration attribution in ATTRIBUTION.md. No original aircraft GLB included.
