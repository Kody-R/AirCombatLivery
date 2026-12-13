# v0.4.0 catalog audit and v0.4.1 corrective decisions

## Scope
The exact mobile v0.4.0 source archive was opened. All 50 palettes and 52 generators were enumerated; no source GLB was changed. 50 palettes compared using unweighted Euclidean CIELAB (Delta E76), matching equal-size palettes by optimal minimum-cost assignment. This is not a color accuracy measurement or a measure of rendered area coverage. No exact HEX value collisions across different named palettes were found.

| Pair | Mean matched Delta E76 |
|---|---:|
| Stealth / Blackout | 1.10 |
| Alpine Stone / Concrete | 2.42 |
| Urban Night / Gunmetal | 2.66 |
| North Atlantic / Slate | 3.41 |
| Blackout / Graphite | 3.65 |
| Pine Forest / Swamp | 3.76 |
| Glacier / Ice Storm | 4.12 |
| Low visibility / Silver Shadow | 4.13 |
| Polar Night / Storm Front | 4.31 |
| Desert / Sahara | 4.49 |

Pattern similarity: 128x128 neutral grayscale swatches at rotation 0, scale 69, Original finish, seeds 42/97/211. Average spatial Pearson correlation excludes constant Solid. Correlation is not a perceptual similarity score and may miss visually similar patterns when displaced or rotated. Legacy patterns remain unchanged.

| Pair | Mean correlation |
|---|---:|
| Flecktarn / Micro Digital | 0.975 |
| Stormcloud / Spray Paint | 0.952 |
| Splinter / Geometric | 0.907 |
| Marshland / Stormcloud | 0.892 |
| Tundra / Spray Paint | 0.886 |
| Hexagonal / Mosaic | 0.859 |

## Decisions
1. Preserve all names/definitions and add Related / legacy navigation rather than changing existing project appearance. Recommended excludes selected similar entries. Users may still select every old palette and pattern.
2. Add Flecktarn Clusters (clustered spots), Spray Stencil (large sprayed zones and fine edge flecks), Angular Splinter (diagonal triangular pieces) and Honeycomb Armor (explicit cell boundaries). Add 12 original artistic structures; one-seed 128x128 grayscale comparison of new patterns found maximum pairwise correlation about 0.335 on NumPy backend. This is a limited objective check, not a universal uniqueness guarantee. Some variants intentionally share a pattern with a different palette.
3. Add 20 vivid palettes in Neon & cyber, Elemental & cosmic, Graphic & collector groups, and 8 premium metallic palettes. Solid uses first color, Two tone uses two (legacy behavior). Pure color strips in gallery isolate the palette from procedural pattern/lighting effects.
4. Add 20 complete game-inspired appearances and 10 metallic appearances; retain military defaults. Plating uses explicit PBR factors, not just yellow or gray color. Brushed is roughness-based, not anisotropic grain. Renderer is approximate; true mirror reflections require a suitable external PBR lighting environment. Original mesh/material protection and independent layer semantics retained.
5. Keep the gallery lightweight: paginated pattern/signature thumbnails; color chips have no image generation jobs. On-device build and UI verification still required.

See tests/legacy_catalog_v040.json for the preserved legacy definition snapshot and docs/audit/ for generated swatches and full quantitative audit results. `scripts/audit_catalog.py` reproduces measurements for the current catalogue with host NumPy, SciPy and Pillow. The supplied legacy measurements were generated from v0.4.0, not the expanded catalogue.
