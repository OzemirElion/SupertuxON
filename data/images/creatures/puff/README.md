# Puff — animation prototype 01

Original Atlantic puffin character, based on the approved SupertuxON character concept. This pack is work in progress: do not enable the character in the catalog yet.

- `small/`: 64×64 RGBA canvases; 32×32 sprite hitbox at (16, 26), ground at y=58.
- `big/`: 64×88 RGBA canvases; 32×64 sprite hitbox at (16, 14), ground at y=78.
- Stand: one frame per size.
- Walk: four frames per size, provisional 12 FPS.
- Left-facing actions use the engine's mirror feature.
- All ten images were extracted from one original, transparent generated animation sheet; all use the same 16% scale. Alpha bounds and frame baselines were verified locally. The foot cycle is an initial draft and may need animation refinement.

The manifest covers eight action names. It intentionally does not alias missing gameplay states to these poses. Jump, fall, run, idle variations, swim, climb, power-ups, transformations and specials remain to be produced. No changes to Tux assets or gameplay logic are required for this draft.
