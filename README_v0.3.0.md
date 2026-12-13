# Rebel Livery Studio Mobile v0.3.0 — Advanced Livery Designer

An offline Android Studio/Kotlin application with an authenticated private loopback Python 3.12 engine. This release extends the actual Mobile v0.2.0 source. `com.rebel.livery.mobile`, private `studio` data directory, Gradle/Chaquopy versions, ARM64 ABI, and working GitHub Actions SDK setup are unchanged. versionCode 3. NumPy/Pillow remain pinned; the existing SciPy-compatible NumPy fallback remains the default.

## New workflows

- **Markings & Decals** (editing-panel shortcuts or optional toolbar tools): searchable paged gallery of all 39 original generated markings, grouped into national insignia, fictional factions/emblems, nose art, identity/stencils; custom text, low-visibility ink, configurable custom emblem, foreground/background/accent colors; import transparent PNG artwork (1024px, 4 MiB input limit); persistent artwork and favorites.
- Confirm paintable mesh/material pairs in **Surfaces** and verify forward axis. Choose a suggested anchor or tap the original aircraft in the viewport; the source-space ray must hit a selected, eligible, nonprotected mesh/material pair. Mirror uses a second independently checked source hit and adds a second layer where appropriate; asymmetric/missing/protected mirrored targets fail without committing either layer. The renderer is not a semantic segmentation system. Curved surfaces and UV overlaps can distort or duplicate paint; inspect a draft and use desktop UV preparation as needed.
- Set size, rotation, opacity and optionally mirror. **Add decal layer** saves the layer; **Add & preview** saves and renders a 512px draft. Layer manager supports independent visibility, order, opacity, transform edits, duplicate/delete, undo/redo. All placements are revalidated at commit. PNG content is embedded in the saved project so deleting library artwork does not break committed layers.
- **Reusable marking packages** contain 1–8 anchor-based artwork specs, with sizes/rotation/opacity and mirror choices. Save up to 24 named packages. Apply atomically to selected surfaces; failed anchors reject the package. Tap coordinates are aircraft-specific and are not reusable package anchors.
- **Weathering Studio:** six visual presets and independent fading, grime, scratches, chips, panel shading and decorative UV-space staining. Adjustable intensity, seed and layer opacity; deterministic effects modify accumulated paint rather than replacing it. Panel shading/chipping rely on luminance edges of the original texture. The stains and scratches are cosmetic approximations, not a physical simulation. Edit intensity again from Layers.
- Final-bake project thumbnails: a bounded CPU thumbnail generated for the current committed revision from the final exported GLB. Older revisions without thumbnails remain usable. Drafts are never represented as final thumbnails. Optional thumbnail failure does not invalidate the finished export.
- Repaired missing frame-rate scheduling helper from v0.2.0; coalesced idle redraws, detached/context-lost checks, 128-row tiled decal projection and 16,384-triangle ray batches. Decal projection checks cancellation between tiles. Persistent artwork budget 24 MiB / 40 images; embedded-decal stack budget 8 MiB; artwork undo budget 16 MiB; inherited mobile source and texture caps remain. These are conservative limits rather than measured on-device performance.

## First use

1. Import GLB, select camouflage if desired, and confirm eligible surfaces. The original is not overwritten.
2. Open **Markings & decals** from editing panel. Choose artwork; review placement and optional mirror. Add and preview.
3. Open **Weathering**, choose preset and adjust the six controls. Add and preview. Use Layers for order, opacity and edits.
4. Export a final baked GLB, then use native Save/Share. Save/share the `.livery` project for later editing. Keep the app alive during bake.

For v0.2.0 design library, responsive layout, paint, preview, performance, and recovery workflows, see `README_v0.2.0.md`. All previous modules/workflows are retained. The newly added controls are in the mobile frontend; the desktop web files in `web/` are retained as test fixtures, not packaged mobile screens.

## Desktop compatibility

The base project format remains version 2. Existing v2 projects can be imported with the previous mobile limits. Ordinary decal layers use the original desktop schema. New independent wear layers extend it with `wearOnly`, `fade`, `grime`, and `scratches`. Unpatched desktop 1.0.0 and older mobile engines do not correctly interpret these layers. Install the optional exact-source desktop engine compatibility patch in `desktop_compat/` or exchange baked GLBs. The patch supplies engine support, not a full desktop UI redesign. See its README.

## Build / verification

See `INSTALL.md` for updating the existing AirCombatLivery repo, GitHub Actions and local builds. Source and host tests only; the v0.3.0 APK, Android instrumentation, touch runtime, signing/update behavior and Galaxy A16 performance have not been validated here. Chromium blocked localhost navigation in the test environment. Native document-picker changes require Android validation. The prior working SDK initialization is retained; no new mandatory dependencies. See `TEST_REPORT.md` and `docs/GALAXY_A16_TEST_PLAN.md` for exact results and acceptance gates.
