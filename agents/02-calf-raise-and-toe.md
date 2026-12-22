# Playbook: calf raises, ankle and big toe

Input: close-up clips of the lower leg, two cameras or one. Output: heel height, foot angle, heel tilt and wobble per rep, right versus left; optionally big-toe bend and arch height. Method and settings: [`docs/05-calf-raise-pipeline.md`](../docs/05-calf-raise-pipeline.md).

Start with [`00-intake.md`](00-intake.md).

## Choose the method first

- **Do not use the walking pose model here.** On close-ups it gives three points per foot and mixes up left and right. Use the outline (segmentation) method in `calf_raise/`.
- **3D or 2D?** Ask of each mark: can two cameras see it, and did both cameras see the same still checkerboard? If either answer is no, measure in 2D and **tell the person why there is no 3D model**. This is the question they will ask.
- **Which camera measures what:** side view for heel height, foot angle and toe bend. Rear view for heel tilt and wobble. A 45° view measures nothing directly.

## Steps

1. Sync with `walking/sync_audio.py`. Make full-length synced videos `<session>_<camera>.mp4` at 1080×1920, 30 fps.
2. Fill in `segments.py` and `analyze_cfg.py`: set times, standing leg, view, toe direction, foot length, and a moment when the scene is empty.
3. Outlines: `python masks.py <synced> <masks> u2net_human_seg.onnx <seconds>`. Slow. It stops at the time budget and resumes when run again. Repeat until it prints `ALLDONE`.
4. `python run_series.py <masks> <synced> <series>`, then `python analyze.py <series> <results>`.
5. `python render.py <series> <results> <synced> <report>/videos`. **Watch every set.** Look for the outline spilling onto a wall, floor or the other leg.
6. If a set's rear tracking is bad, add it to `NO_TILT` in `segments.py`. Say in the write-up that you did.
7. `python report.py <results> <report>`.

## Big toe and arch, only if marks were drawn on the skin

Marks: ankle bone, navicular (the bump on the inner arch), big-toe joint, tip of the big toe. Inner side of the foot, filmed square from the side.

1. On one flat-foot frame per set, read each mark's pixel position off a gridded enlargement. Enter it in `toe_init.py`.
2. `toe_track.py`, `toe_analyze.py`, `toe_render.py`. Then check frames at the start, middle, end, flat and at the top: each dot must sit on its mark.
3. **Compare the feet at the same heel height.** A foot that rises less bends its toe less. That is not a stiff toe.
4. A calf raise uses only about the first 30° of the joint. State that stiffness beyond that cannot be seen, and offer the range test in [`docs/03-capture-foot-and-calf.md`](../docs/03-capture-foot-and-calf.md).

## Reading it

- One-leg gap but no two-leg gap points toward strength or endurance. A gap in both points toward range. Neither is proof.
- Foot angle to the floor needs no ruler, so use it to confirm a heel-height difference.
- Excluded reps are false starts and tracking spikes. Report how many.
