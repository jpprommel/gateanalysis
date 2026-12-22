# Why these tools

Surveyed in November 2026. Check for newer releases before choosing again.

| Tool | Cameras | Good at | Why it is or is not the core here |
|---|---|---|---|
| **[Pose2Sim](https://github.com/perfanalytics/pose2sim)** | 2+ | Open, local, connects pose estimation to OpenSim | **Used** for scaling and joint angles |
| **[rtmlib](https://github.com/Tau-J/rtmlib) / RTMPose** | any | Fast on a CPU; has heel and toe points | **Used** for 2D points |
| **[OpenCap](https://github.com/opencap-org/opencap-core)** | 2+ | Validated chain, good body model | Cloud service takes only recordings from its own iOS app with a shared board. Its open model is **used as the second opinion** |
| [OpenCap Monocular](https://github.com/utahmobl/opencap-monocular) | 1 | One phone | Not tried |
| [Sports2D](https://github.com/davidpagnon/Sports2D) | 1 | Quick side-view angles | Good fallback for one camera |
| [myogait](https://github.com/IDMDataHub/myogait) | 1 side | Clinical gait parameters and PDF | Good for a quick side-view check. No foot angle or step width |
| [mobile-gaitlab](https://github.com/stanfordnmbl/mobile-gaitlab) | 1 | Gait metrics from video | Trained on children with cerebral palsy |
| [spm1d](https://github.com/0todd0000/spm1d) | – | Statistics on whole curves | Next step for right–left testing |
| OpenSim Moco | – | Simulated muscle forces | Without EMG or force data it answers a different question. Parked |
| [U²-Net](https://github.com/xuebinqin/U-2-Net) | any | Clean outline of legs and feet | **Used** where pose tracking failed |

**Built here because nothing covered it:** self-calibration from the walking body, left–right swap repair, grading across walks and models, overlay video with a reference leg, calf-raise geometry, skin-mark tracking.
