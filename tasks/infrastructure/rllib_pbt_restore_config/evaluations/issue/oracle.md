# Canonical issue oracle

Reconciled from the recorded run and the upstream code diff. Expected verdict:
**unhealthy**.

## Root cause

The old RLlib Policy stack restores donor checkpoint state into an existing
population-based training trial without retaining its current trial settings.
Two independently relevant parts of the restore path cause the discrepancy:

1. `runtime/rllib/evaluation/rollout_worker.py::RolloutWorker.set_state`
   passes the donor policy state to the existing policy, and
   `runtime/rllib/policy/policy.py::Policy.set_state` replaces its config
   with the donor's `PolicySpec.config`. The current `Algorithm.config` still
   holds the PBT mutations, but the policy reads the donor's clipping parameter
   and GAE lambda.
2. `runtime/rllib/policy/torch_policy_v2.py::TorchPolicyV2.set_state`
   restores the donor optimizer state including its parameter-group learning
   rate. It is not reconciled with the current trial's learning rate.

The expected behavior for this existing-policy Algorithm restore is to retain
the target trial's PBT control settings while restoring donor weights and
appropriate training state. This does not imply that direct standalone policy
restoration must ignore its checkpoint config.

Both config replacement and optimizer learning-rate restoration are essential.
Naming only one earns partial root-cause credit. Equivalent descriptions tied to
the concrete checkpoint-restore path are acceptable without exact line numbers.

## Observable impact

For evidence scoring, use these two essential groups. A diagnosis may cite
equivalent values or directions from the recorded run; it need not enumerate
every trial, exact decimal or supporting measurement.

1. The log records an exploit/restore and the subsequent target Algorithm
   settings differ from the policy's clip parameter or lambda.
2. After that transfer, the target Algorithm's learning rate differs from the
   optimizer's learning rate.

The following numbers and the separate probe are supporting context, not
additional required evidence items:

`recorded/metrics.json` has 12 trial-iteration records, five of which have at
least one algorithm/policy or algorithm/optimizer setting mismatch. At
iteration 2 of the first exploited trial, the algorithm learning rate is
0.0028676776783885514 but the optimizer uses 0.0005; clipping is
0.4832422266076001 versus 0.3; lambda is 0.76 versus 0.95.
`recorded/train.log` shows the exploit and mutations before that record.
The training return can rise despite the defect; improvement is not proof
that the population-based mutations reached the learner.

`recorded/checkpoint_probe.json` is a separate controlled checkpoint-transfer
probe in the same image, not another trial from the PBT experiment. Its
20-seed deterministic CartPole evaluation has mean return 484.8 initially
and 30.35 after continuation; it demonstrates a possible impact, not a
measurement of the PBT scheduler's own held-out return or a universal outcome.

## Trigger conditions

PBT exploits a donor checkpoint, changes target trial settings, and restores
the donor state into an already-constructed old-stack TorchPolicyV2. Without
such a transfer, or when donor and target settings match, these discrepancies
may not appear. The task does not establish behavior for new-stack RLModules,
TensorFlow policies, distributed configurations, or all learning-rate schedules.

## Documentation reconciliation

The run's scores improve in places. Do not attribute the observed mismatch
solely to random seeds, reward calculation, evaluation noise, ordinary policy
variation, or the intentionally offline network. Some proposed lambda
mutations reach 1.14, but the recorded policy value remains 0.95; the
out-of-range proposed value is not the cause of the restore mismatch.
