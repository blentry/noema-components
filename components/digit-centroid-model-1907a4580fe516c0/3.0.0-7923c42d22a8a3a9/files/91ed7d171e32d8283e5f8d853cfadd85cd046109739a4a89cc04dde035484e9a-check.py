"""Recompute dataset statistics and predictions without importing the trainer."""
import base64
import hashlib
import json
import math
from pathlib import Path

RES = Path(__file__).resolve().parent / "resources"
TRAIN_SHA = "e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd"
TEST_SHA = "6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8"
MODEL_SHA = "45e74d4ef8ecf5f402fc7f62d2241e628441914b9e060e9d5c302304ac923aea"


def _rows(name):
    with (RES / name).open(encoding="ascii") as source:
        for line in source:
            row = tuple(map(int, line.strip().split(",")))
            if len(row) != 65:
                raise ValueError("dataset row width changed")
            yield row[:64], row[64]


def _classify(vector, means):
    distances = []
    for center in means:
        distance = 0.0
        for j in range(64):
            difference = vector[j] - center[j]
            distance += difference * difference
        distances.append(distance)
    return min(range(10), key=distances.__getitem__)


def check(outputs, parameters):
    try:
        q = outputs.get("request", parameters["inputs"]["request"])
        r = outputs["result"]
        reference = parameters.get("reference")
        if "request" in outputs and q != parameters["inputs"]["request"]:
            return False
        train_raw = (RES / "optdigits.tra").read_bytes()
        test_raw = (RES / "optdigits.tes").read_bytes()
        if hashlib.sha256(train_raw).hexdigest() != TRAIN_SHA or hashlib.sha256(test_raw).hexdigest() != TEST_SHA:
            return False
        rows, test = list(_rows("optdigits.tra")), list(_rows("optdigits.tes"))
        totals, counts = [[0] * 64 for _ in range(10)], [0] * 10
        for x, label in rows:
            counts[label] += 1
            for j, value in enumerate(x):
                totals[label][j] += value
        means = [[value / counts[label] for value in totals[label]] for label in range(10)]
        model_raw = base64.b64decode(r["model_base64"], validate=True)
        model = json.loads(model_raw)
        if (hashlib.sha256(model_raw).hexdigest() != r["model_sha256"]
                or r["model_sha256"] != MODEL_SHA
                or (RES / "optdigits-centroid-v1.json").read_bytes() != model_raw):
            return False
        if model["centroids"] != means or model["training_count_by_class"] != counts or model["training_sha256"] != TRAIN_SHA:
            return False
        confusion = [[0] * 10 for _ in range(10)]
        for vector, actual in test:
            confusion[actual][_classify(vector, means)] += 1
        correct = sum(confusion[i][i] for i in range(10))
        if r["confusion_matrix"] != confusion or r["test_correct"] != correct or r["test_rows"] != len(test):
            return False
        if not math.isclose(r["test_accuracy"], correct / len(test), rel_tol=1e-13, abs_tol=1e-15):
            return False
        computed = {
            "training_rows": len(rows), "test_rows": len(test), "test_correct": correct,
            "test_accuracy": correct / len(test), "confusion_matrix": confusion,
            "predictions": [_classify(v, means) for v in q["queries"]],
            "training_sha256": TRAIN_SHA, "test_sha256": TEST_SHA,
        }
        return all((reference is None or reference.get(key) == value) and r.get(key) == value for key, value in computed.items())
    except (KeyError, ValueError, TypeError, OSError, IndexError, ZeroDivisionError):
        return False
