# Layer-1 Base Plate Prompt Templates (`PROMPT_TEMPLATE.md` — v2.0)

Use these templates to generate the **Layer-1 photographic or painterly base plates** before running them through `filmic_dot_matrix`.

---

## Template A — 35mm Kodak Portra 400 Nature Lakeside / Landscape (Recommended for Relaxing Loops!)

Best for serene, luminous, non-childish nature loops (lakes, rivers, cherry-blossom canals, beaches, autumn parks, snowy winter pines).

```text
35mm film photograph shot on Kodak Portra 400, natural golden-hour daylight, crisp atmospheric depth, luminous vivid yet natural filmic colors, subtle organic film grain — NO text, NO borders, NO UI, NO pixel/dot filter, NO cartoon/storybook look, NO miniature cabins or jagged triangle mountains.

Composition (vertical 3:4 portrait, calm eye-level viewpoint):
- FOREGROUND RIGHT FRAMING: A mature <tree species, e.g., white silver birch / weeping willow / cherry blossom> trunk rising naturally along the right edge (occupying ~12-15% of right margin), with organic gnarled wooden boughs arching left across the top sky.
- HANGING HERO ELEMENT: A single <hanging object, e.g., weathered antique brass lantern / wooden wind chime / woven swing> hanging calmly from a lower right-side bough at mid-upper height, clearly separated against open water behind it.
- MIDGROUND WATER: Wide tranquil lake/river surface from horizon (y ≈ 48%) down to foreground shore (y ≈ 85%), reflecting clear sky and <seasonal light>, crisp clear turquoise/teal water (NO muddy fog).
- SKY & REAL LIGHT SOURCE: Bright <season> sky with a visible soft sun glow at upper-left (x ≈ 15%, y ≈ 22%) shining through an airy opening in the upper branches, casting luminous white-gold reflections directly beneath it on the water.
- FAR HORIZON: Soft, low, naturally undulating distant wooded shoreline across the lake (NO symmetrical hills, NO repetitive peaks).
- FOREGROUND SHORE BANK (bottom 15%): Natural lakeside pebbles/mossy earth bank with delicate wild shore grasses, leaving clean visual breathing room near the bottom.
```

---

## Template B — Multi-Season Pixel-Aligned Plate Series (Spring → Summer → Autumn → Winter)

When generating 4 seasonal plates for a time-lapse loop, **always pass the first approved plate as the structural reference** and explicitly lock geometry:

```text
Keep the EXACT same camera position, horizon line (y ≈ 48.6%), birch trunk position along the right edge, hanging lantern position and size, and foreground pebble shoreline curve as the reference image — ONLY transform the season to <SEASON>:
- SPRING: Fresh bright pastel-green leaves with delicate pink/white blossoms, bright aqua sunlit water, blooming spring wildflowers on the pebble bank.
- SUMMER: Deeper lush emerald canopy, strong radiant golden sunlight shining through upper-left canopy opening, jewel-teal water with crisp shimmering sunlit glare.
- AUTUMN: Warm amber-peach golden-hour sunset, golden & orange birch leaves thinning on branches, fallen amber leaves scattered across the pebble shoreline, antique brass lantern gently glowing warm inside.
- WINTER CHRISTMAS: Crisp pastel glacier-blue winter sky, bare dark frosted birch twigs, a real matte red-and-white striped Christmas ribbon wrapped spirally around the birch trunk and lower bough, the hanging lantern transformed into a festive crimson-red and antique-gold Christmas lantern burning warmly inside, lake frozen into smooth glacier-blue ice, snow blanketing the pebble shoreline. Keep scale realistic (NO tiny skaters or people on the ice).
```

---

## Template C — Painterly Cozy Interior (Ghibli / Shinkai Gouache Style)

Best for cozy indoor scenes (fireplace, rain on window, desk lamp, winter cabin):

```text
Single vertical 3:4 painting in nostalgic Studio Ghibli / Makoto Shinkai gouache film background art style (lineless painterly brushwork, deep 1-point or 2-point 3D perspective, NO flat front-facing dollhouse wall, NO black comic outlines, NO cartoon/chibi proportions, NO text or UI).

- Foreground framing on right/top edge for natural depth.
- All interacting subjects grounded on the exact same floor/depth plane.
- Strict physical lighting: define exact key light & rim light positions; EVERY surface facing away from the key light (including pale fur/snow/fabric) falls naturally into lifted cozy shadows; glossy specular highlights strictly match real light directions.
- Color separation between warm subject and cool/deep background without black outlines.
```
