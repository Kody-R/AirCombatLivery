# Rebel Livery Studio Mobile v0.2.0 — Mobile Design Experience

Source update to v0.1.0, based on desktop engine 1.0.0. Same Android application ID and private `studio` data path. No new Python dependencies. ARM64, Chaquopy Python 3.12, NumPy/Pillow and the tested numerical fallback. The corrected GitHub Actions SDK setup is retained.

## Editing workflow

Import a self-contained GLB, open Camo, browse patterns/signatures/palettes, and select a design. Save named appearances or favorites in the library; the last 12 selected designs are remembered. Use hex or native color inputs, add/remove colors, generate random appearances and seed variations, and blend a secondary pattern. Choose surfaces, optionally request a green/gray selection image, then choose region/projection. **Draft preview** renders a separate 512px result without committing; **Apply & bake** saves the layer stack and generates an editing preview. Choose **Add paint layers** to append instead of replacing. Wing/tail selection still depends on named mesh categories; shared UVs remain a limitation.

Open Layers to add, copy, delete, move, toggle visibility and edit opacity; undo/redo supports the last 12 edits in the current server session. Saved revisions (20 maximum) survive restarts, including hidden layers and deleting the last layer. Edits are autosaved immediately. Use Preview layers to refresh the displayed model after edits; a draft is not exportable through native save/share. Export > Bake final export uses the currently allowed profile (512/1024/2048px). Compare original and latest rendered result. The source GLB is immutable. Draft preview cache is limited to 64 MiB, pattern cache to 24 MiB. Original files in project revisions are content-addressed and deduplicated.

Settings exposes render scale, 15/30/60 FPS cap, battery-saving and low-memory viewer textures, diagnostics, and the configurable tool strip. The expandable editor panel, fullscreen mode and tablet/landscape layout use the existing WebView with mobile CSS. The viewer draws on demand and attempts context restoration; original image decoding and large geometry still need RAM. Frame caps are targets, not guaranteed achieved FPS. Native fullscreen, picker and streaming save/share are retained; zero-byte exports are rejected. No network service required at runtime.

## Validation and limitations

Host-side tests cover the engine and new endpoints; browser navigation was blocked by the host policy and APK compilation/instrumentation remain unexecuted for this version. The new interface, native fullscreen and WebGL context recovery need device validation. No separate tablet hardware runtime validation. Draft aircraft preview is explicitly triggered, not continuously rebaked on each slider change. Layer editing uses numbered move controls rather than drag reorder. No automatic device-wide background service or persisted undo stack. Cancellations remain cooperative; no promise of interrupting every numerical operation instantly. Original model protection depends on reviewed material/mesh selections; legacy imported project settings remain compatible. See TEST_REPORT.md, INSTALL.md and docs/GALAXY_A16_TEST_PLAN.md.

## Previous release documentation

See README_v0.1.0.md for underlying architecture and inherited features.
