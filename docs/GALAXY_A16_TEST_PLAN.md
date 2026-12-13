# Physical-device acceptance plan

Target: Samsung Galaxy A16, actual RAM/storage variant recorded, ARM64 ABI, Android version and System WebView version recorded. This checklist is **unexecuted** until a real APK is compiled and tested. Use airplane mode (Wi-Fi off) after installation.

| ID | Test | Acceptance |
|---|---|---|
| A01 | Cold launch | Python loads, native libraries resolve, UI shows Ready within a reasonable measured time, no external network |
| A02 | Import through Files | Valid GLB selected with SAF, source bytes unchanged, invalid file rejected |
| A03 | Preview | Orbit, pinch zoom, pan; top/side/front views; fullscreen and back navigation |
| A04 | Camo gallery | 52 patterns searchable; signature list contains 20; 50 palettes; 12 catalog finishes plus legacy options |
| A05 | Draft | Preview sphere/cylinder/panel under six lights; Cancel leaves committed aircraft unchanged |
| A06 | Multi-material | Explicitly select two material groups and verify separately modeled canopy, radome, gear remain unchanged |
| A07 | Bake | Balanced 1024px or Lite if memory-constrained; export GLB and inspect in desktop app; compare source SHA-256 |
| A08 | Cancel | Cancel running bake; no completed partial GLB; committed project remains recoverable |
| A09 | Persist | Force-stop after applying design; reopen and restore last committed project; rebake |
| A10 | Desktop interchange | Import v2 .livery with embedded source, verify checksum and layer data; export .livery and load in desktop |
| A11 | Save/share | Save GLB via SAF to Downloads; share via Android chooser; cancel both actions cleanly |
| A12 | Rotation | Portrait/landscape/tablet emulator layout; camera and dialogs usable, controls within viewport |
| A13 | Memory | Repeated 512px/1024px bakes and 2048px only if offered; record duration, peak RSS via `adb shell dumpsys meminfo com.rebel.livery.mobile`, UI responsiveness and battery/thermal behavior |
| A14 | Low memory | Confirm profile clamped, oversized source rejected, project revision still present after low-memory kill |
| A15 | Offline/privacy | No external navigation or remote fetch; unauthenticated loopback request returns 403 |
| A16 | Large model | Try progressively larger supported GLBs, stop on memory or stability warning; record exact model limits |
| A17 | 16 KiB pages | `adb shell getconf PAGE_SIZE`; if 16384, verify runtime import of NumPy/Pillow and inspect APK native alignment before declaring compatibility |

Record screenshots, device version, app logcat, job time and outcomes in a local test log. Do not mark the Android build production-ready until A01–A12 pass on the physical device.
