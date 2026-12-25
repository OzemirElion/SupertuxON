# Puff — playable animation prototype 03

**Experimental in-development art.** Puff is selectable in the development branch, provided its sprite passes the engine's load and action-coverage checks. This is the first complete static animation contract, not a final polished animation release.

- All 266 action names covered: 46 direct, 44 mirrored, 176 cloned.
- Legacy walking PNGs not loaded by the game were removed. The original Small Puff `small/walk-0.png` is retained as a required source for `build_puff_master.py`. The remaining active sprite assets are kept until the user's approved personalized collection is promoted to the game data.
- Small vertical canvas 64×64, hitbox reference (16,26,32,32), ground y=58.
- Big vertical canvas 64×88, hitbox reference (16,14,32,64), ground y=78.
- Horizontal canvas 96×64, centered hitbox reference (32,16,32,32).
- Grounded, aerial, water and low poses have aligned canvases; engine native horizontal mirroring creates left-facing actions. Right/left frame rates are explicit and equal.
- Small and Big use original Puff artwork. Fire, Ice, Air and Earth clone Big animation sequences and use existing bonus tint. Earth-stone has its own stone artwork.
- Growth, swimming growth, climbing growth and sliding growth have finite multi-frame transitions. All artwork uses only the original Puff concept; no Tux artwork is included.

Run the static validator from the project root:
```
python docs/supertuxon/validate_puff_assets.py
```
It checks required action names, dependencies, PNG headers, atlas region bounds, canvas dimensions, hitboxes and finite growth transitions. Python 3.9 or newer is required. The validator is not a replacement for gameplay tests.

Several actions are single poses or short placeholder cycles, and some movement proportions/anchors need visual testing in the running game. In particular: backflip has two key poses, jump/fall have short transitions, slide/float/kick/skid need refinement. The revised walk and climb cycles still require in-game verification. Individual power-up costumes, sound changes and worldmap avatar art are out of this prototype's scope.

## Revision 04 — walking and rope climbing

Windows gameplay feedback identified an incomplete alternating walking gait and a climb pose that looked static/jump-like. Both Small and Big now use eight distinct walking frames at 16 FPS; the near and far webbed feet exchange leading/support roles. Running is unchanged. For climbing, Puff faces the rope (back view) with two original key poses and their mirrored counterparts, giving four visibly different frames at 10 FPS. The climb-growth sequence uses the matching rear-view small, intermediate and big forms. Power-up clones and direction mirrors inherit both revised cycles. The validator requires eight distinct walk frames, four distinct climb frames, and indefinite looping for all corresponding names. Atlas region pixel matches and static action coverage were verified. The engine's shared climbing logic was not changed: it pauses only when physical velocity is zero and resumes when moving (except during growth, governed by existing logic). Actual animation behavior while moving on a rope still needs Windows gameplay validation.
