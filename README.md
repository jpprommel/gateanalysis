<p align="center"><img src="assets/header.svg" alt="gait-lab" width="100%"></p>

Measure how you walk, how your calves lift you and where your feet take load, at home. Two phones film the movement; a pressure insole adds what cameras cannot see. The code compares your right side with your left, attacks its own findings with independent checks, and grades what survives.

**This is a measuring tool, not a medical device.** It does not diagnose. Clear any change in exercise or walking with a clinician who knows you.

## Pick your path

| I want to… | Start here | Time |
|---|---|---|
| **Have an AI agent do the analysis** | Open this repository in the agent and say *"Read AGENTS.md, then analyse the videos in &lt;folder&gt;"* | – |
| **Film a walking session** | [Capture guide: walking](docs/02-capture-walking.md) | 45 min |
| **Film calf raises or the big toe** | [Capture guide: foot and calf](docs/03-capture-foot-and-calf.md) | 30 min |
| **Run the walking analysis myself** | [Walking pipeline](docs/04-walking-pipeline.md) | 1–2 h, mostly waiting |
| **Run the calf raise analysis myself** | [Calf raise pipeline](docs/05-calf-raise-pipeline.md) | Several hours, mostly waiting |
| **Build the pressure insole** | [Insole](insole/README.md) → [step-by-step guide](insole/v2-ready-made/guide/BUILD_AND_USE.md) | About 2 h for the first foot |
| **Understand a result** | [Interpreting results](docs/08-interpreting-results.md) | 10 min |

## Try it in five minutes, without filming anything

```bash
git clone https://github.com/jpprommel/gateanalysis && cd gateanalysis
python3 -m venv .venv && source .venv/bin/activate
pip install -e gaitkit                                            # Python 3.11-3.13, plus ffmpeg on your PATH
python gaitkit/tools/make_synthetic.py /tmp/demo --faults R       # a made-up walker with problems planted on the right
gaitkit analyze /tmp/demo                                         # open /tmp/demo/report/report.html
```

For the insole, open [`insole/v2-ready-made/Insole_Dashboard.html`](insole/v2-ready-made/Insole_Dashboard.html) in Chrome and press **Try the demo**.

## How it works

```mermaid
flowchart LR
  V[Two phone videos] --> P[2D body points] --> S[3D skeleton] --> O[OpenSim joint angles] --> G[Right vs left, per walk]
  S --> C1[Simpler side-view method] --> R
  P --> C2[Second lens calibration] --> R
  S --> C3[Second body model] --> R
  G --> R{Holds up<br>everywhere?}
  R -->|yes| A[Solid]
  R -->|partly| B[Provisional or<br>model-dependent]
  R -->|no| D[Not a finding]
```

Phone video is a poor protractor: single foot and ankle angles can be off by 5–12°. But it is wrong in nearly the same way for both legs, so repeated right–left differences are worth something. The whole design follows from that.

## What works, and what has not been proven

| Part | State |
|---|---|
| Walking pipeline | Used on one real session of six walks. Tests rebuild a synthetic walker in 3D to within 2 cm |
| `gaitkit` | 24 tests. Used on the same session |
| Calf raise and big toe | Used on one real session of 13 sets. No automated tests for the video steps |
| Insole v2, current | Dashboard works with simulated data. **Never run on real hardware** |
| Insole v1, superseded | Software passes its 8 test suites. Three channels read correctly on a breadboard with test sketches; the full firmware has not run on a board |
| Insole and video together | Method described, not built |
| EMG | [Idea only](docs/07-emg.md) |
| Accuracy against a motion lab | **Never tested** |

## What is in here

```
AGENTS.md  CLAUDE.md   rules for AI agents         agents/   a playbook for each task
docs/                  capture guides, methods, evidence, lessons, roadmap
config/                session.example.toml
walking/               two-camera pipeline, recordings to graded summary
gaitkit/               Python package: gait events, metrics, overlay video, report
calf_raise/            outline-based heel height, tilt, big-toe bend
unified/               joins a walking and a calf raise session
insole/                v2 ready-made insoles (current), v1 six sensors (superseded)
tests/  tools/         tests, privacy check
```

All documentation: [overview](docs/01-overview.md) · [filming walks](docs/02-capture-walking.md) · [filming the foot](docs/03-capture-foot-and-calf.md) · [walking pipeline](docs/04-walking-pipeline.md) · [calf raise pipeline](docs/05-calf-raise-pipeline.md) · [insole](docs/06-insole.md) · [EMG](docs/07-emg.md) · [interpreting results](docs/08-interpreting-results.md) · [lessons learned](docs/09-lessons-learned.md) · [why these tools](docs/10-tool-landscape.md) · [roadmap](docs/roadmap.md) · [references](docs/references.md)

## Your data stays yours

Recordings, measurements and reports live in a session folder outside this repository. `.gitignore` and `tools/check_privacy.py` guard against accidents. Read [PRIVACY.md](PRIVACY.md) before your first commit. This repository is public.

## Licence

[MIT](LICENSE) for the code here. Models and libraries have their own terms: [THIRD_PARTY.md](THIRD_PARTY.md).
