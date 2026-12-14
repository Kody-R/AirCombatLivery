# Install / update Rebel Livery Studio Mobile v0.9.0

This is source, not a precompiled APK. The existing `AirCombatLivery` GitHub repo can continue building ARM64. Preserve important `.livery` projects by exporting them first, especially before uninstalling any previous APK. GitHub debug signing keys can change; signature mismatch requires a compatible signing key or uninstall/reinstall (private data deleted).

## Termux update (existing repository)

Download `Rebel_Livery_Studio_Mobile_v0.9.0.zip` into Downloads. Use your existing clone (adjust directory only if you renamed it):

```bash
cd ~/Rebel_Livery_Studio_Mobile_v0.1.0
git status --short
git pull --ff-only origin main
```

Proceed only if the working tree is clean and pull succeeds. Then:

```bash
unzip -q ~/storage/downloads/Rebel_Livery_Studio_Mobile_v0.9.0.zip -d ~/rebel-update-v090
cp -a ~/rebel-update-v090/Rebel_Livery_Studio_Mobile_v0.9.0/. .
git add -A
git commit -m "Rebel Livery Studio Mobile v0.9.0"
git push origin main
```

Open https://github.com/kody-r/AirCombatLivery/actions and select Build ARM64 Android APK. Download `Rebel-Livery-Studio-Mobile-v0.9.0-arm64-debug` after successful compilation, extract app-debug.apk, install with Android Files. App ID remains `com.rebel.livery.mobile`; versionCode 10. On initial clone use `git clone` or the original upload instructions in INSTALL_v0.4.1.md. Workflow retains `echo "/usr/local/lib/android/sdk/cmdline-tools/latest/bin" >> "$GITHUB_PATH"` (avoids obsolete SDK tools action). GitHub downloads build dependencies; app itself processes offline.

## Local Android Studio build

JDK 17, Android SDK API 35/build-tools 35.0.0, Python 3.12, Gradle 8.9, AGP 8.7.3, Chaquopy 17.2.0. Extract inner project folder. Use Android Studio or `./gradlew :app:assembleDebug` (Windows `gradlew.bat :app:assembleDebug`). Wrapper bootstrap retrieves checksum-verified official JAR if missing; online access needed on first build. Default ARM64 ABI; optional x86_64 emulator via `-Pemulator`. NumPy/Pillow bundled with Python; default SciPy replacement remains. APK expected at `app/build/outputs/apk/debug/app-debug.apk`. See historical INSTALL for more troubleshooting details.

## New rendering controls

From Settings > Rendering Studio, choose a reflection environment, rotation, strength and exposure, then Save interface settings. Begin with Studio, .8, 0 degrees, 1.0, 30 FPS and 75% scale. Bloom and animated emissive preview are off by default. Bloom requires floating-point framebuffer support and is unavailable in low-memory or battery mode. Animation pauses in the background or under reduced motion. Diagnostics shows the selected/fallback path; if the GPU cannot support bloom, ordinary rendering still works. For photo output, Photography > Lighting and composition > Reflection studio lighting / Highlight glow uses a separate CPU approximation. Transparent PNGs never gain exterior glow. These settings do not change the actual GLB textures or project layers.

## Test on phone

Enable airplane mode and import original GLB. Open Special Effects, select Neon Circuit, preview (does not save), then Add effect layer. Bake final, save GLB, compare source. Export Emissive map from Materials and generate collector ZIP from Photography. Try Mirror Gold, Mirror Silver and Oil Slick; inspect the final GLB in a renderer supporting the material extensions. Start Balanced or Lite. Record actual performance and Android/WebView versions. Follow docs/GALAXY_A16_TEST_PLAN.md. The new APK and native UI are not verified in the source build environment.

## Desktop patch

With exact desktop v1.0.0 closed, run `py -3.12 desktop_compat\install_patch.py "C:\path\to\rebel_livery_studio_v1.0.0"`. The installer verifies checksums and keeps the original backups. Original v1.0.0 and prior supported engine patches can be upgraded. This adds bake support only; use baked GLBs in older versions. See desktop_compat/README.md.

## Advanced Skin Workshop

