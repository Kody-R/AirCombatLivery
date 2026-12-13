# Optional compatibility patch for desktop Rebel Livery Studio v1.0.0

Use this only on the exact desktop v1.0.0 **source** project (not an installed executable), with the desktop application closed. It adds independent material-map layers, the independent weather overlay and new wear parameters while retaining the original desktop SciPy backend. It does not change source models, projects, presets, or existing desktop layer schemas.

Back up the desktop project directory. From this mobile source folder, run:

```powershell
py -3.12 desktop_compat\install_patch.py "C:\path\to\rebel_livery_studio_v1.0.0"
```

Linux: `python3 desktop_compat/install_patch.py /path/to/rebel_livery_studio_v1.0.0`.

The script checks the hashes of both original files (or the exact v0.3.0 patch, with the original backups present) before making changes, verifies patch payload hashes and saves `.py.v100-backup` copies. Restart desktop studio after patching. Restore original files from the backups if desired (with the app closed). The script will reject unknown/modified engine files. It is not a Windows installer or automatic update.

Desktop engine support for `materialEdit` and `wearOnly` is necessary for accurate rebaking of mobile 0.3.0 projects. Existing desktop UI can open the v2 project, but the full six-control mobile weather editor is not added to the desktop UI. Preserve the weather layers; don't convert them into ordinary paint. Use mobile to edit the extra wear parameters, and inspect any cross-device export visually. The two engines may differ slightly in UV padding due to SciPy vs NumPy numerical backend. For maximum interoperability without a patch, export a baked GLB rather than rebaking a new weather-layer project on an older engine.

For mobile 0.4.0 material layers, base-color edits and PBR channel overrides are interpreted by the updated engine. The desktop graphics UI is not extended to edit these special mobile layers. Preserve them as authored or use baked GLBs. Older desktop/mobile engines can misinterpret them as ordinary paint.
