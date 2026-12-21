# Agent Instructions — `filmic-dot-matrix` v2.0 Production Pipeline

When asked to create ANY relaxing loop video or still image in this circular dot-matrix / ASCII-pixel style (9:16 Reels/TikTok OR 16:9 YouTube):

1. **Read `RULES.md` and ALL 4 files in `docs/` BEFORE designing or writing code**:
   - `docs/01_VISUAL_AND_COLOR_RULES.md`
   - `docs/02_MOTION_AND_PHYSICS_RULES.md`
   - `docs/03_OPTICS_AND_LAYOUT_RULES.md`
   - `docs/04_NATURE_AUDIO_AND_QC_GATES.md`
2. **Reuse the `filmic_dot_matrix` Python package directly** instead of rewriting boilerplate from scratch:
   - `DotMatrixRenderer`, `tone_grade_grid`, `composite_hero_rgba` (`filmic_dot_matrix.optics`)
   - `WaterEngine`, `make_anisotropic_fbm` (`filmic_dot_matrix.water`)
   - `RigidPendulum`, `BirchCanopyEngine`, `ShoreGrassEngine`, `PerPixelTransitions` (`filmic_dot_matrix.physics`)
   - `ForegroundWeatherEngine` (`filmic_dot_matrix.weather`)
   - `CodePanelRenderer`, `extend_panorama_non_mirrored` (`filmic_dot_matrix.layout`)
   - `NatureAudioEngine` (`filmic_dot_matrix.audio`)
   - `VideoExporter`, `save_qc_sheet` (`filmic_dot_matrix.video`)
3. **Never violate the Non-Negotiables**:
   - **0% `cv2.remap`** on sky, branches, grass, or water.
   - **ZERO rectangular cutout boxes** around moving heroes (always render full live water first, then premul-alpha composite foreground RGBA heroes on top).
   - **ZERO full-frame ghostly crossfades** during seasonal/mood transitions (always transition per-pixel using dot-quantized waves/FBM thresholds).
   - **Restrained 1x1 sparkles** (~150 for 9:16, ~195 for 16:9, concentrated along the sun path) + **foreground weather applied AFTER water/ice** so snow/leaves are never erased or drowned out.
   - **Pure organic nature audio** by default (zero synth pads/music/percussive clicks; use `-c:v copy` remux if only tuning audio).
   - **16:9 YouTube full-bleed (`1920×1080`, `240×135`)**: exact 1:1 circular dots, zero code/HUD, non-mirrored panoramic extension, sun & ice sheen strictly aligned to the real sun position.
4. **Enforce All 3 Mandatory QC Gates**:
   - Gate 1: Approve ONE still image first before animating.
   - Gate 2: Inspect a 2×2 `--keyframes` contact sheet (~2s) visually before running a 720-frame render.
   - Gate 3: Probe with `ffprobe`, watch & listen to the final MP4 directly, and delete all temporary `.wav` / QC PNGs when finished.
