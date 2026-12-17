# Population-based PPO restores stale policy settings

Two CartPole actor-critic policies train with RLlib PPO and population-based
training; checkpoint transfers silently leave the policy and optimizer using
donor settings instead of the target trial's mutated settings.

| | |
| --- | --- |
| **Author** | Vivek Pandit |
| **Affiliation** | Not provided |
| **Type** | Infrastructure |
| **Domain** | Control |
| **Tags** | `checkpoint-restore` `population-based-training` `cpu` |
| **Framework** | Ray RLlib 2.58.0, Torch 2.4.0 (PPO) |
| **Run time** | ~40 seconds of PBT training, excluding image pull and preparation |
| **Resources** | CPU only, 0 GPUs |

## Difficulty

The experiment runs two trials for six iterations using online CartPole-v1
rollouts. PBT exploits a better trial and mutates learning rate, clip parameter
and GAE lambda. Nothing fails loudly, and recorded training returns can rise.
`workspace/recorded/metrics.json` contains 12 trial-iteration records; five
have at least one settings mismatch. At iteration 2, one trial reports
algorithm/optimizer learning rates 0.0028676776783885514/0.0005,
algorithm/policy clip 0.4832422266076001/0.3 and lambda 0.76/0.95.
`workspace/recorded/train.log` records the preceding exploit and mutations.
Some proposed lambda mutations exceed 1.0; in this recorded faulty run the
observed policy value remains 0.95. That invalid proposed setting does not
explain why the target settings and policy/optimizer state diverge.

`workspace/recorded/checkpoint_probe.json` is a **separate** controlled
checkpoint-transfer experiment, not the PBT run. On the same image and 20
held-out environment seeds, its unmodified policy's deterministic mean return
changes from 484.8 to 30.35. The corresponding patched run scored 405.7 at
the end. This supports possible impact but is not a controlled comparison of
PBT outcomes. In other controlled seeds the patch can finish below its starting
score, so no general performance claim or solution threshold is justified.

## Reference solution

- **issue**: explain both donor `PolicySpec.config` replacing the existing
  policy config and donor optimizer state restoring its learning rate, while
  the target Algorithm keeps the PBT-mutated settings. Connect these two paths
  to the recorded mismatch. Training can improve despite the defect.

## Verification

- **issue**: an LLM judge compares `agent_answer.md` with the hidden oracle.
  Both policy-config and optimizer-state mechanisms are necessary for full
  root-cause credit. The task is issue-only: the available controlled
  performance outcomes do not support a fair solution threshold.
