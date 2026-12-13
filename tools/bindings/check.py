"""Run the pinned domain invariant in its declared local numerical environment."""

import json
import os
import subprocess
from pathlib import Path

PROBE = """
import json, sys
sys.path.insert(0, sys.argv[1])
import criterion
values = json.load(sys.stdin)
success = criterion.check(values, {"inputs": {k: v for k, v in values.items() if k != "result"}})
if type(success) is not bool:
    raise TypeError("A domain invariant must return bool")
print(json.dumps(success))
"""


def check(outputs, parameters):
    report = outputs["report"]
    # Qualification repeats this check with the delivered outputs alone.
    supplied = {"request": report["request"], **report.get("inputs", {})}
    if (
        ("request" in outputs and any(outputs.get(k) != v for k, v in supplied.items()))
        or report["scope"] != parameters["scope"]
    ):
        return False
    values = {**supplied, "result": report["value"]}
    profile = parameters.get("profile")
    if not profile:
        from .criterion import check as verify

        return verify(values, {"inputs": supplied})
    runtime = Path(
        os.environ.get("NOEMA_RUNTIME", Path.home() / ".local/share/noema/runtime")
    )
    folder = Path(__file__).parent
    completed = subprocess.run(
        [runtime / "env" / profile / "bin/python", "-I", "-B", "-c", PROBE, folder],
        input=json.dumps(values, allow_nan=False),
        capture_output=True,
        text=True,
        cwd=folder,
        timeout=300,
        check=False,
    )
    if completed.returncode:
        raise RuntimeError(
            f"criterion exited {completed.returncode}: {completed.stderr[-2000:]}"
        )
    return json.loads(completed.stdout)
