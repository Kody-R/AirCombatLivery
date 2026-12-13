# Rebel Livery Studio Mobile v0.7.0 — Advanced Skin Workshop

Built from the v0.6.0 source ZIP, retaining the Android app ID `com.rebel.livery.mobile`, private `studio` storage, version 2 `.livery` project format, 68 patterns, 78 palettes, 50 appearance presets, 15 finishes, 30 effect presets, 39 marking generators, and existing rendering and graphics functions. Android versionCode 8. No new runtime package dependencies. See README_v0.6.0.md for the lighting/bloom pipeline and prior release documentation for other tools.

## Workshop features

Open Effects and expand Advanced Skin Workshop. Ten procedural relief textures: embossed metal, raised engraving, recessed engraving, woven carbon fiber, forged carbon, layered Damascus, brushed titanium, hammered metal, metal flake, crystalline. These are original decorative procedural approximations, not physical materials or actual geometry. Depth, surface blend and frequency adjust the appearance; tangent-space RGB normal maps provide relief for compatible renderers. Base color blends are sequential with independent weights for up to two secondary effects; material scalars and emissive maps use the same blend order, an approximation rather than physical radiance compositing. Import normal, metallic, roughness, emissive, or illumination mask images. Use the 256px touch-drawn UV mask canvas with brush/erase, threshold and inversion, and selective glow tint. Imported normals replace generated normals; custom map channels override corresponding scalar/map channels. Map UVs follow the baked base-color channel. Last enabled special-effect layer supplies material-wide map overrides, which do not blend with preexisting normal/MR maps by layer opacity. Base-color blending retains prior paint and alpha.

## Preview and animation

Settings > Rendering Studio provides Pulse, Plasma, Circuit, Spectrum and Lava animation modes with speed .1–3, direction -180°–180°, and intensity 0–1. They modulate/tint existing emissive regions using UV-space waves (Pulse uses a global intensity oscillation). They do not create independently moving textures or modify exported GLB animation. System power saver, app battery mode, low-memory mode, background visibility and reduced motion suspend animation; GPU bloom is also disabled in power-saving/low-memory modes. Effects sample preview uses approximate relief lighting; CPU photography continues using approximate triangle normals/material scalars. Full normal/MR rendering is supported in the GPU viewer and compatible external renderers, not the offline CPU photography path. Android hardware support varies.

## Collector collections

Six user-assigned rarity levels (Common, Uncommon, Rare, Epic, Legendary, Mythic). Save named skins in named collections, load from visual thumbnails, filter by collection, delete individual skins, export `.rebel-skins.json` through Android SAF and import/merge portable files. Matching collection + name entries replace the previous saved preset. Up to 64 saved skins or 8 MiB JSON total; no aircraft geometry included. A separate effect preset library remains available. Collection-style cards use the first tagged active material (by material index) and rarity accent color; optional card style is supported by existing export wizard. Export your collections before uninstalling.

## Mobile safeguards

Relief generation uses 128-row tiles; normal maps and imported material maps capped at 1024px, base color and emissive use current device profile. Combined workshop map data limited to 4 MiB encoded per effect, 8 MiB per project, 12 MiB effect library, and 3 MiB encoded per image (UI file limit 2 MiB). Relief generation, compositing and encoding have cooperative checkpoints. Existing 32 MiB estimated texture output budget includes extra workshop maps; this is an estimate, not a peak RAM guarantee. Persistent effect-preview cache 16 MiB; 512px draft cache retains 64 MiB limit. Original source files and geometry remain untouched and eligible surface validation is used by mobile endpoints.

## Build / install / desktop

See INSTALL.md for Termux commands and build details. GitHub Actions continues using the tested SDK path setup. Android APK compilation and on-device tests are not performed here. Desktop engine compatibility patch for exact v1.0.0 accepts supported older patches; it bakes workshop layers but does not port mobile UI, animation or collector library. Baked GLBs are the appropriate interchange for other tools. See desktop_compat/README.md and TEST_REPORT.md.

## Actual sample sheets

- `docs/workshop_samples/Rebel_v070_Surface_Workshop.png`: base color, tangent-space normal and approximate lit sample for each relief type.
- `docs/workshop_samples/Rebel_v070_Collector_Combinations.png`: six generated combinations; color and emissive maps (black indicates no emission).
- Regenerate with `python scripts/workshop_samples.py` using the project test dependencies. All prior sample sheets retained. See ATTRIBUTION.md for the original aircraft demonstration license.
