# Overview

Three ways of looking at the same feet, each covering what the others cannot see.

```mermaid
flowchart LR
  A[Two phones<br>walking] --> B[2D body points] --> C[3D skeleton] --> D[Joint angles<br>and gait metrics]
  E[Two phones<br>calf raises] --> F[Leg and foot<br>outline] --> G[Heel height, tilt,<br>big-toe bend]
  H[Pressure insole] --> I[16 pads per foot<br>50 times a second] --> J[Timing and<br>load pattern]
  D --> K[Cross-checks<br>and grades]
  G --> K
  K --> L[Report]
  J -.not joined yet.-> L
```

| Question | Walking video | Calf raise video | Insole | EMG (idea only) |
|---|---|---|---|---|
| How do hip, knee and ankle move? | **Yes** | Ankle only | No | No |
| Where does the foot point, how wide are the steps? | **Yes** | No | No | No |
| Can one leg lift the body as high as the other? | No | **Yes** | No | No |
| How does the big toe bend? | No | **Yes**, first 30° | No | No |
| Which part of the foot takes the load, and when? | No | No | **Yes**, relative | No |
| Exact step timing | Fair, 30 fps | – | **Best** | – |
| Is a muscle switched on? | No | No | No | **Yes**, surface muscles |
| Is a muscle weak, tight or painful? | No | No | No | No. A clinician tests this |

## Principles

1. **Compare the two sides.** A phone is a poor protractor, but it is wrong in the same way for both legs.
2. **Repeat, then believe.** Six walks beat one long walk.
3. **Attack your own findings.** Each walking result faces a simpler method, a second lens calibration and a second body model.
4. **Say what was not measured.**

Next: [filming a walk](02-capture-walking.md) · [filming the foot](03-capture-foot-and-calf.md) · [the insole](../insole/README.md)
