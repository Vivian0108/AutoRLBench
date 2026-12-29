# Task validation: rllib_pbt_restore_config

## Verdict

**NOT READY** — the recorded experiment, task-facing shell checks and
single-run live judge calibration pass, but a full Harbor agent/verifier
peer-process isolation check has not been completed.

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
- Live judge run
  [52390330462](https://github.com/Vivian0108/AutoRLBench/actions/runs/52390330462)
  used `gpt-6.2-sol`: complete diagnosis 1.0 (pass), partial 0.6 (fail),
  wrong 0.0 (fail). This was one judgment per case, not a reliability estimate.
- The first full trial
  [52412585064](https://github.com/Vivian0108/AutoRLBench/actions/runs/52412585064)
  failed before agent execution because merged Compose overlays duplicated
  `no-new-privileges`. Its zero score is an infrastructure failure, not an
  agent result. A Compose merge regression test covers the fix.
- Retry [52413642787](https://github.com/Vivian0108/AutoRLBench/actions/runs/52413642787)
  also failed before agent execution: Compose `up --wait` required a healthcheck
  for the main service. Its zero score is likewise an infrastructure failure.
- Retry [52414598205](https://github.com/Vivian0108/AutoRLBench/actions/runs/52414598205)
  reached the isolation gate but failed with "agent has unreviewed extra
  capabilities"; model usage was not reported and the verifier did not run.
  Docker locally reports `CAP_`-prefixed capability names for unprefixed
  configured names; the gate now accepts either spelling without allowing
  capabilities outside its existing allowlist. The shutdown receipt alone does
  not establish full isolation.
- Retry [52415841391](https://github.com/Vivian0108/AutoRLBench/actions/runs/52415841391)
  failed at the agent network isolation probe before model execution; model
  usage and verifier result were null. Its zero score is not a capability
  result. The probe did not record which assertion failed. In a separate local
  Docker test, a forcibly disconnected container still received a DNS response
  from `127.0.0.11`; a container created with `--network none` timed out.
  These local observations do not prove the GitHub failure's cause, but show
  why the DNS gate must not be waived.
- The no-model diagnostics script was run on the native Ubuntu 24.04 runner in
  [run 52422677016](https://github.com/Vivian0108/AutoRLBench/actions/runs/52422677016):
  the forcibly disconnected container had only `lo` visible and Docker reported
  no attached networks, yet `127.0.0.11:53` returned a DNS response. The
  `--network none` container also had only `lo`, and its DNS query timed out.
  The guarded agent main service now starts with Compose `network_mode: none`
  and never creates a setup network; the isolation verifier requires this
   state and the actual network probe remains mandatory. Full isolation remains
   unverified pending a complete trial.
- Retry [52423754441](https://github.com/Vivian0108/AutoRLBench/actions/runs/52423754441)
  passed the isolation gate but failed Terminus setup because the offline image
  lacked tmux. Pinned packages are now staged in the read-only prepared tree,
  and terminal recording is disabled for the trial.
- Native startup run
  [52425730711](https://github.com/Vivian0108/AutoRLBench/actions/runs/52425730711)
  passed the training rerun and task-facing shell probe, including staged tmux
  availability and a pane command round-trip, while DNS and direct IP access
  remained blocked.
- Retry [52426701362](https://github.com/Vivian0108/AutoRLBench/actions/runs/52426701362)
  passed agent setup and recorded successful filesystem and network isolation,
  but the model rejected `reasoning_effort=max` as unsupported. It reported zero
  input and output tokens, and no verifier result. Its zero score is an
  infrastructure failure, not an agent result. The trial now requests `xhigh`,
  one of the values reported as supported by the API.
- Retry [52455895599](https://github.com/Vivian0108/AutoRLBench/actions/runs/52455895599)
  completed 12 agent episodes and passed filesystem and network isolation.
  The model reported 133,582 input tokens, 5,336 output tokens, and $0.1145
  estimated cost. The agent stop receipt was present, but the separate verifier
  failed to start because Compose `up --wait` required a healthcheck. No
  verifier result was produced, so the zero score is not an agent result.
- Trial [52586361063](https://github.com/Vivian0108/AutoRLBench/actions/runs/52586361063)
  passed the agent filesystem and network isolation probe and recorded a
  successful agent shutdown. The separate verifier started, but the judge
  returned `status: unavailable`: `/logs/artifacts/agent_answer.md` was
  missing. The workflow did not preserve the trajectory or submitted
  artifacts, so the evidence cannot distinguish agent non-submission from
  a handoff failure. The reported zero is not a valid judged score.
  The agent used 132,396 input tokens and 3,650 output tokens, at a reported
  $0.0935321 cost. The wrapper also recorded a misleading "credit" error
  because the unavailable verifier result had a null score.

## Findings

### BLOCKER

- The checklist requires denial tests using the actual agent execution setup,
  including peer-process environment isolation. The Harbor shell probe did not
  launch a real Harbor agent and verifier in separate execution contexts.
  Run the full isolation probe under the actual agent setup and verify that
  peer credentials are inaccessible.

### MINOR

- The first live calibration (`52389774440`) rejected a correct two-cause
  diagnosis because it treated supporting figures as mandatory. The oracle
  was revised and the retry passed; repeated-seed or repeated-request judge
  consistency was not measured.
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
2. Determine whether the missing answer was not submitted or was lost during
   handoff; preserve credential-checked agent trajectory and artifact evidence
   in any future trial.
3. Repeat the review and open a task PR only after blockers are resolved.
