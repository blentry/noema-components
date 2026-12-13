"""Independent reference using class-conditional means and direct squared loss."""
import base64
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "resources"
EXPECTED = {
    "optdigits.tra": "e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd",
    "optdigits.tes": "6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8",
}
MODEL_SHA = "45e74d4ef8ecf5f402fc7f62d2241e628441914b9e060e9d5c302304ac923aea"


def _reference():
    data = {}
    for name, digest in EXPECTED.items():
        raw = (ROOT / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("pinned digits corpus changed")
        data[name] = [[int(x) for x in line.split(",")] for line in raw.decode("ascii").splitlines()]
    totals, counts = [[0] * 64 for _ in range(10)], [0] * 10
    for row in data["optdigits.tra"]:
        label = row[64]
        counts[label] += 1
        for column in range(64):
            totals[label][column] += row[column]
    means = [[value / counts[label] for value in totals[label]] for label in range(10)]

    def predict(vector):
        best_loss, best_label = float("inf"), 0
        for label, mean in enumerate(means):
            loss = 0.0
            for column in range(64):
                difference = mean[column] - vector[column]
                loss += difference * difference
            if loss < best_loss:
                best_loss, best_label = loss, label
        return best_label

    matrix = [[0] * 10 for _ in range(10)]
    for row in data["optdigits.tes"]:
        matrix[row[64]][predict(row[:64])] += 1
    return means, counts, matrix, predict


def check(outputs, parameters):
    try:
        q = parameters["inputs"]["request"]
        reference = parameters["reference"]
        result = outputs["result"]
        if "request" in outputs and outputs["request"] != q:
            return False
        means, counts, matrix, predict = _reference()
        raw = base64.b64decode(result["model_base64"], validate=True)
        model = json.loads(raw)
        if hashlib.sha256(raw).hexdigest() != MODEL_SHA or (ROOT / "optdigits-centroid-v1.json").read_bytes() != raw:
            return False
        correct = sum(matrix[i][i] for i in range(10))
        predictions = [predict(vector) for vector in q["queries"]]
        values = {"training_rows": sum(counts), "test_rows": sum(map(sum, matrix)),
                  "test_correct": correct, "test_accuracy": correct / sum(map(sum, matrix)),
                  "confusion_matrix": matrix, "predictions": predictions,
                  "training_sha256": EXPECTED["optdigits.tra"],
                  "test_sha256": EXPECTED["optdigits.tes"],
                  "model_sha256": hashlib.sha256(raw).hexdigest()}
        return (all(reference.get(key) == value and result.get(key) == value for key, value in values.items())
                and model["centroids"] == means and model["training_count_by_class"] == counts)
    except (KeyError, ValueError, TypeError, OSError, IndexError, ZeroDivisionError):
        return False
