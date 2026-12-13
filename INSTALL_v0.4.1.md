# Build and install — Rebel Livery Studio Mobile v0.4.1

## Update an existing AirCombatLivery checkout from Termux

First export/share important `.livery` projects from the installed app. Keep the current APK until the update installs. The application ID remains `com.rebel.livery.mobile`, versionCode increases to 5. GitHub-hosted debug builds may be signed by different debug keys. If Android reports a signature mismatch, do not uninstall until you have exported your projects: uninstalling removes the private app library.

Download the v0.4.1 ZIP to Android Downloads. From Termux:

```bash
cd ~/Rebel_Livery_Studio_Mobile_v0.1.0
git status --short
git pull --ff-only origin main
unzip -q ~/storage/downloads/Rebel_Livery_Studio_Mobile_v0.4.1.zip -d ~/rebel-update-v041
cp -a ~/rebel-update-v041/Rebel_Livery_Studio_Mobile_v0.4.1/. .
git diff --stat
git add -A
git commit -m "Rebel Livery Studio Mobile v0.4.1"
git push origin main
```

Run on a clean checkout; stop if pull fails or if you have uncommitted changes. This copies dotfiles, including the corrected workflow, without replacing `.git`. If the update folder already exists, use a new empty extraction directory. No `git init` or change of remote is necessary. Download the new APK from the successful Actions run. New workflow uses the runner SDK path from the verified v0.1.0 fix, not `setup-android@v3`.

## Material layers, graphics and desktop interchange

Projects remain version 2 `.livery` with the original embedded GLB and source checksum. v0.4.1 retains the v0.4.0 `materialEdit` and v0.3.0 `wearOnly` extensions and adds new pattern and finish names. The optional desktop source patch in `desktop_compat/` supports all three. Older engines may incorrectly rebake these extended layers; use a baked GLB if exchanging with an unpatched desktop or older mobile version. The patch accepts the exact original desktop v1.0.0 engine or the exact v0.3.0/v0.4.0 desktop patch with original backups. Do not overwrite your desktop source manually. Imported base-color and PBR maps are embedded in project layers. Photography presets and backgrounds live in the private app library, not inside `.livery` projects.

Open **Photography** or **Materials** in the aircraft editing panel. Use **Game asset wizard** in Export for ZIP generation. Preview the current committed aircraft, not an uncommitted draft. CPU photography uses approximate diffuse shading; PBR maps are included in the GLB but not physically simulated by the CPU photographer. See README and the device checklist for limits.

## Recommended: GitHub Actions

The ZIP contains Android Studio source, not an APK. The most straightforward way to produce an APK is GitHub Actions.

1. Extract the ZIP. Open the inner `Rebel_Livery_Studio_Mobile_v0.4.1` directory (the one containing `settings.gradle.kts`).
2. Create a GitHub repository. Upload **all** files from that directory, including `.github/workflows/` and `gradle/wrapper/`. If using git from PowerShell:

   ```powershell
   git init
   git add .
   git commit -m "Rebel Livery Studio Mobile v0.4.1"
   git branch -M main
   git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPO.git
   git push -u origin main
   ```

3. In GitHub, go to Actions → Build ARM64 Android APK → Run workflow. Pushes to main/master also start the build. No repository secret is required for the debug APK.
4. Once green, open the run summary and download **Rebel-Livery-Studio-Mobile-v0.4.1-arm64-debug** under Artifacts. Extract the downloaded artifact and copy `app-debug.apk` to the phone.
5. Open it through Files. If Android requests permission to install unknown apps from Files, enable it for that app temporarily, then install. Android may display a warning for a debug-signed APK; only install the artifact you built from this source.
6. Turn off Wi-Fi/mobile data to test true offline operation. The app starts an embedded local server automatically.

The CI also uploads the checksum-verified `gradle-wrapper.jar` separately. Place it in `gradle/wrapper/` if you want to commit the official binary to your repository. **The supplied ZIP contains wrapper scripts/properties and a verified bootstrap script, not the wrapper JAR** (network access was unavailable during artifact creation). On the first online build, bootstrap_wrapper.py downloads the exact official Gradle 8.9 wrapper JAR and checks its published SHA-256; the wrapper then downloads and verifies the Gradle distribution. Do not substitute an untrusted wrapper JAR.

## Local Windows / Android Studio build

