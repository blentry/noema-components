"""Exact hypergeometric inference conditional on a preselected sampling design."""

import json
from fractions import Fraction
from hashlib import sha256
from math import comb

PREMISES = [
    "sample IDs selected uniformly without replacement before outcomes",
    "one correctly classified outcome per sampled unit, all sampled units retained",
]


def q(value):
    if type(value) not in (int, float, str):
        raise ValueError("Expected finite rational confidence and target")
    return Fraction(str(value))


def run(values, parameters):
    request = values["request"]
    report = {"scope": request["scope"], "basis": request["basis"]}
    try:
        sample = request["sample"]
        if not isinstance(sample, bytes):
            raise TypeError("Sample must be pinned JSON bytes")
        sample = json.loads(sample)
        if json.dumps(sample, sort_keys=True, allow_nan=False) != json.dumps(
            values["actual"], sort_keys=True, allow_nan=False
        ):
            raise ValueError("Returned observations differ from the fixed input sample")
        protocol = request["parameters"]
        if set(protocol) != {
            "port",
            "input",
            "population_ref",
            "sample_ids",
            "alpha",
            "minimum_fraction",
        }:
            raise ValueError("Incomplete finite-population protocol")
        rows, population, ids = (
            sample["observations"],
            sample["population"],
            protocol["sample_ids"],
        )
        if (
            not isinstance(rows, list)
            or not rows
            or not isinstance(population, list)
            or not all(isinstance(i, str) and i for i in population)
            or len(set(population)) != len(population)
            or not isinstance(ids, list)
            or any(
                not isinstance(row, dict)
                or set(row) != {"id", "success"}
                or not isinstance(row["id"], str)
                or type(row["success"]) is not bool
                for row in rows
            )
            or ids != [row["id"] for row in rows]
            or len(set(ids)) != len(ids)
            or not set(ids) <= set(population)
        ):
            raise ValueError(
                "Missing, repeated, unplanned or misclassified sampling units"
            )
        population_ref = (
            "sha256:"
            + sha256(
                json.dumps(
                    population, ensure_ascii=False, separators=(",", ":")
                ).encode()
            ).hexdigest()
        )
        if population_ref != protocol["population_ref"]:
            raise ValueError("Population differs from the fixed protocol")
        alpha, minimum = q(protocol["alpha"]), q(protocol["minimum_fraction"])
        if not 0 < alpha < 1 or not 0 < minimum <= 1:
            raise ValueError("Invalid confidence or target")
        size, draws, successes = (
            len(population),
            len(rows),
            sum(row["success"] for row in rows),
        )
        target = size * minimum
        null = (target.numerator - 1) // target.denominator
        count = sum(
            comb(null, i) * comb(size - null, draws - i)
            for i in range(max(successes, draws - (size - null)), min(null, draws) + 1)
        )
        probability = Fraction(count, comb(size, draws))
        certificate = {
            "method": "finite_population_hypergeometric",
            "populationDigest": population_ref,
            "sampleIds": ids,
            "successes": successes,
            "sampleSize": draws,
            "populationSize": size,
            "nullMaxSuccesses": null,
            "pValue": str(probability),
            "alpha": str(alpha),
            "minimumFraction": str(minimum),
            "inference": "conditional_on_sampling_design",
        }
        decision = (
            {
                "verdict": "pass",
                "code": "conditional_on_sampling_design",
                "conditions": PREMISES,
            }
            if probability <= alpha
            else {
                "verdict": "unknown",
                "code": "unverified_certificate",
                "detail": "The sample does not establish the requested success fraction",
            }
        )
        report.update(decision=decision, certificate=certificate)
    except (ValueError, KeyError, TypeError, ArithmeticError) as exc:
        report["decision"] = {
            "verdict": "unknown",
            "code": "unverified_certificate",
            "detail": str(exc),
        }
    return {"result": report}
