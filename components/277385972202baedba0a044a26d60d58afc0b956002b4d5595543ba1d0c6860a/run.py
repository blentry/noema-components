"""Build a reproducible pure-Python wheel and exercise its installed public API."""
import base64
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

RES = Path(__file__).resolve().parent / "resources"
NAME = "field_roman"
CANONICAL = "27861b656f2add62bc13300a8e21dd82d27f176382f1acc86079ec2321f83c7f"


def build(version):
    dist = f"{NAME}-{version}.dist-info"
    code = (RES / "encoder.py").read_bytes()
    if version == "2.0.0":
        code += b"\n\n" + (RES / "decoder.py").read_bytes()
    files = {
        f"{NAME}/__init__.py": code,
        f"{dist}/METADATA": (f"Metadata-Version: 2.1\nName: field-roman\nVersion: {version}\n"
                              "Summary: Integer to Roman numeral conversion\nLicense: MIT\n"
                              "Requires-Python: >=3.8\n\n").encode(),
        f"{dist}/WHEEL": b"Wheel-Version: 1.0\nGenerator: digital-authoring\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        f"{dist}/LICENSE": (RES / "LICENSE.txt").read_bytes(),
    }
    record = io.StringIO(newline="")
    writer = csv.writer(record, lineterminator="\n")
    for path, data in sorted(files.items()):
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
        writer.writerow((path, "sha256=" + digest, len(data)))
    writer.writerow((f"{dist}/RECORD", "", ""))
    files[f"{dist}/RECORD"] = record.getvalue().encode()
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for path, data in sorted(files.items()):
            entry = zipfile.ZipInfo(path, (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data)
    return f"{NAME}-{version}-py3-none-any.whl", stream.getvalue()


PROBE = """
import importlib.metadata as md, json, pathlib, sys
target = pathlib.Path(sys.argv[1]).resolve()
sys.path.insert(0, str(target))
import field_roman
assert target == pathlib.Path(field_roman.__file__).resolve().parent.parent
nums = json.load(sys.stdin)
words = [field_roman.encode(n) for n in nums]
print(json.dumps(dict(version=md.version('field-roman'), encodings=words,
    roundtrip=[field_roman.decode(w) for w in words] if hasattr(field_roman,'decode') else None)))
"""


def run(inputs, parameters):
    if type(inputs) is not dict or set(inputs) != {"request"}:
        raise ValueError("expected request")
    q = inputs["request"]
    if type(q) is not dict or set(q) != {"version", "numbers"} or q["version"] not in ("1.0.0", "2.0.0"):
        raise ValueError("specify version and numbers")
    nums = q["numbers"]
    if not isinstance(nums, list) or not nums or any(type(n) is not int or not 1 <= n <= 3999 for n in nums):
        raise ValueError("expected one or more integers in 1..3999")
    canonical = (RES / "canonical-data.json").read_bytes()
    if hashlib.sha256(canonical).hexdigest() != CANONICAL:
        raise ValueError("canonical corpus digest mismatch")
    fixtures = json.loads(canonical)["cases"]
    trials = [c["input"]["number"] for c in fixtures]
    filename, data = build(q["version"])
    pinned_wheel = (RES / filename).read_bytes()
    if data != pinned_wheel:
        raise ValueError("rebuilt wheel differs from the pinned installable artifact")
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        wheel = root / filename
        wheel.write_bytes(data)
        target = root / "installed"
        subprocess.run([sys.executable, "-I", "-m", "pip", "--isolated", "--disable-pip-version-check",
                        "install", "--no-index", "--no-deps", "--no-compile", "--no-cache-dir",
                        "--target", str(target), str(wheel)], cwd=root, check=True, capture_output=True, timeout=60)
        proc = subprocess.run([sys.executable, "-I", "-B", "-c", PROBE, str(target)], cwd=root,
                              input=json.dumps(trials + nums), text=True, check=True, capture_output=True, timeout=15)
    probe = json.loads(proc.stdout)
    if (probe["version"] != q["version"] or probe["encodings"][:len(trials)] != [c["expected"] for c in fixtures]
            or (q["version"] == "2.0.0" and probe["roundtrip"] != trials + nums)):
        raise ValueError("installed wheel failed public examples or inversion")
    return {"result": {"filename": filename, "wheel_base64": base64.b64encode(data).decode(),
                       "sha256": hashlib.sha256(data).hexdigest(), "installed_version": probe["version"],
                       "canonical_passed": len(trials), "encodings": probe["encodings"][len(trials):],
                       "decoded": None if probe["roundtrip"] is None else probe["roundtrip"][len(trials):]}}
