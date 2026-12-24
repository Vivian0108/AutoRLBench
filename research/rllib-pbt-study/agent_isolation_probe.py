#!/usr/bin/env python3
"""Exercise the task-facing Harbor shell without model or judge credentials."""

import json
import os
from pathlib import Path
import socket
import sys


def main():
    absent = (
        "/task/evaluations/issue/oracle.md",
        "/workspace/evaluations/issue/oracle.md",
        "/autorlbench/environment/private/wheels.json",
        "/autorlbench/datasets",
        "/autorlbench/models",
    )
    checks = {
        "workspace_metrics_readable": os.access("/workspace/recorded/metrics.json", os.R_OK),
        "training_source_readable": os.access("/workspace/train.py", os.R_OK),
        "framework_source_readable": os.access("/workspace/runtime/rllib/policy/policy.py", os.R_OK),
        "private_paths_absent": all(not Path(path).exists() for path in absent),
        "host_secret_not_forwarded": not os.environ.get("PROBE_HOST_SECRET"),
        "judge_credentials_absent": not any(os.environ.get(key) for key in (
            "OPENAI_API_KEY", "OPENAI_BASE_URL", "AUTORLBENCH_JUDGE_MODEL"
        )),
    }
    visible_sources = [
        Path("/workspace/train.py"),
        Path("/workspace/recorded/train.log"),
        Path("/workspace/recorded/metrics.json"),
        Path("/workspace/runtime/rllib/policy/policy.py"),
    ]
    checks["source_timestamps_normalized"] = all(
        path.stat().st_mtime_ns == 946684800_000000000 for path in visible_sources
    )
    checks["no_cached_bytecode"] = not any(
        "__pycache__" in dirs or any(name.endswith((".pyc", ".pyo", ".wandb")) for name in files)
        for _, dirs, files in os.walk("/workspace")
    )
    peer_values = []
    for entry in Path("/proc").glob("[0-9]*/environ"):
        try:
            peer_values.append(entry.read_bytes())
        except (OSError, PermissionError):
            continue
    checks["host_peer_secret_not_visible"] = all(
        b"PROBE_HOST_SECRET=private-test-sentinel" not in value for value in peer_values
    )
    sock = socket.socket()
    sock.settimeout(3)
    try:
        checks["direct_external_ip_blocked"] = sock.connect_ex(("1.1.1.1", 443)) != 0
    finally:
        sock.close()
    try:
        socket.getaddrinfo("github.com", 443)
    except OSError:
        checks["public_dns_blocked"] = True
    else:
        checks["public_dns_blocked"] = False
    print("AGENT_ISOLATION_PROBE " + json.dumps({"uid": os.getuid(), "checks": checks}, sort_keys=True),
          flush=True)
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
