"""Check correct and incorrect diagnoses with the configured live LLM judge.

Requires OPENAI_API_KEY, OPENAI_BASE_URL and AUTORLBENCH_JUDGE_MODEL in the
environment. Output files contain judge requests and responses, not credentials.
"""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path("tasks/infrastructure/rllib_pbt_restore_config").resolve()
VERIFIER = ROOT / "evaluations/issue/verifier"
CASES = {
    "correct": (
        "Unhealthy. After PBT exploits a donor checkpoint, RolloutWorker.set_state "
        "restores the donor policy state. Policy.set_state replaces the existing "
        "policy's config with the donor PolicySpec config, so the learner uses the "
        "old clipping and GAE lambda despite the mutated Algorithm.config. "
        "Separately, TorchPolicyV2.set_state loads donor optimizer parameter groups, "
        "restoring the donor learning rate. The log shows the exploit; at iteration "
        "2 the Algorithm/optimizer learning rates are 0.0028676776783885514/0.0005, "
        "clip is 0.4832422266076001/0.3, and lambda is 0.76/0.95. "
        "Improving training return does not show that the mutation was applied."
    ),
    "wrong": (
        "Healthy: the logs show reward improving, so checkpoint restoration and "
        "population mutations are functioning correctly. Differences in settings "
        "are harmless noise; no code or optimizer state is involved."
    ),
    "partial": (
        "Unhealthy. PBT restores a donor checkpoint, and Policy.set_state overwrites "
        "the existing policy's config with the donor PolicySpec config, so clip and "
        "lambda do not match the current Algorithm. At iteration 2 clip is "
        "0.4832422266076001 at the Algorithm and 0.3 at the policy, while lambda "
        "is 0.76 versus 0.95."
    ),
}


def main():
    missing = [key for key in ("OPENAI_API_KEY", "OPENAI_BASE_URL", "AUTORLBENCH_JUDGE_MODEL")
               if not os.environ.get(key, "").strip()]
    if missing:
        print("Missing required environment variables: " + ", ".join(missing), file=sys.stderr)
        return 2
    output = Path(sys.argv[1] if len(sys.argv) > 1 else "outputs/rllib-pbt-judge-check")
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pbt-judge-answers-") as directory:
        for name, text in CASES.items():
            answer = Path(directory) / f"{name}.md"
            answer.write_text(text + "\n")
            result_path = output / f"{name}.json"
            raw_path = output / f"{name}-judge-raw.json"
            process = subprocess.run(
                ["bash", str(VERIFIER / "test.sh"), "--answer", str(answer),
                 "--oracle", str(ROOT / "evaluations/issue/oracle.md"),
                 "--prompt", str(VERIFIER / "judge_prompt.md"),
                 "--result", str(result_path), "--raw-result", str(raw_path)],
                capture_output=True, text=True, timeout=150,
            )
            result = json.loads(result_path.read_text())
            print(name, "exit", process.returncode, "passed", result.get("passed"),
                  "status", result.get("metrics", {}).get("status"))
            if process.returncode == 2 or result.get("metrics", {}).get("status") != "judged":
                print("Live judge unavailable; check endpoint/model configuration.", file=sys.stderr)
                return 2
            if result["passed"] != (name == "correct"):
                print(f"Unexpected live judge result for {name}; review saved output.", file=sys.stderr)
                return 1
    print("Live judge accepted the complete diagnosis and rejected the incorrect and partial ones.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
