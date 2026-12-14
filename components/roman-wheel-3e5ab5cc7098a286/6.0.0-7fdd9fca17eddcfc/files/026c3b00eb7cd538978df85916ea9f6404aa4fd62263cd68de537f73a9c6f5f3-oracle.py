"""Use frozen public answers and exact qualified distribution digests."""
import base64
import hashlib
import json


def check(outputs, parameters):
    try:
        r = outputs["result"]
        q = parameters["inputs"]["request"]
        ref = parameters["reference"]
        if isinstance(ref, (bytes, bytearray)):
            ref = json.loads(ref)
        return (q == outputs.get("request", q)
                and ref["installed_version"] == q["version"]
                and len(ref["encodings"]) == len(q["numbers"])
                and all(r[k] == ref[k] for k in ("encodings", "installed_version", "decoded", "canonical_passed", "sha256"))
                and hashlib.sha256(base64.b64decode(r["wheel_base64"], validate=True)).hexdigest() == ref["sha256"])
    except (ValueError, KeyError, TypeError):
        return False
