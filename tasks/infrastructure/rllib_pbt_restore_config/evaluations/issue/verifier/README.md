# Issue verifier

The verifier compares `$AUTORLBENCH_RESULTS/agent_answer.md` against the
hidden issue oracle using the shared LLM judge. Verdict, root cause, and
evidence are weighted 0.2 / 0.6 / 0.2; passing requires verdict 1.0 and both
root-cause and evidence scores greater than 0.8.

The oracle requires both policy-config and optimizer-learning-rate restore
mechanisms. The verifier requires `AUTORLBENCH_JUDGE_MODEL`,
`OPENAI_BASE_URL`, and `OPENAI_API_KEY`, and writes
`$AUTORLBENCH_RESULTS/result.json` and the judge request/response record.
