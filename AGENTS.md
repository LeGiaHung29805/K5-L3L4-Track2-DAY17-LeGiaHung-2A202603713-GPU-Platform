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
The latest follow-up also authorizes finishing CP2 technical work and implementing
CP3 locally. The user explicitly followed up asking Codex to write the remaining
CP2 analysis and the initial CP3 predictions. This supersedes the earlier coaching
restriction for this task. Clearly attribute AI-authored drafts; do not claim
student authorship or guarantee TA acceptance. Keep the assignment RULES.md intact.
Commit initial predictions before matrix/scaling and never rewrite them afterwards.
The latest user request authorizes rechecking CP3 and completing CP4 locally:
sharding, queue autoscaling, A/B simulation, S2 export, and the corresponding
clearly attributed FINDINGS draft. The latest request now also authorizes CP5:
create an attributed design, 2-4 manifests, a report draft, and rubric checks using
the measured S1/S2 evidence. A small local application benchmark is authorized to
validate design assumptions. The user has now explicitly authorized public push
of CP1-CP5 at b68b263 including MSSV and the supplied email, and completion of
missing submission material. The approved commit has been published to origin/main.
This authorization persists for the related submission-completion follow-ups;
do not request the same publication consent again. Do not deploy, purchase cloud
capacity, or submit to LMS automatically. Distinguish measured and assumed numbers.
Keep Kaggle notebooks private
unless public publication is explicitly authorized.
The user explicitly requires an independent empty personal repository, not a fork.
The canonical personal repo is independent (fork=false). The original assignment
source/history at 0e3f49c9c6068d3bbd926c4242df41347cfad4dd is preserved as an
ancestor of the approved public CP1-CP5 commit b68b263. The complete approved
execution history was pushed, then verified against the public Git tree.
The accidentally created fork was preserved under the same name plus -fork-backup.
For any later Kaggle session follow docs/setup.md: clone the assignment repo,
rename origin to upstream, then add the independent personal repo as origin.
The public publication receipt is results/publication.json. Keep the historical
CP1-CP5 measurements intact when updating submission documentation.
The latest style request is neutral technical narration rather than third-person
assistant/student narration. Centralize accurate tool provenance in
submission/SOURCE_AND_TOOL_STATEMENT.md, with links from the reports and the tool
named in the individual report. Keep actual attribution; never rewrite original
predictions, raw JSON, or history merely to remove author/provenance references.

- Read RULES.md, RUBRIC.md and CHECKPOINTS.md before assignment work.
- Default to coaching: explain the next small step, its rubric criteria and the
  evidence to collect, then let the student perform it. Review their code/output
  before advancing. Do not silently complete several checkpoints for them.
- Environment setup and diagnostic checks are authorized. Scored benchmarks,
  matrix runs and assignment implementations need a specific request for that step.
- Keep the original baseline and all measured JSON unchanged. Do not invent results.
- Never change FROZEN.sha256, its listed files, run.py, src/ or grading infrastructure.
  Preserve LF endings. Student code changes belong only in the allowed files in RULES.md.
- For the current explicitly requested completion, draft OPTIMISE.md and the CP3/CP4
  portions of FINDINGS.md with clear Codex attribution and actual raw sources.
  The student must check the course's authorship requirements before submission.
  The user also requests the CP5 design and report; draft DESIGN.md and the
  individual report with explicit AI attribution and no invented personal details.
  Preserve the course's authorship rules and note that TA acceptance is unverified.
- The user explicitly authorized Codex to draft nine initial S2 predictions and
  reasons and select n_workers. Mark this authorship in predictions.yaml and commit
  before the first matrix run. Never change predictions after measuring.
- For the current local GPU run, use the already installed CUDA .venv. Do not
  install a CPU-only torch wheel over it.
- origin is the student's repository; upstream is the assignment repository.
  Push only to origin. Do not submit to the LMS automatically.

For full marks, review both scripted evidence and the TA criteria, including the
two-minute oral explanation. Public grade is only an estimate; GPU thresholds
are currently marked uncalibrated. Do not promise an official score.

## Bonus execution scope

The user explicitly authorized executing the rubric bonus locally and pushing the
related code/results to the same personal public origin. They then requested
collecting historical driver installation evidence from the local machine.
YOLOX, ONNX CUDA, Gloo, Python 3.14t and a verification ladder were executed.
Keep their raw results immutable; reproduce into LAB_BONUS_RESULTS under data/.
The NVIDIA572.70 historical SetupAPI install succeeded on2025-04-18. Publish only
the narrow redacted excerpt and hashes, never the full Windows device log.
This proves historical installation, not who initiated it. Before the current
installation follow-up there was no new driver-install evidence. Do not guarantee
official +1 acceptance or misstate the historical event as the current event. The project CUDA
PyTorch wheel was reinstalled with no dependency/version changes and verified.
All core measurements, predictions, FROZEN and grading infrastructure stay intact.

## Current installation follow-up

A subsequent explicit request authorized completing driver/CUDA/PyTorch bonus
installation evidence. A signed official572.70 NVIDIA package was downloaded,
verified, extracted and preflighted. An elevated NVIDIA installer executed;
Windows SetupAPI records current-session device-install SUCCESS, but NVIDIA's
post-install registry/CPL phase failed. Preserve both facts and all errors.
The old helper lost its process exit code while hashing an active log; keep null,
not a fabricated0. PnPUtil then returned259/up-to-date, not a new installation.
The PnP receipt is public with PCI instance redacted; original bytes remain private
in data/. New direct-CUDA/cuDNN/backward checks pass. Installation closure for the
technical +1 uses the authoritative current-session Windows device-stage success
and post-install GPU checks. Do not claim full NVIDIA-suite success or official
+10 awarded. All original raw measurements and prediction history stay immutable.
