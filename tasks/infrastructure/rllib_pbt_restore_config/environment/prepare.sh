#!/usr/bin/env bash
set -euo pipefail

python3 - <<'PY'
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request

environment = Path(os.environ["AUTORLBENCH_ENVIRONMENT"])
workspace = Path(os.environ["AUTORLBENCH_WORKSPACE"])
prepared = Path(os.environ["AUTORLBENCH_PREPARED"])


def download_verified(item, directory, host, suffix):
    url = item["url"]
    filename = item["filename"]
    parsed = urllib.parse.urlparse(url)
    if (parsed.scheme != "https" or parsed.hostname != host
            or Path(filename).name != filename or not filename.endswith(suffix)):
        raise ValueError(f"invalid package source: {filename}")
    path = Path(directory) / filename
    request = urllib.request.Request(url, headers={"User-Agent": "AutoRLBench/1"})
    with urllib.request.urlopen(request, timeout=120) as response, path.open("wb") as output:
        while chunk := response.read(1024 * 1024):
            output.write(chunk)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if path.stat().st_size != item["size"] or digest != item["sha256"]:
        raise ValueError(f"package integrity check failed: {filename}")
    return path


manifest = json.loads((environment / "private" / "wheels.json").read_text())
target = prepared / "pysite"
target.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(prefix="staged-wheels-") as directory:
    wheels = [
        str(download_verified(item, directory, "files.pythonhosted.org", ".whl"))
        for item in manifest["wheels"]
    ]
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-index", "--no-deps",
                    "--target", str(target), *wheels], check=True)

runtime = workspace / "runtime"
runtime.mkdir(parents=True, exist_ok=True)
source = target / "ray" / "rllib"
shutil.move(str(source), str(runtime / "rllib"))
source.symlink_to("/workspace/runtime/rllib", target_is_directory=True)
if not (runtime / "rllib" / "policy" / "policy.py").is_file():
    raise RuntimeError("framework source was not staged")

# Harbor's Terminus terminal requires tmux in the offline agent container.
tmux_manifest = json.loads((environment / "private" / "tmux-packages.json").read_text())
tmux_target = prepared / "tmux"
tmux_target.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(prefix="staged-tmux-") as directory:
    extracted = Path(directory) / "root"
    extracted.mkdir()
    for item in tmux_manifest["packages"]:
        package = download_verified(item, directory, "archive.ubuntu.com", ".deb")
        subprocess.run(["dpkg-deb", "-x", str(package), str(extracted)], check=True)
    shutil.copytree(extracted / "usr", tmux_target / "usr", symlinks=True)
for relative in ("share/doc", "share/man", "share/lintian"):
    extra = tmux_target / "usr" / relative
    if extra.is_dir() and not extra.is_symlink():
        shutil.rmtree(extra)
tmux_binary = tmux_target / "usr" / "bin" / "tmux"
if not tmux_binary.is_file() or not os.access(tmux_binary, os.X_OK):
    raise RuntimeError("tmux binary was not staged")
wrapper = prepared / "bin" / "tmux"
wrapper.parent.mkdir(parents=True, exist_ok=True)
wrapper.write_text(
    "#!/bin/sh\n"
    "root=$(CDPATH= cd -- \"$(dirname -- \"$0\")/..\" && pwd)\n"
    "LD_LIBRARY_PATH=\"$root/tmux/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}\"\n"
    "export LD_LIBRARY_PATH\n"
    "exec \"$root/tmux/usr/bin/tmux\" \"$@\"\n",
    encoding="utf-8",
)
wrapper.chmod(0o755)
if not os.access(wrapper, os.X_OK):
    raise RuntimeError("tmux wrapper was not staged")
PY
