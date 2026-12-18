# Agent Instructions — Filmic Dot-Matrix Pipeline

When creating any new vertical (9:16) nostalgic circular dot-matrix image or loop video in this style:

1. **Read `RULES.md` completely first** before designing or writing code. Every rule in `RULES.md` was derived from real production iterations and QC critiques.
2. **Never use pure math primitives (SDF/Canvas/Three.js cones & ovals)** to sculpt complex organic scenes or characters. Always follow the **2-layer pipeline**:
   - **Layer 1**: Generate or paint a rich, lineless, Ghibli/Shinkai-quality cinematic base image with true 3D perspective, foreground framing, nostalgic filmic palette, and physically consistent lighting using `PROMPT_TEMPLATE.md`.
   - **Layer 2**: Process the base image through `render_filmic_dots.py` (`pixelSize = 8`, `radius = 4.0px`, `135×162` solid circles with ~24% soft local gap halation and surgical 1–2 dot sparkles).
3. **Mandatory Still-First Gate**: Generate and get explicit user approval on **ONE single still image** before building any 30fps animation or rendering a full video.
4. **Self-QC Every Still Before Presenting**: Visually inspect the rendered PNG and verify:
   - True 3D perspective (no flat 2D wall elevation).
   - Shared floor plane for interacting subjects.
   - Zero black comic outlines on characters.
   - Shadow-facing chest/belly/sides are darker than key-lit sides (never glowing white fur!).
   - Glossy reflections match real light source directions.
   - Subtle 1–2 dot sparkles (no harsh LED bloom blobs) and clean breathing room above bottom HUD text.
