# Reviewer provenance

- Full PBT: GitHub Actions run `49724563957`, unmodified Ray 2.58.0 arm.
- Separate controlled checkpoint-transfer probe: GitHub Actions run
  `49723636753`, unmodified arm; `checkpoint_probe_source.py` is its source.
- Upstream report: https://github.com/ray-project/ray/issues/62173.
- Comparison patch: https://github.com/ray-project/ray/pull/66689 at head
  `32c87e680bf3e6510a7cef315117970123fd5b18`; the runtime-only diff SHA-256 is
  `dabffd9d9b858129e9ec55045c0ae44061a8f433568f9a7ca4a4fc69d6b0d647`.
- `source_manifest.json` records source and sanitized evidence hashes and
  replacements. Metric values are unchanged. The training script's docstring
  was neutralized; its executable statements were not changed.
- No W&B stream was recorded by these experiments. Raw Ray trial outputs,
  original logs and checkpoints are retained in the submitter's local research
  directory; checkpoints are not included in the agent-visible workspace.
- Live judge calibration: run
  [52390330462](https://github.com/Vivian0108/AutoRLBench/actions/runs/52390330462)
  used `gpt-6.2-sol` and accepted the complete diagnosis (1.0), rejected a
  partial diagnosis (0.6; root and evidence each 0.5), and rejected the
  incorrect healthy verdict (0.0). One judgment per case was recorded.
  Earlier run 52389774440 rejected the complete diagnosis because supporting
  evidence was treated as mandatory; the oracle was revised to identify two
  essential evidence groups before the successful run. Both runs' receipts are
  retained here.
