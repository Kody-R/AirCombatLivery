# Install / update Rebel Livery Studio Mobile v0.6.0

This is source, not a precompiled APK. The existing `AirCombatLivery` GitHub repo can continue building ARM64. Preserve important `.livery` projects by exporting them first, especially before uninstalling any previous APK. GitHub debug signing keys can change; signature mismatch requires a compatible signing key or uninstall/reinstall (private data deleted).

## Termux update (existing repository)

Download `Rebel_Livery_Studio_Mobile_v0.6.0.zip` into Downloads. Use your existing clone (adjust directory only if you renamed it):

```bash
cd ~/Rebel_Livery_Studio_Mobile_v0.1.0
git status --short
git pull --ff-only origin main
```

Proceed only if the working tree is clean and pull succeeds. Then:

```bash
unzip -q ~/storage/downloads/Rebel_Livery_Studio_Mobile_v0.6.0.zip -d ~/rebel-update-v060
cp -a ~/rebel-update-v060/Rebel_Livery_Studio_Mobile_v0.6.0/. .
git add -A
git commit -m "Rebel Livery Studio Mobile v0.6.0"
git push origin main
```

Open https://github.com/kody-r/AirCombatLivery/actions and select Build ARM64 Android APK. Download `Rebel-Livery-Studio-Mobile-v0.6.0-arm64-debug` after successful compilation, extract app-debug.apk, install with Android Files. App ID remains `com.rebel.livery.mobile`; versionCode 7. On initial clone use `git clone` or the original upload instructions in INSTALL_v0.4.1.md. Workflow retains `echo "/usr/local/lib/android/sdk/cmdline-tools/latest/bin" >> "$GITHUB_PATH"` (avoids obsolete SDK tools action). GitHub downloads build dependencies; app itself processes offline.

## Local Android Studio build

JDK 17, Android SDK API 35/build-tools 35.0.0, Python 3.12, Gradle 8.9, AGP 8.7.3, Chaquopy 17.2.0. Extract inner project folder. Use Android Studio or `./gradlew :app:assembleDebug` (Windows `gradlew.bat :app:assembleDebug`). Wrapper bootstrap retrieves checksum-verified official JAR if missing; online access needed on first build. Default ARM64 ABI; optional x86_64 emulator via `-Pemulator`. NumPy/Pillow bundled with Python; default SciPy replacement remains. APK expected at `app/build/outputs/apk/debug/app-debug.apk`. See historical INSTALL for more troubleshooting details.

## New rendering controls

From Settings > Rendering Studio, choose a reflection environment, rotation, strength and exposure, then Save interface settings. Begin with Studio, .8, 0 degrees, 1.0, 30 FPS and 75% scale. Bloom and animated emissive preview are off by default. Bloom requires floating-point framebuffer support and is unavailable in low-memory or battery mode. Animation pauses in the background or under reduced motion. Diagnostics shows the selected/fallback path; if the GPU cannot support bloom, ordinary rendering still works. For photo output, Photography > Lighting and composition > Reflection studio lighting / Highlight glow uses a separate CPU approximation. Transparent PNGs never gain exterior glow. These settings do not change the actual GLB textures or project layers.

## Test on phone

Enable airplane mode and import original GLB. Open Special Effects, select Neon Circuit, preview (does not save), then Add effect layer. Bake final, save GLB, compare source. Export Emissive map from Materials and generate collector ZIP from Photography. Try Mirror Gold, Mirror Silver and Oil Slick; inspect the final GLB in a renderer supporting the material extensions. Start Balanced or Lite. Record actual performance and Android/WebView versions. Follow docs/GALAXY_A16_TEST_PLAN.md. The new APK and native UI are not verified in the source build environment.

## Desktop patch

With exact desktop v1.0.0 closed, run `py -3.12 desktop_compat\install_patch.py "C:\path\to\rebel_livery_studio_v1.0.0"`. The installer verifies checksums and keeps the original backups. Original v1.0.0 and prior supported engine patches can be upgraded. This adds bake support only; use baked GLBs in older versions. See desktop_compat/README.md.
