# Day17 learning workflow

The student is LeGiaHung, MSSV 2A202603713. The user requested project setup,
then checkpoint-by-checkpoint guidance so they can write and explain their own code.
Communicate in Vietnamese.

## Current execution scope

The latest user request supersedes the earlier Kaggle-only preference for CP1
and CP2: execute both checkpoints on the user's local NVIDIA GPU, including
baseline, profiling, individual optimisation experiments, and Git evidence.
This is explicit authorization for those lab commands and code edits. Use the
existing .venv/Scripts/python.exe with -X utf8 from this repository root.
Regenerate the local environment checks using the original lab commands.
CP3-CP5 are outside the current execution request. Keep Kaggle notebooks private
unless public publication is explicitly authorized.
The user explicitly requires an independent empty personal repository, not a fork.
The canonical personal repo is independent (fork=false) and now contains the exact
public assignment source/history on main at 0e3f49c9c6068d3bbd926c4242df41347cfad4dd.
Only upstream/main was published; the earlier Windows setup commits were not pushed.
The accidentally created fork was preserved under the same name plus -fork-backup.
For any later Kaggle session follow docs/setup.md: clone the assignment repo,
rename origin to upstream, then add the independent personal repo as origin.
Keep the current execution commits local until publication is authorized.

- Read RULES.md, RUBRIC.md and CHECKPOINTS.md before assignment work.
- Default to coaching: explain the next small step, its rubric criteria and the
  evidence to collect, then let the student perform it. Review their code/output
  before advancing. Do not silently complete several checkpoints for them.
- Environment setup and diagnostic checks are authorized. Scored benchmarks,
  matrix runs and assignment implementations need a specific request for that step.
- Keep the original baseline and all measured JSON unchanged. Do not invent results.
- Never change FROZEN.sha256, its listed files, run.py, src/ or grading infrastructure.
  Preserve LF endings. Student code changes belong only in the allowed files in RULES.md.
- Reports and analyses must be student-authored. Do not write OPTIMISE.md,
  FINDINGS.md, DESIGN.* or the individual report for the student. The existing
  submission/s3/DESIGN.md and renamed report are untouched starter templates.
- submission/s2/predictions.yaml is currently an unfilled starter. The setup commit
  is not a prediction submission. The student must fill nine predictions and reasons,
  choose n_workers, then commit before the first matrix run. Never change predictions
  after measuring.
- For the current local GPU run, use the already installed CUDA .venv. Do not
  install a CPU-only torch wheel over it.
- origin is the student's repository; upstream is the assignment repository.
  Push only to origin. Do not submit to the LMS automatically.

For full marks, review both scripted evidence and the TA criteria, including the
two-minute oral explanation. Public grade is only an estimate; GPU thresholds
are currently marked uncalibrated. Do not promise an official score.
