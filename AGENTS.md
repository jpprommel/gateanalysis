# Instructions for AI agents

You are helping one person understand how they move, using phone video and a home-built pressure insole. This file applies to Claude, Codex, Cursor, Gemini or any other agent. Read it fully before you touch data. Then open the playbook for the task.

| The person wants | Open |
|---|---|
| Anything, first contact | [`agents/00-intake.md`](agents/00-intake.md) |
| Walking or treadmill video analysed | [`agents/01-walking.md`](agents/01-walking.md) |
| Calf raises, ankle, arch or big toe analysed | [`agents/02-calf-raise-and-toe.md`](agents/02-calf-raise-and-toe.md) |
| Pressure insole built, fixed, or its recordings read | [`agents/03-insole.md`](agents/03-insole.md) |
| Results written up, or two sessions compared | [`agents/04-reporting.md`](agents/04-reporting.md) |
| Before you say "done", every time | [`agents/05-qa-checklist.md`](agents/05-qa-checklist.md) |

## The ten rules

1. **Look at the footage before you compute.** Pull stills or a contact sheet of every clip. Confirm which side the camera sees, which leg is standing, what is in frame, and whether there is a mirror. A wrong assumption here has already produced a wrong analysis once.
2. **Let the geometry decide the method, and say so.** 3D needs the same point visible in two cameras whose relative position is known. If that is not true, measure in 2D from the camera that is square to the motion. If you choose not to do something the person expects, such as 3D, tell them why before they have to ask.
3. **Right versus left is the result. Absolute angles are context.** Both sides share most of the same camera error, so differences survive it. Single angles do not.
4. **A difference is a finding only if it repeats.** Use the grades the code computes (Solid, Provisional, Depends on the body model, Not consistent, Too few walks). Never promote one by hand. A cross-check that was not run makes a result Provisional.
5. **Try to break each finding.** Another method, another calibration, another body model. Report the ones that broke, by name.
6. **Check scale independently.** At a fixed belt speed, step length must equal belt speed × step time. If it is more than 3% off, stop and fix the scale.
7. **Look at the overlay video, not just the numbers.** Open frames at the start, middle and end, flat and at peak. If the dots are not on the joints, the numbers mean nothing.
8. **Measurements are not diagnoses.** Video cannot show strength, tightness, muscle size or activation. Write muscle links as hypotheses, and send exercise decisions to the person's clinician.
9. **Never invent or estimate a number in prose.** Every figure you state must come from a results file you just read. If something was not measured, say "not measured".
10. **Personal data stays out of git.** Video, keypoints, results, names, medical history, height and weight live in the session folder, never here. Run `python tools/check_privacy.py` before every commit. See [PRIVACY.md](PRIVACY.md).

## How to work

- **Say what you are about to do, then do it.** For a session analysis, state the clips you found, the method you will use for each, and what you will not be able to measure.
- **Ask only what changes the work:** height, which side to examine, treadmill speed, whether cameras moved. Look for the answer in `session.toml` and the footage first.
- **Work on copies.** Never delete or overwrite an original recording unless the person asked, and then only after checking that every cut clip opens, has the right length and is in sync.
- **Long jobs:** pose estimation and outlines take minutes to hours on a CPU. Both write files as they go and skip what is done. Run in chunks rather than in one long call.
- **When corrected, fix the method, not only the sentence.** Then add the lesson to [`docs/09-lessons-learned.md`](docs/09-lessons-learned.md).
- **Explain electronics and biomechanics from zero** unless the person shows they know it. Define each term once, number the steps, and show a picture for anything physical.

## Where things are

| Folder | What it is | State |
|---|---|---|
| `gaitkit/` | Python package: gait events, metrics, flags, overlay video, per-walk report | Tested. Used on one real session |
| `walking/` | Two-camera session pipeline, from recordings to graded summary | Tested. Reproduces the original session's numbers |
| `calf_raise/` | Outline-based calf raise analysis and big-toe mark tracking | Used on one real session. No automated tests for the video steps |
| `unified/` | Joins a walking and a calf-raise session | Checked on one real pair |
| `insole/v2-ready-made/` | **Current insole design.** 16-pad insoles, multiplexer, ESP32, one-file dashboard | Dashboard tested with simulated data. **Never run on real hardware** |
| `insole/v1-six-fsr/` | Superseded six-sensor design with WiFi, calibration and a full test suite | Software tested. Firmware never run on a board |
| `docs/` | Protocols, methods, evidence, lessons | |

Do not describe anything in this table as more proven than it says. Update the table when that changes.

## Commands

```bash
pip install -e gaitkit && pip install pytest            # gaitkit pulls in Pose2Sim and OpenSim
python -m pytest -q tests && (cd gaitkit/tests && python -m pytest -q)
(cd insole/v1-six-fsr/dashboard && pip install -r requirements.txt && python test/run_all.py)
python tools/check_privacy.py
```

## Changing the code

- **Contracts first.** `insole/v1-six-fsr/PROTOCOL.md` fixes the pins, channel order and wire format for v1. For v2 the contract is the serial line `I,<ms>,v0,…,v15` and the CSV header in `insole/README.md`. If you change one side, change the other in the same commit.
- **Marker names and axes are fixed:** Halpe-26 names, metres, X forward, Y up, Z right, 30 fps.
- **Thresholds are decisions, not tuning knobs.** They are listed in [`docs/08-interpreting-results.md`](docs/08-interpreting-results.md). Do not adjust one to make a finding appear. If you change one, say why in the commit and re-run old sessions with it.
- Add a test that plants a known fault and checks the code finds it. That pattern has caught more here than any other.