1. Import a GLB, select eligible surfaces, and open **Effects → Advanced Skin Workshop** (expand the panel).
2. Select a primary effect. Choose a relief, depth, frequency and blend. Select up to two optional secondary effects and set their individual weights. The secondary effects are blended sequentially (first, then second).
3. For custom textures choose an image channel, then Import map. Use PNG/JPEG/WebP images up to 1024px and 2 MiB raw per file. Set emissive intensity above zero if an imported emissive map should glow. An imported normal map replaces the generated relief normal for that layer. Roughness and metallic maps use grayscale values; imported maps override that channel.
4. Draw a white illumination mask on the black UV canvas, use Erase to remove selected glow, then tap **Use drawn mask**. Threshold and invert adjust the resulting mask; Import map can also load a mask. UV placement depends on model UVs, not 3D touch picking.
5. Preview a draft before adding or editing the layer; final export uses the existing bake pipeline. Workshop normal and imported PBR maps are capped at 1024px, while base color/emissive maps respect the 512/1024/2048 mobile profiles. If a job exceeds budget, use Lite or Balanced.
6. Enter a skin name, collection and rarity and tap Save collector skin. Load saved designs from the gallery. Export collection saves a `.rebel-skins.json` through the native Android picker. Import collection merges matching collection/name entries and replaces the matching saved design. These files contain settings and embedded map data, not source aircraft. Import only trusted files. Existing effect presets are available separately.
7. Photography Studio → Card layout → Collection rarity generates a rarity-colored card for the current baked model. If multiple active materials have different collection tags, the first tagged material by index determines the card. Export the normal and emissive maps using the existing Materials/asset package wizard.
8. Settings → Rendering Studio: enable animated emissive preview and select Pulse, Plasma, Circuit, Spectrum or Lava. Set speed, direction and intensity. Animation modulates the emissive regions in the viewport; it does not move geometry or export animated textures. Android system power saver, app battery saver, low memory and reduced-motion policy suspend aircraft animation. Animated sphere preview remains a simple pulse.

Back up collector collections separately from `.livery` files. Uninstalling the app deletes both from private storage. APK build and native transfer still require verification on Android.

## Automotive Paint Studio

1. Import an aircraft and select eligible surfaces. Open Automotive Paint Studio from the editing panel or enable Auto paint in Settings > toolbar. The gallery is divided into ten families of ten built-in presets.
2. Choose a paint, then adjust base, undercoat, pearl, flake and up to four shift colors; adjust flake density/size, candy depth, pearl strength, clearcoat coverage, clearcoat gloss, base roughness and orange peel. The preview updates at 128px and 384px; change the sample light angle to inspect highlights.
3. Select a graphics layout and correct forward axis (+X for the supplied F-22 test aircraft). Graphics use normalized aircraft coordinates. Independent graphic metallic/roughness maps and color settings are available. Use None on overlapping UV models, or uniquely repack the model on desktop first. Mobile spatial graphics cap is 1024px.
4. Choose Draft aircraft for a noncommitted 512px preview, Save paint layer to commit, or Save & preview. Reopen an automotive layer from Layers > Edit automotive paint; existing opacity, duplicate, delete, reorder and undo remain available.
5. Save a named formula, mark a built-in preset as favorite, and export your saved formulas through Android's document picker. Import `.rebel-paints.json` (up to 1 MiB from UI). Packages contain saved paint formulas, not geometry. Matching formula names replace previous entries.
6. In Settings > Rendering Studio choose Automotive showroom or Classic garage. Orbit the aircraft to see angle-dependent shift and glints; glints are disabled in low-memory and power-saving modes. In Photography select an automotive preset or car-show card style. Export individual baked textures through Materials, or generate a ZIP including GLB, texture maps and card artwork.
7. Export projects, collector collections and automotive formulas separately before uninstalling. The optional desktop v1.0.0 engine patch supports baking the new automotive layers, not the mobile interface or shader. See the test report for limits.

## Hybrid upgrade
Open Automotive Paint Studio, expand Hybrid Livery Workshop, select a starter or enable hybrid manually. For hybrid bakes select Lite or Balanced (512/1024). Use Save formula to retain the combination; portable paint packages include hybrid fields. Older unpatched desktop versions should receive baked GLBs; the included checksum-verified desktop compatibility patch supports hybrid baking.
