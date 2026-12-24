# Puff — playable animation prototype 03

**Experimental in-development art.** Puff is selectable in the development branch, provided its sprite passes the engine's load and action-coverage checks. This is the first complete static animation contract, not a final polished animation release.

- All 266 action names covered: 46 direct, 44 mirrored, 176 cloned.
- 22 separate PNGs + 6 atlas PNGs = 28 RGBA PNG files; 72 referenced frame regions.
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

Several actions are single poses or short placeholder cycles, and some movement proportions/anchors need visual testing in the running game. In particular: backflip has two key poses, jump/fall have short transitions, slide/float/kick/skid need refinement. Individual power-up costumes, sound changes and worldmap avatar art are out of this prototype's scope.
