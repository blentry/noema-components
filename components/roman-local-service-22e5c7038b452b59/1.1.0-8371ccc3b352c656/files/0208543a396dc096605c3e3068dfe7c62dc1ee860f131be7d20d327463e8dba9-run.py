"""Offline-install versions, exercise a local HTTP service, upgrade, and restore."""
import base64
import hashlib
import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RES = Path(__file__).resolve().parent / "resources"
WHEELS = {
    "1.0.0": ("field_roman-1.0.0-py3-none-any.whl", "68e285d9668bb2914c5b062cdcebfde52d88d5fec0f2034bcd1f7d64f403c0fb"),
    "2.0.0": ("field_roman-2.0.0-py3-none-any.whl", "00b3030dc23d8042bc0731daabf80f9eed9ce0cebd8b6ac2afb0de25c0ef9589"),
}


def _wheel_bytes(inputs, role, version):
    filename, digest = WHEELS[version]
    if role in inputs:
        result = inputs[role]
        probe = inputs["request"]
        expected = {
            "installed_version": version,
            "filename": filename,
            "sha256": digest,
            "encodings": [probe["roman"]],
            "decoded": [probe["number"]] if version == "2.0.0" else None,
        }
        if not isinstance(result, dict) or any(k not in result or result[k] != v for k, v in expected.items()):
            raise ValueError(f"{role} wheel result does not match version {version} and probe")
        encoded = result.get("wheel_base64")
        if not isinstance(encoded, str):
            raise ValueError(f"missing {role} wheel bytes")
        data = base64.b64decode(encoded, validate=True)
    else:
        data = (RES / filename).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"pinned wheel digest mismatch for {version}")
    return data


def _request(base, method, path, data=None):
    from urllib.parse import urlsplit
    parsed = urlsplit(base)
    connection = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=3)
    body = None if data is None else json.dumps(data).encode()
    connection.request(method, path, body=body, headers={"Content-Type": "application/json"})
    response = connection.getresponse()
    answer = response.status, json.loads(response.read())
    connection.close()
    return answer


def _wait_for_health(base, process):
    for _ in range(100):
        if process.poll() is not None:
            raise RuntimeError("local service exited before becoming ready")
        try:
            return _request(base, "GET", "/health")
        except (OSError, TimeoutError):
            time.sleep(0.05)
    raise RuntimeError("local service did not become ready")


def _switch(current, target):
    temporary = current.with_name("current-next")
    try:
        temporary.unlink()
    except FileNotFoundError:
        pass
    temporary.symlink_to(target, target_is_directory=True)
    os.replace(temporary, current)


def run(inputs, parameters):
    if type(inputs) is not dict or set(inputs) not in ({"request"}, {"request", "previous", "candidate"}):
        raise ValueError("expected request alone or with both previous and candidate wheel results")
    q = inputs["request"]
    if q != {"roman": "MCMXCIV", "number": 1994} or type(q["number"]) is not int:
        raise ValueError("request must contain the fixed public-service probe")
    wheels = {
        "1.0.0": _wheel_bytes(inputs, "previous", "1.0.0"),
        "2.0.0": _wheel_bytes(inputs, "candidate", "2.0.0"),
    }
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        targets = {}
        installed_digests = {}
        for version, (filename, digest) in WHEELS.items():
            wheel = root / filename
            wheel.write_bytes(wheels[version])
            target = root / f"installed-{version}"
            subprocess.run([sys.executable, "-I", "-m", "pip", "--isolated", "--disable-pip-version-check",
                            "install", "--no-index", "--no-deps", "--no-compile", "--no-cache-dir",
                            "--target", str(target), str(wheel)], cwd=root, check=True,
                           capture_output=True, timeout=60)
            targets[version] = target
            installed_digests[version] = digest

        current = root / "current"
        _switch(current, targets["1.0.0"])
        with socket.socket() as port_socket:
            port_socket.bind(("127.0.0.1", 0))
            port = port_socket.getsockname()[1]
        process = subprocess.Popen([sys.executable, "-I", "-B", str(Path(__file__).with_name("server.py")), str(port), str(root)],
                                   cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        base = f"http://127.0.0.1:{port}"
        try:
            initial_health = _wait_for_health(base, process)
            initial_encode = _request(base, "POST", "/encode", {"number": q["number"]})
            before_upgrade_decode = _request(base, "POST", "/decode", {"roman": q["roman"]})

            _switch(current, targets["2.0.0"])
            upgraded_health = _wait_for_health(base, process)
            upgraded_encode = _request(base, "POST", "/encode", {"number": q["number"]})
            upgraded_decode = _request(base, "POST", "/decode", {"roman": q["roman"]})

            _switch(current, targets["1.0.0"])
            restored_health = _wait_for_health(base, process)
            restored_encode = _request(base, "POST", "/encode", {"number": q["number"]})
            restored_decode = _request(base, "POST", "/decode", {"roman": q["roman"]})
            result = {
                "initial_version": initial_health[1]["version"],
                "initial_health_status": initial_health[0],
                "initial_encode_status": initial_encode[0],
                "initial_encode": initial_encode[1],
                "v1_decode_status": before_upgrade_decode[0],
                "upgraded_version": upgraded_health[1]["version"],
                "upgrade_health_status": upgraded_health[0],
                "upgrade_encode_status": upgraded_encode[0],
                "upgrade_encode": upgraded_encode[1],
                "upgrade_decode_status": upgraded_decode[0],
                "upgrade_decode": upgraded_decode[1],
                "restored_version": restored_health[1]["version"],
                "restore_health_status": restored_health[0],
                "restore_encode_status": restored_encode[0],
                "restore_encode": restored_encode[1],
                "restored_decode_status": restored_decode[0],
                "wheel_sha256": installed_digests,
                "service_bind_host": "127.0.0.1",
                "service_port": port,
                "installed_in_temporary_directory": True,
            }
        finally:
            process.terminate()
            process.wait(timeout=5)
            if process.stderr is not None:
                process.stderr.close()
    if (result["initial_version"], result["upgraded_version"], result["restored_version"]) != ("1.0.0", "2.0.0", "1.0.0"):
        raise RuntimeError("local version switch and restore did not produce the requested version sequence")
    if result["upgrade_decode_status"] != 200 or result["restored_decode_status"] != 404:
        raise RuntimeError("service API behavior does not match the installed package version")
    return {"result": result}
