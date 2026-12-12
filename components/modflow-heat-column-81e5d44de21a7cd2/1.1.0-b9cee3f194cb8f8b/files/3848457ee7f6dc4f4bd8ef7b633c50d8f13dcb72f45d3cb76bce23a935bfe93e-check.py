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
success = criterion.check(values, {"inputs": {"request": values["request"]}})
if type(success) is not bool:
    raise TypeError("A domain invariant must return bool")
print(json.dumps(success))
"""


def check(outputs, parameters):
    report = outputs["report"]
    request = report["request"]
    if (
        outputs.get("request", request) != request
        or report["scope"] != parameters["scope"]
    ):
        return False
    values = {"request": request, "result": report["value"]}
    profile = parameters.get("profile")
    if not profile:
        from .criterion import check as verify

        return verify(values, {"inputs": {"request": request}})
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
