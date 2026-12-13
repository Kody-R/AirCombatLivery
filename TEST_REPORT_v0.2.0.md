# v0.2.0 test report

Foundation: exact v0.1.0 Android source ZIP. Desktop engine version 1.0.0 remains. Tested using host Python with REBEL_NUMPY_ONLY=1 and F22_TEST_GLB set to the supplied original F-22 GLB. The source aircraft is not distributed with the project.

## Results

- 256 distinct pytest cases collected (248 inherited, 8 new).
- Mobile suite: 20 passed, 12.14 seconds (includes real F-22 export, existing numerical fallback tests, and eight new mobile tests).
- Production/release/reliability/workspace subset: 38 passed in 4.34 seconds, clean exit.
- Complementary subset: pytest printed 218 passed in 32.78 seconds; host command wrapper subsequently timed out rather than returning a clean process exit. This includes the mobile suite. Thus all 256 test assertions reported pass across the two disjoint subsets, but a clean single full-suite exit was not established.
- JavaScript ES module syntax and HTML ID consistency: passed.
- Chromium browser smoke: blocked at initial navigation by ERR_BLOCKED_BY_ADMINISTRATOR, so no UI interaction was verified in Chromium.
- Android SDK / Gradle not available here; new APK not compiled, Kotlin and Android instrumentation not executed. v0.1.0 build success was reported by the user, not a v0.2.0 compilation result.

New coverage: persistent favorites, presets and interface preferences; append/duplicate/reorder/opacity/visibility/delete; undo/redo and recovery; deletion of final layer; hidden-only project restoration; draft export isolation and source preservation; surface selection PNG and cache counters; repeated draft cache reuse; HTML ID contract.

## Reproduce

```
python -m pip install -r requirements-test.txt
REBEL_NUMPY_ONLY=1 python -m pytest -q
```

Set `F22_TEST_GLB` to a local original GLB to include real aircraft tests; otherwise optional tests skip. For browser tests install Playwright and Chromium and use `python tests/mobile_browser_smoke.py`. GitHub Actions has a separate optional Android emulator workflow. Device acceptance plan in docs/GALAXY_A16_TEST_PLAN.md. Do not declare physical Android performance verified until those tests run.
