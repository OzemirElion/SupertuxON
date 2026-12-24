# Puff — animation prototype 02

Original Atlantic puffin character, based on the approved SupertuxON character concept. This pack is work in progress: do not enable the character in the catalog yet.

- `small/`: 64×64 RGBA canvases; 32×32 sprite hitbox at (16, 26), ground at y=58.
- `big/`: 64×88 RGBA canvases; 32×64 sprite hitbox at (16, 14), ground at y=78.
- Stand: one frame per size.
- Walk: four frames per size, provisional 12 FPS.
- Run: four frames per size, provisional 15 FPS.
- Jump and fall: one provisional pose each per size, one animation loop; the complete transition sequences are still pending.
- Left-facing actions use engine mirroring.

Original transparent art sheets were sliced into PNG frames. The first sheet used 16% scaling; the second used 18% to match its different source resolution and preserve the standing character's dimensions. Grounded frames use the same baseline; jump/fall frames use a body-aligned anchor. RGBA, canvas, opaque bounds, filenames, mirror sources and manifest action names have been checked. The 22 PNGs and 20 action names are an initial prototype; foot cycles, alignment, and animation timings require in-engine refinement.

Idle variations, skid, kick, crawl, slide, swim, climb, death, power-ups, transformations and specials remain to be produced. The draft intentionally does not alias missing gameplay states to unrelated poses. No changes to Tux assets or gameplay logic are required.
