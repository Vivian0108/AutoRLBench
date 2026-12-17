# Recorded evidence

- `train.log` and `metrics.json` come from the six-iteration, two-trial
  population-based training run launched by `run.sh`. Metrics contain the
  values reported at the end of each trial iteration.
- `checkpoint_probe.json` is a **separate** controlled checkpoint-transfer
  experiment using the same framework version and shared image. It trains a
  donor for four iterations, transfers its checkpoint to a target algorithm
  with separately specified settings, and continues for twelve iterations.
  Its `initial_evaluation_returns` and `final_evaluation_returns` are
  deterministic-policy episode returns on the 20 environment seeds listed in
  `evaluation_seeds`. Do not treat its values as PBT trial metrics.
