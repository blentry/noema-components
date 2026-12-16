"""Count success assignments for a fixed sample, independently of the sample count."""

import json
from fractions import Fraction
from hashlib import sha256
from math import comb


def check(values, parameters):
    request, report = values["request"], values["report"]
    if (
        report.get("scope") != request["scope"]
        or report.get("basis") != request["basis"]
    ):
        return False
    try:
        if not isinstance(request["sample"], bytes):
            raise TypeError("Unfixed sample")
        sample, protocol = json.loads(request["sample"]), request["parameters"]
        population, rows, ids = (
            sample["population"],
            sample["observations"],
            protocol["sample_ids"],
        )
        if (
            set(protocol)
            != {
                "port",
                "input",
                "population_ref",
                "sample_ids",
                "alpha",
                "minimum_fraction",
            }
            or json.dumps(values["actual"], sort_keys=True, allow_nan=False)
            != json.dumps(sample, sort_keys=True, allow_nan=False)
            or not isinstance(rows, list)
            or not rows
            or not isinstance(population, list)
            or not isinstance(ids, list)
            or not all(isinstance(name, str) and name for name in population)
            or len(set(population)) != len(population)
            or len(set(ids)) != len(ids)
            or any(
                not isinstance(row, dict)
                or set(row) != {"id", "success"}
                or not isinstance(row["id"], str)
                or type(row["success"]) is not bool
                for row in rows
            )
            or ids != [row["id"] for row in rows]
            or not set(ids) <= set(population)
        ):
            raise ValueError("Invalid population or sample")
        population_ref = (
            "sha256:"
            + sha256(
                json.dumps(
                    population, ensure_ascii=False, separators=(",", ":")
                ).encode()
            ).hexdigest()
        )
        if population_ref != protocol["population_ref"]:
            raise ValueError("Population digest differs")

        def f(value):
            if isinstance(value, bool) or not isinstance(value, (int, float, str)):
                raise TypeError("Invalid rational")
            return Fraction(str(value))

        alpha, minimum = f(protocol["alpha"]), f(protocol["minimum_fraction"])
        if not 0 < alpha < 1 or not 0 < minimum <= 1:
            raise ValueError("Invalid confidence")
        size, draws, successes = (
            len(population),
            len(ids),
            sum(row["success"] for row in rows),
        )
        null = -(-size * minimum // 1) - 1
        # Count assignments of K successes to N fixed positions. This is the
        # same probability space normalized differently from the producer.
        count = sum(
            comb(draws, i) * comb(size - draws, null - i)
            for i in range(max(successes, null - (size - draws)), min(draws, null) + 1)
        )
        probability = Fraction(count, comb(size, null))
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
    except (ValueError, KeyError, TypeError, ArithmeticError):
        return (
            report.get("decision", {}).get("verdict") == "unknown"
            and report.get("decision", {}).get("code") == "unverified_certificate"
            and "certificate" not in report
            and "conditions" not in report.get("decision", {})
        )
    if report.get("certificate") != certificate:
        return False
    decision = report.get("decision", {})
    if probability <= alpha:
        return decision == {
            "verdict": "pass",
            "code": "conditional_on_sampling_design",
            "conditions": [
                "sample IDs selected uniformly without replacement before outcomes",
                "one correctly classified outcome per sampled unit, all sampled units retained",
            ],
        }
    return (
        decision.get("verdict") == "unknown"
        and decision.get("code") == "unverified_certificate"
        and "conditions" not in decision
    )
