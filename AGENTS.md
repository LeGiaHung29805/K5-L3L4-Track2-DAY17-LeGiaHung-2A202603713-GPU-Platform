# Day17 learning workflow

The student is LeGiaHung, MSSV 2A202603713. The user requested project setup,
then checkpoint-by-checkpoint guidance so they can write and explain their own code.
Communicate in Vietnamese.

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
- Use .venv/Scripts/python.exe from the repository root. On Windows pass -X utf8
  for CLI output. VS Code settings and tasks already select this environment.
- origin is the student's repository; upstream is the assignment repository.
  Push only to origin. Do not submit to the LMS automatically.

For full marks, review both scripted evidence and the TA criteria, including the
two-minute oral explanation. Public grade is only an estimate; GPU thresholds
are currently marked uncalibrated. Do not promise an official score.
