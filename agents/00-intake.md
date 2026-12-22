# Intake: before any analysis

Goal: know what the footage can answer before you spend compute on it.

## 1. Take stock

List every recording with its length, resolution, frame rate, rotation and whether it has sound.

```bash
for f in *.MOV *.mp4; do ffprobe -v error -show_entries stream=codec_type,width,height,avg_frame_rate:format=duration:stream_side_data=rotation -of compact "$f"; echo "$f"; done
```

Make a contact sheet of each long recording, one still every 2 seconds, and look at it:

```bash
ffmpeg -i in.MOV -vf "fps=1/2,scale=180:-1,tile=10x8" -frames:v 1 sheet.jpg
```

## 2. Write down what you see

For every clip: task, view (side, rear, front, 45°), **which side of the body the camera sees**, standing leg, footwear, anything held, mirror or bystanders, start and end of steady movement.

Work the side out from the image and check it a second way, for example the big toe is on the inner edge of the foot. In a mirror or a selfie recording, left and right are reversed. If you are not certain, ask.

## 3. Decide what is answerable

| Situation | Use |
|---|---|
| Whole body in both cameras, 60–100° apart, neither moved | 3D: [`01-walking.md`](01-walking.md) |
| Whole body, one side camera only | Planar side angles. Hip, knee and timing are fair; foot angle and step width are not available |
| Whole body, rear camera only | Step width and pelvis level only |
| Foot and lower leg close-up | 2D outline: [`02-calf-raise-and-toe.md`](02-calf-raise-and-toe.md) |
| Close-up, both cameras see the same marks **and** the same still checkerboard | 3D of the marks is possible. Not built yet |
| Fewer than 4 walks, or fewer than 2 sets per leg | Measure, but call nothing a finding |

## 4. Ask only for what is missing

- Height in cm. It sets the 3D scale.
- Which side to examine first, and whether anything about it matters for safety. Do not ask for a medical history, and do not write one into a file in this repository.
- Treadmill speed for each walk.
- Did either camera move or change zoom during the session?
- Foot length, for close-ups. A ruler measurement beats an estimate from height.

## 5. Tell the person the plan

In a few lines: what you found, how each part will be measured, what will **not** be measurable and why, and roughly how long it will take. Then start.
