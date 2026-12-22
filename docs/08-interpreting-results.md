# Interpreting results

## Grades for walking

| Grade | Rule | Meaning |
|---|---|---|
| **Solid** | Same direction in all walks but at most one (at least 4 walks); average at least 2° (1.5 points for stance time, 2 cm for step length); same direction with planar angles **and** with a second lens calibration; not contradicted by the second body model if it was run | Report it |
| **Provisional** | As above, but the planar or calibration check was not run | Report it as likely, and name the missing check |
| **Depends on the body model** | Passes in the main model; the second model reverses it, gives less than half the size, or disagrees in two or more walks | Report both numbers. The size is uncertain |
| **Too few walks** | Under 4 walks | Film more. Report values only |
| **Not consistent** | Anything else | Do not report as a difference |

These rules were set by judgement for a two-camera home set-up. They are not a statistical test and have not been validated against a motion-capture lab.

Two traps the rules exist for, both from real data: a step-length difference that looked solid until the second calibration removed it, and a 5° hip difference in 6 of 6 walks that vanished in the second body model.

## Per-walk flags in gaitkit

Red in the overlay video: the leg being examined differs from the other by more than 5° at hip or ankle, or 7° at the knee, at the same point in the stride. Focus areas in the per-walk report use the limits in `gaitkit/gaitkit/recommend.py`. These describe one walk. Only the summary across walks supports a finding.

## How far to trust each measure

| Measure | Trust | Why |
|---|---|---|
| Cadence, step time | High | Counts events |
| Step length, step width | High if the scale check passes | Verified against belt speed |
| Hip and knee angles, right vs left | Good | Large segments, well tracked |
| Foot turn-out, right vs left | Good | Repeats well. The split between the feet depends on estimated walking direction |
| Ankle angle, right vs left | Fair | Size depends on the body model |
| Any absolute ankle or foot angle | Low | Published markerless studies report errors of about 5–12° |
| Heel tilt | Low in walking, fair in calf raises if the camera is square | Rests on a few small points |
| Big-toe bend in walking | None | Not measurable with this set-up |
| Heel height, right vs left | Good | Same ruler for both feet |
| Heel height in cm | Fair | Depends on foot length |
| Insole timing | Good in principle, untested on hardware | |
| Insole left–right load | Low | Sensors are not matched |

## What a pattern can and cannot suggest

Links from movement to cause are hypotheses. Several causes give the same picture.

| Pattern | Possible reasons | What a clinician can test |
|---|---|---|
| Shin travels less far over the foot | Stiff ankle joint, short calf, avoiding forefoot load | Knee-to-wall range, joint mobility |
| Foot turns out more | Working around a stiff ankle, hip rotation, habit | Hip rotation range, ankle range |
| Less push-off | Calf weakness, guarding, toe stiffness | Single-leg heel raise count, strength |
| Heel lifts less on one leg only | Strength, endurance, confidence | Same, plus strength testing |
| Heel lifts less on one **and** two legs | Limited range | Passive range |
| Wide steps | Treadmill caution, balance | Balance tests, walking on the ground |

## Reference curves

The green reference in the overlay is an approximate textbook shape, not matched to speed, age or treadmill. Replacing it with [Fukuchi et al. 2018](https://peerj.com/articles/4640) is on the list; `gaitkit analyze --reference file.csv` already accepts it.