- JDK 17 (Android Studio's embedded JDK may work if it is version 17; set JAVA_HOME accordingly).
- Python 3.12 on PATH (`py -3.12 --version`).
- Android Studio with Android SDK Platform 35 and Build Tools 35.0.0.
- Internet for first build; several native Python dependencies are downloaded by Gradle.

Open PowerShell in the project directory:

```powershell
py -3.12 scripts\bootstrap_wrapper.py
.\gradlew.bat --version
.\gradlew.bat :app:assembleDebug
```

Open this same project directory in Android Studio and Sync Project with Gradle Files. The expected APK is `app\build\outputs\apk\debug\app-debug.apk`.

For Linux, use `chmod +x gradlew`, then `./gradlew :app:assembleDebug`.

If Gradle cannot locate Python, make sure the Python 3.12 executable is on PATH. Chaquopy requires a matching host Python major/minor version. The root build selects AGP 8.7.3, Kotlin 2.0.21, Gradle 8.9, Chaquopy 17.2.0, Android API 24 minimum and target/compile SDK 35. Dependencies are NumPy 1.26.2 and Pillow 11.0.0. SciPy fallback is built in; do not add an incompatible SciPy requirement.

## Test on Galaxy A16

1. Verify device ABI with `adb shell getprop ro.product.cpu.abilist`; this release is ARM64-only by default. Update Android System WebView before testing. API 24 is the declared minimum; current WebView is required for modern JavaScript and WebGL2.
2. Optional USB install: `adb install -r app/build/outputs/apk/debug/app-debug.apk`. Enable Developer Options and USB Debugging first. Keep a copy of existing project files outside app storage.
3. Start in Balanced (1024px) if offered, otherwise Lite (512px). Performance (2048px) is only offered with enough detected memory. The selected profile can be temporarily clamped at bake time.
4. Import a small GLB, verify one-finger orbit, two-finger zoom and pan, rotate the sample, switch lighting, choose a pattern and custom colors. Select surfaces, bake, inspect cockpit/landing gear, save and reopen the exported GLB in a desktop viewer.
5. Test cancel during baking, rotate the phone, reopen the app, import a desktop `.livery`, save and reopen a project, and share a GLB. See `docs/GALAXY_A16_TEST_PLAN.md` for the acceptance checklist.

### Storage and performance

App data lives in private `filesDir/studio`. Committed project revisions persist until you clear app data or uninstall. A bake result is session-only; save/export it to a location outside the app to keep it. Original imported files are read-only. App backgrounding may allow Android to kill the process, so keep the app open for exports. Exports have cooperative cancellation checkpoints; a long native calculation might not interrupt immediately. Memory caps are conservative heuristics, not a guarantee against low-memory kills.

The default debug keystore is ephemeral on GitHub-hosted runners. A future build may have a different signing certificate; if Android rejects an upgrade due to signature mismatch, **export all important .livery projects before uninstalling**. For routine upgrades, use a consistent private signing key and securely configure signing outside the repository. The source does not include release signing credentials.

## Tests

Host regression tests (including desktop engine compatibility):

```powershell
py -3.12 -m pip install -r requirements-test.txt
$env:REBEL_NUMPY_ONLY='1'
$env:F22_TEST_GLB='C:\path\to\your\original\f-22.glb'
py -3.12 -m pytest -q
```

The external F-22 fixture is optional; real-model tests skip if absent. The model is not redistributed in the source ZIP. Node.js is required by the inherited sample-renderer test. The Android build workflow runs the tests with the NumPy fallback; its host test dependencies include SciPy only to compare outputs and test inherited behavior.

Optional Chromium test (requires Playwright and a Chromium installation):

```powershell
py -3.12 -m pip install playwright
py -3.12 -m playwright install chromium
py -3.12 tests\mobile_browser_smoke.py
```

Optional on-device instrumentation (ARM64 device connected):

```powershell
.\gradlew.bat :app:connectedDebugAndroidTest
```

For an x86_64 Android emulator build use `-Pemulator`, or manually run **Android emulator runtime smoke** in GitHub Actions. Emulator smoke does not replace physical ARM64/A16 testing. The runtime test starts embedded Python, checks authentication, and verifies the WebView home screen initializes. It also imports a bundled synthetic test GLB, applies a material layer, renders a PNG and checks source preservation.

## Troubleshooting

- Engine startup fails: inspect `adb logcat` for Python or native-library errors; verify ARM64 ABI and compatible wheel support. Some 16 KiB-page devices may require rebuilt native wheels; the public CPython 3.12 wheels have not been validated here on such devices.
- `Private application session required`: restart the app and check WebView cookie behavior. Do not expose the local server to the network.
- No GPU preview: try an updated WebView; CPU fallback may be slow. The bake engine does not require WebGL.
- Bake fails or Android kills the process: use Lite and a smaller GLB, close memory-heavy apps, reopen saved revisions. Imported originals are not modified.
- UV overlap or incorrect markings: disable markings, use UV projection or repair UVs in desktop Rebel Livery Studio. Confirm nose direction manually.
