# Privacy

This repository holds code, methods and instructions. It holds no recordings, measurements or medical details, and it must stay that way. **The repository is public and git history is permanent:** anything committed here should be treated as published.

**Never commit:** video or photos of a person; keypoints, `.trc`, `.mot`, `.osim`, outlines or insole recordings; `results.json`, reports or write-ups; `session.toml`; names, height and weight, medical history, or where and when recordings were made.

**Where it goes instead:** a session folder outside the repository, for example `~/gait/2026-01-10/`. Back it up somewhere you control.

**Guard rails**

- `.gitignore` blocks the usual file types.
- `python tools/check_privacy.py` checks every tracked and staged file for blocked types, large files, home-folder paths and email addresses. CI runs it on every push.
- Create `.private-terms` in the repository root (one word or phrase per line: your name, clinic, procedure). It is gitignored, and the checker refuses any file that contains one of them.

**Synthetic data is fine.** `gaitkit/tools/make_synthetic.py` makes a walker with planted faults, and both insole dashboards have a demo mode.

**If something personal was committed,** deleting it in a new commit is not enough. Rewrite the history or delete and recreate the repository, and assume anything that was public has been copied.
