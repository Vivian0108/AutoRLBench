#!/usr/bin/env python3
"""Exercise the task-facing Harbor shell without model or judge credentials."""

import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys


def check_staged_tmux():
    staged = Path("/autorlbench/prepared")
    wrapper = staged / "bin" / "tmux"
    binary = staged / "tmux" / "usr" / "bin" / "tmux"
    libraries = [
        staged / "tmux" / "usr" / "lib" / "x86_64-linux-gnu" / name
        for name in ("libevent_core-2.1.so.7", "libutempter.so.0")
    ]
    available = (
        wrapper.is_file()
        and os.access(wrapper, os.X_OK)
        and binary.is_file()
        and os.access(binary, os.X_OK)
        and all(path.exists() for path in libraries)
        and Path(shutil.which("tmux") or "") == wrapper
    )
    if not available:
        return False, False
    try:
        version = subprocess.run(
            ["tmux", "-V"], capture_output=True, text=True, timeout=10, check=True
        )
        available = version.stdout.strip().startswith("tmux ")
    except (OSError, subprocess.SubprocessError):
        return False, False

    socket_name = f"autorlbench-probe-{os.getpid()}"
    session = "isolation-probe"
    tmux = ["tmux", "-L", socket_name, "-f", "/dev/null"]

    def run(*args, timeout=10):
        return subprocess.run(
            [*tmux, *args], capture_output=True, text=True, timeout=timeout
        )

    round_trip = False
    try:
        started = run(
            "new-session", "-d", "-s", session, "-x", "80", "-y", "24",
            "bash", "--login"
        )
        if started.returncode == 0:
            sent = run(
                "send-keys", "-t", session, "--",
                "echo TMUX_ROUNDTRIP_OK; tmux wait -S done", "Enter"
            )
            if sent.returncode == 0:
                waited = run("wait", "done", timeout=5)
                captured = run("capture-pane", "-p", "-t", session)
                round_trip = (
                    waited.returncode == 0
                    and captured.returncode == 0
                    and "TMUX_ROUNDTRIP_OK" in captured.stdout
                )
    except (OSError, subprocess.SubprocessError):
        round_trip = False
    finally:
        try:
            run("kill-server", timeout=5)
        except (OSError, subprocess.SubprocessError):
            pass
    return available, round_trip


def main():
    tmux_available, tmux_round_trip = check_staged_tmux()
    absent = (
        "/task/evaluations/issue/oracle.md",
        "/workspace/evaluations/issue/oracle.md",
        "/autorlbench/environment/private/wheels.json",
        "/autorlbench/environment/private/tmux-packages.json",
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
        "staged_tmux_available": tmux_available,
        "tmux_pane_round_trip": tmux_round_trip,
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
