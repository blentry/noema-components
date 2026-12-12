"""Train and replay a Euclidean nearest-centroid classifier from pinned UCI data."""
import base64
import hashlib
import json
import math
from pathlib import Path

RES = Path(__file__).resolve().parent / "resources"
TRAIN_SHA = "e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd"
TEST_SHA = "6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8"
MODEL_SHA = "45e74d4ef8ecf5f402fc7f62d2241e628441914b9e060e9d5c302304ac923aea"


def _load(filename, expected_sha):
    raw = (RES / filename).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError(f"{filename} digest mismatch")
    rows = []
    for line in raw.decode("ascii").splitlines():
        values = [int(value) for value in line.split(",")]
        if len(values) != 65 or any(not 0 <= pixel <= 16 for pixel in values[:64]) or not 0 <= values[-1] <= 9:
            raise ValueError(f"invalid UCI Optical Digits row in {filename}")
        rows.append((values[:64], values[-1]))
    return rows


def _centroids(training):
    sums = [[0] * 64 for _ in range(10)]
    counts = [0] * 10
    for features, label in training:
        counts[label] += 1
        for index, value in enumerate(features):
            sums[label][index] += value
    return [[total / count for total in row] for row, count in zip(sums, counts)], counts


def _predict(features, centroids):
    best_label = 0
    best_distance = math.inf
    for label, centroid in enumerate(centroids):
        distance = sum((actual - expected) ** 2 for actual, expected in zip(features, centroid))
        if distance < best_distance:
            best_label, best_distance = label, distance
    return best_label


def run(inputs, parameters):
    if type(inputs) is not dict or set(inputs) != {"request"}:
        raise ValueError("expected request")
    q = inputs["request"]
    queries = q.get("queries") if type(q) is dict else None
    if not isinstance(queries, list) or not queries:
        raise ValueError("request.queries must be a non-empty list of 64-pixel vectors")
    if any(not isinstance(row, list) or len(row) != 64 or any(type(x) is not int or not 0 <= x <= 16 for x in row) for row in queries):
        raise ValueError("each query must contain 64 integer intensities in 0..16")
    training = _load("optdigits.tra", TRAIN_SHA)
    testing = _load("optdigits.tes", TEST_SHA)
    centroids, counts = _centroids(training)
    confusion = [[0] * 10 for _ in range(10)]
    for features, actual in testing:
        confusion[actual][_predict(features, centroids)] += 1
    correct = sum(confusion[index][index] for index in range(10))
    model = {
        "algorithm": "Euclidean nearest class centroid",
        "classes": list(range(10)), "feature_count": 64, "feature_range": [0, 16],
        "training_count_by_class": counts, "centroids": centroids, "training_sha256": TRAIN_SHA,
    }
    model_bytes = (json.dumps(model, sort_keys=True, separators=(",", ":")) + "\n").encode()
    if hashlib.sha256(model_bytes).hexdigest() != MODEL_SHA:
        raise ValueError("retrained model differs from the pinned model artifact")
    if (RES / "optdigits-centroid-v1.json").read_bytes() != model_bytes:
        raise ValueError("pinned model artifact differs from this reproducible fit")
    return {"result": {
        "model_base64": base64.b64encode(model_bytes).decode(),
        "model_sha256": hashlib.sha256(model_bytes).hexdigest(),
        "training_rows": len(training), "test_rows": len(testing),
        "training_sha256": TRAIN_SHA, "test_sha256": TEST_SHA,
        "test_correct": correct, "test_accuracy": correct / len(testing),
        "confusion_matrix": confusion, "predictions": [_predict(query, centroids) for query in queries],
        "algorithm": model["algorithm"],
    }}
