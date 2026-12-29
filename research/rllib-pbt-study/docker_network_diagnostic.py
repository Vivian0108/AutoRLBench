"""Compare Docker network isolation modes without running an agent or model."""
import json
import subprocess
import uuid


def docker(*args, check=True):
    return subprocess.run(["docker", *args], text=True, capture_output=True, check=check)


probe = r"""
import json, pathlib, socket
interfaces = sorted(p.name for p in pathlib.Path('/sys/class/net').iterdir())
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.settimeout(2)
try:
    s.sendto(bytes.fromhex('123401000001000000000000') + b'\x03com\x00\x00\x01\x00\x01', ('127.0.0.11', 53))
    data = s.recv(4096)
    dns = 'response:' + data.hex()
except (TimeoutError, ConnectionRefusedError) as error:
    dns = type(error).__name__
print(json.dumps({'interfaces': interfaces, 'dns': dns}))
"""

name = "autorlbench-net-diag-" + uuid.uuid4().hex[:12]
image = "python:3.12-slim"
docker("pull", image)
docker("network", "create", name)
containers = []
try:
    results = {}
    for mode in ("disconnected", "none"):
        network = name if mode == "disconnected" else "none"
        cid = docker("run", "-d", "--network", network, "--cap-drop", "ALL",
                     "--security-opt", "no-new-privileges:true", image, "sleep", "120").stdout.strip()
        containers.append(cid)
        if mode == "disconnected":
            docker("network", "disconnect", "--force", name, cid)
        result = docker("exec", cid, "python3", "-I", "-c", probe, check=False)
        if result.returncode:
            raise RuntimeError(f"{mode} probe failed: {result.stderr}")
        results[mode] = json.loads(result.stdout)
        state = json.loads(docker("inspect", cid).stdout)[0]
        results[mode]["docker_networks"] = state["NetworkSettings"]["Networks"]
    print(json.dumps(results, indent=2, sort_keys=True))
finally:
    for cid in containers:
        docker("rm", "-f", cid, check=False)
    docker("network", "rm", name, check=False)
