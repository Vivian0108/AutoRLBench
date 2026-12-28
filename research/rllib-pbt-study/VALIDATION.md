# Task validation: rllib_pbt_restore_config

## Verdict

**NOT READY** — the recorded experiment and task-facing shell checks pass,
but a live LLM judge calibration and a full Harbor agent/verifier
peer-process isolation check have not been completed.

## Summary

- `python3 -m autorlbench validate tasks/infrastructure/rllib_pbt_restore_config`
  passed without issues.
- The native x86-64 shared-image startup rerun from
  [Actions run 51490644630](https://github.com/Vivian0108/AutoRLBench/actions/runs/51490644630)
  completed prepare and all six PBT iterations, with exit code 0 and no timeout.
  Its downloaded output is at
  `outputs/rerun/rllib_pbt_restore_config/20261224-022241/`.
- The task-facing Harbor shell probe in
  [Actions run 51492234103](https://github.com/Vivian0108/AutoRLBench/actions/runs/51492234103)
  checked source readability,
  private-path absence, direct-IP and DNS network denial, absence of judge
  credentials, uniform timestamps, no cached bytecode and non-visibility of
  a host-side environment sentinel. The probe ran as UID 0; it was not a full
  Harbor agent/verifier peer-process test.
- The shared verifier passed a local mock-API contract check. This exercises
  its pass/fail gates and request wiring; it is not a test of an LLM's
  understanding of the oracle.

## Findings

### BLOCKER

- The checklist requires denial tests using the actual agent execution setup,
  including peer-process environment isolation. The Harbor shell probe did not
  launch a real Harbor agent and verifier in separate execution contexts.
  Run the full isolation probe under the actual agent setup and verify that
  peer credentials are inaccessible.

### MAJOR

- `evaluations/issue/verifier/judge.py` has not been evaluated against a live
  judge on all complete, incorrect and partial diagnoses. The first live
  calibration (`52389774440`) judged a correct two-cause diagnosis with
  root-cause score 1.0 but evidence score 0.667, below the pass threshold;
  it treated additional supporting figures as mandatory. The oracle has since
  been revised to identify two essential evidence groups and mark the other
  figures as supporting. Rerun the calibration to check whether the revised
  oracle is scored as intended. Never put credentials in a command line,
  repository file or chat.

### MINOR

- The recorded PBT study has no held-out evaluation of its own. The included
  held-out checkpoint-transfer probe is a separate experiment, explicitly
  labeled as such. Its outcome must not be reported as PBT performance.
- Some proposed PBT lambda mutations exceed 1.0, although the recorded policy
  continues to use 0.95. The oracle treats the invalid proposal as a distractor,
  not the cause of the restore mismatch.
- The Harbor shell probe's UID 0 is a property of that shell invocation; it does
  not establish the UID or process isolation of a full Harbor agent run.

## Next steps

1. Run and inspect a full agent/verifier isolation probe with the final task.
2. Run the live judge check and review all three model judgments.
3. Repeat the review; open a task PR only after blockers are resolved.
