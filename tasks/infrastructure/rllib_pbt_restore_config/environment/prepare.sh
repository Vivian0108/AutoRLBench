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
manifest = json.loads((environment / "private" / "wheels.json").read_text())
target = prepared / "pysite"
target.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(prefix="staged-wheels-") as directory:
    wheels = []
    for item in manifest["wheels"]:
        url = item["url"]
        filename = item["filename"]
        if (urllib.parse.urlparse(url).hostname != "files.pythonhosted.org"
                or Path(filename).name != filename or not filename.endswith(".whl")):
            raise ValueError("invalid wheel source")
        path = Path(directory) / filename
        request = urllib.request.Request(url, headers={"User-Agent": "AutoRLBench/1"})
        with urllib.request.urlopen(request, timeout=120) as response, path.open("wb") as output:
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if path.stat().st_size != item["size"] or digest != item["sha256"]:
            raise ValueError(f"wheel integrity check failed: {filename}")
        wheels.append(str(path))
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-index", "--no-deps",
                    "--target", str(target), *wheels], check=True)

runtime = workspace / "runtime"
runtime.mkdir(parents=True, exist_ok=True)
source = target / "ray" / "rllib"
shutil.move(str(source), str(runtime / "rllib"))
source.symlink_to("/workspace/runtime/rllib", target_is_directory=True)
if not (runtime / "rllib" / "policy" / "policy.py").is_file():
    raise RuntimeError("framework source was not staged")
PY
