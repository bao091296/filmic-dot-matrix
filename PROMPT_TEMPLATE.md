# Layer-1 Cinematic Base Painting Prompt Template

Use this template to generate the **Layer-1 hand-painted base image** before passing it through `render_filmic_dots.py`. Replace every `<PLACEHOLDER>` with your scene specifics.

---

## Prompt Template (English — Best Results for Image Models)

```text
Generate a single vertical portrait painting (aspect ratio 3:4, high resolution) in the nostalgic, hand-painted cinematic style of Studio Ghibli / Makoto Shinkai film background art (soft gouache and watercolor brushwork, atmospheric depth, filmic nostalgic color grading — NO text, NO borders, NO UI, NO pixel/dot filter, NO black comic outlines, NO cartoon/chibi proportions).

Scene & Cinematic Composition (deep 3D perspective, NOT a flat front-facing wall):
- Camera angle: <e.g., low eye-level inside a lived-in wooden cabin at a gentle three-quarter perspective angle looking toward a frosted winter window, creating clear foreground, midground, and background depth>.
- FOREGROUND FRAMING: <e.g., lush, organic, asymmetrical pine boughs / overhanging willow branches entering naturally from the right and top-right edge to frame the shot>.
- MIDGROUND HERO ACTION (all interacting subjects grounded on the exact same floor plane):
  - <Hero character: realistic painterly proportions, natural pose, zero black outlines, strong color separation from the surface beneath it>.
  - <Hero motion object: e.g., hanging glass bauble / wooden swing / wind chime at exact physical reach height, accompanied by natural matching-scale environmental details so nothing feels lonely or oversized>.
- SECONDARY MIDGROUND ELEMENT (perspective-angled): <e.g., rustic stone fireplace recessed into the angled left wall with organic crackling logs>.
- BACKGROUND DEPTH: <e.g., tall wooden-mullioned frosted window overlooking a quiet twilight snowy mountain ridge, distant snow-laden pines, subtle snow-heavy roof overhang at the top pane, faint crescent moon>.

Strict Physical Lighting & Nostalgic Filmic Palette:
- Muted, harmonious, nostalgic filmic colors (<list 4–5 cohesive muted colors> — NO garish neon RGB, NO oversaturated plastic candy colors).
- Strictly realistic light sources ONLY:
  1. Primary key light: <exact position & warm/cool color — specify every surface facing it that catches light & specular reflection>.
  2. Secondary rim/fill light: <exact position & color — specify subtle rim highlights and specular direction>.
  3. Shadow discipline: Every surface facing AWAY from the key light (including any light-colored chest/belly fur or far side of foliage) falls naturally into rich, lifted cozy shadows (never pitch-black dead voids, never artificially glowing).
- Subtle nostalgic atmosphere (<e.g., gentle dust motes in warm firelight, fine drifting snow or water sparkles>) without heavy milky fog.
```

---

## Quick QC Checklist After Generating Layer 1

Before running `render_filmic_dots.py`, inspect the raw painting:
- Does the room/landscape have real 3D perspective (angled lines, receding depth)?
- Are all interacting objects on the same depth plane?
- Are there any impossible highlights (light coming from nowhere, glowing shadow-side chest, lit underside of a backlit mountain)?
- Is there ~10% vertical breathing room at the bottom so HUD text won't cover the hero subject's feet/tail?
