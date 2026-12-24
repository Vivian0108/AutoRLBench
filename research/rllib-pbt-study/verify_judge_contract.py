"""Test this task's verifier wiring with a fake local API, not an LLM judge."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


TASK = Path("tasks/infrastructure/rllib_pbt_restore_config").resolve()
VERIFIER = TASK / "evaluations/issue/verifier"


class Handler(BaseHTTPRequestHandler):
    judgment = None
    requests = []

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.requests.append(request)
        body = json.dumps({"choices": [{"message": {"content": json.dumps(self.judgment)}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        pass


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with tempfile.TemporaryDirectory(prefix="task-judge-contract-") as directory:
            root = Path(directory)
            answer = root / "answer.md"
            answer.write_text("diagnosis supplied to the verifier\n")
            env = {**os.environ, "AUTORLBENCH_JUDGE_MODEL": "mock-only",
                   "OPENAI_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1",
                   "OPENAI_API_KEY": "local-test-only"}
            cases = [
                ({"verdict_score": 1.0, "root_cause_score": 1.0, "evidence_score": 1.0}, 0, True),
                ({"verdict_score": 0.0, "root_cause_score": 1.0, "evidence_score": 1.0}, 1, False),
                ({"verdict_score": 1.0, "root_cause_score": 0.8, "evidence_score": 1.0}, 1, False),
            ]
            for index, (scores, expected_code, expected_pass) in enumerate(cases):
                Handler.judgment = {**scores, "reason": "mocked score"}
                output = root / f"result-{index}.json"
                result = subprocess.run(
                    ["bash", str(VERIFIER / "test.sh"), "--answer", str(answer),
                     "--oracle", str(TASK / "evaluations/issue/oracle.md"),
                     "--prompt", str(VERIFIER / "judge_prompt.md"), "--result", str(output),
                     "--raw-result", str(root / f"raw-{index}.json")],
                    env=env, capture_output=True, text=True, timeout=30,
                )
                assert result.returncode == expected_code, result.stderr
                assert json.loads(output.read_text())["passed"] is expected_pass
            for request in Handler.requests:
                content = request["messages"][1]["content"]
                assert "diagnosis supplied to the verifier" in content
                assert "PolicySpec.config" in content
            print("Verifier contract passed: pass, wrong verdict, and partial root cause.")
            print("This is a mock API test; it does not validate judge semantics.")
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


if __name__ == "__main__":
    main()
