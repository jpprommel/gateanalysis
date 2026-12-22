# unified

Joins one walking session and one calf-raise session:

```bash
python unified/merge.py --walk ~/gait/my-walk --calf ~/gait/my-calf/results --out ~/gait/combined
```

Writes `unified.json` and a readable `unified.md` with every measure, its grade, and the one-leg versus two-leg heel height. Interpretation follows [`agents/04-reporting.md`](../agents/04-reporting.md).
