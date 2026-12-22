# Third-party software and models

The MIT licence in this repository covers its own code only. **Model weights often have different terms from the code that runs them.** None are included here. Check the terms at the source before any commercial use.

| Component | Used for | Licence | Included here? |
|---|---|---|---|
| [Pose2Sim](https://github.com/perfanalytics/pose2sim) | OpenSim scaling and inverse kinematics | BSD-3-Clause (package metadata) | No, installed by pip |
| [OpenSim](https://github.com/opensim-org/opensim-core) | Musculoskeletal model | Apache-2.0 (package metadata) | No |
| [rtmlib](https://github.com/Tau-J/rtmlib) | Runs the pose models | Apache-2.0 (package metadata) | No |
| RTMPose Halpe-26 and YOLOX weights ([MMPose](https://github.com/open-mmlab/mmpose), [YOLOX](https://github.com/Megvii-BaseDetection/YOLOX)) | 2D body points | Check at source | No |
| [opencap-core](https://github.com/opencap-org/opencap-core) | Second body model and setup files | Apache-2.0 for the repository; its page does not state terms for the bundled models | No, you download it |
| [U²-Net](https://github.com/xuebinqin/U-2-Net) `u2net_human_seg.onnx`, via [rembg](https://github.com/danielgatis/rembg/releases/tag/v0.0.0) | Leg outlines | rembg code is MIT; it does not state terms for this model, so check U²-Net | No |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) | Runs the networks | MIT (package metadata) | No |
| [three.js](https://github.com/mrdoob/three.js) r169 | v1 dashboard 3D view | MIT | **Yes**, in `insole/v1-six-fsr/dashboard/web/vendor/` |
| three.js r128 | v2 wiring explorer | MIT | No, loaded from cdnjs |

Papers behind the methods: [`docs/references.md`](docs/references.md).
