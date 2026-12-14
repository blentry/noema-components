"""Branch a water study on price or a recorded action, only through public MCP calls."""

import argparse
import asyncio
from pathlib import Path

from catalog import write
from natural_studies import fixture
from qualify import connect, require
from study import advance

CONCEPT = "urn:noema:concept:"
REL = "urn:noema:relation:"
FACTS = CONCEPT + "TwoDayWaterFacts"
PRICE = CONCEPT + "SecondDayWaterTariff"
INTERVAL = CONCEPT + "SecondDayWaterPriceRange"
SCHEDULE = CONCEPT + "TwoDayWaterSchedule"
CERT = CONCEPT + "WaterExchangeCertificate"
QUOTE = CONCEPT + "WaterPriceProof"
MODEL = CONCEPT + "FiniteLinearProgram"
POINT = CONCEPT + "FiniteLinearCandidate"
PROOF = CONCEPT + "FiniteLinearProof"
EXCHANGE = "urn:noema:component:water-exchange-certificate:6.0.0"
PRICE_PROOF = "urn:noema:component:water-price-proof:6.0.0"
LINEAR = "urn:noema:component:finite-linear-proof:6.0.0"


def question(relation, arguments, scope="two-day-water"):
    return {
        "relation": REL + relation,
        "arguments": arguments,
        "scope": "urn:noema:scope:" + scope,
    }


SUBJECT = {"facts": FACTS, "schedule": SCHEDULE}
SERVICE = [question(k, SUBJECT) for k in ("water-supply", "feasible")]
ECONOMICS = [
    question(k, SUBJECT | {"price": INTERVAL})
    for k in ("cost-consistent", "optimal-for-all-prices", "optimal")
]
MATH = [
    question(k, {"model": MODEL, "candidate": POINT}, "bounded-linear")
    for k in ("feasible", "cost-consistent", "relaxation-bound", "optimal")
]


METHODS = {
    EXCHANGE: "Check two-day conservation and the exchange threshold for the recorded first day.",
    PRICE_PROOF: "Check the same schedule over the supplied closed price interval, including endpoint witnesses.",
    LINEAR: "Verify supplied points, row multipliers and integer cost closure independently of search.",
}


async def execute(call, root, name, facts, *, adopt, decide, prior=None, target=None):
    receipt, run = await advance(
        call, root / "water" / name, facts, target=target, prior=prior,
        methods={key: METHODS[key] for key in adopt} if not prior else None,
        decide=decide,
    )
    decisions = run["decisions"]
    require(
        len(decisions) == len(decide) and all(item["evidence"] for item in decisions),
        decisions,
    )
    verdicts = {
        item["relation"].removeprefix(REL): item["verdict"] for item in decisions
    }
    require(
        run["accepted"] is (None if "unknown" in verdicts.values() else True), verdicts
    )
    return receipt, run, verdicts


async def main(root, library):
    root.mkdir(parents=True, exist_ok=True)
    require(
        (library / "library.json").is_file(), "A populated staging library is required"
    )
    require(not any(root.iterdir()), "Use an empty engineering directory")
    case = fixture("earth/water-horizon-model", "shared-reservoir-two-days")
    facts = case["request"]
    after = fixture("earth/water-horizon-model", "first-day-already-purchased")[
        "request"
    ]
    fixed = fixture("earth/water-exchange-certificate", "exchange-threshold")["inputs"][
        "schedule"
    ]
    receipts, answers = {}, {}
    async with connect(root, library, root / ".noema/store") as call:
        project = await call("open-project")
        note = Path(project["tasks_dir"]) / "water.md"
        note.write_text(
            "# Two-day allocation\n\nSynthetic receipts only. No purchase is executed. See water/.\n\n"
        )

        async def study(name, values, **options):
            receipt, run, verdicts = await execute(
                call, root, name, values, **options
            )
            receipts[name] = receipt
            with note.open("a") as out:
                out.write(
                    f"- {name}: {receipt['goal']}, {receipt['plan']}, {receipt['execution']}\n"
                )
            return run, verdicts

        for name, lo, hi, whole, actual in (
            ("p8", 8, 8, "pass", "pass"),
            ("p5", 5, 5, "pass", "pass"),
            ("p3", 3, 3, "pass", "pass"),
            ("p2", 2, 2, "fail", "fail"),
            ("above", 4, 7, "pass", "pass"),
            ("mixed", 2, 5, "fail", "unknown"),
            ("executed", 2, 2, "pass", "pass"),
        ):
            values = {INTERVAL: {"lower": lo, "upper": hi}}
            start = name == "p8"
            recorded = name == "executed"
            if start:
                values.update({FACTS: facts, SCHEDULE: fixed})
            if recorded:
                values[FACTS] = after
            fresh = start or recorded
            run, judgments = await study(
                name,
                values,
                target=QUOTE,
                prior=receipts.get("p8"),
                adopt=[EXCHANGE, PRICE_PROOF],
                decide=SERVICE + ECONOMICS if fresh else ECONOMICS,
            )
            receipt = receipts[name]
            quote = run["data"][QUOTE]
            cert = quote["inputs"]["certificate"]
            result = quote["value"]
            if fresh:
                require(receipt["count"] == 2 and not receipt["reused"], receipt)
                require(
                    judgments["water-supply"] == judgments["feasible"] == "pass",
                    judgments,
                )
            else:
                require(
                    receipt["count"] == 1
                    and receipt["reused"]
                    == [
                        {
                            "execution": receipts["p8"]["execution"],
                            "key": CERT,
                            "concept": CERT,
                        }
                    ],
                    receipt,
                )
            require(
                cert["optimal_prices"]
                == {"lower": 1 if recorded else 3, "upper": None},
                cert,
            )
            require(
                cert["supply"]["delivered_m3"] == [10, 10]
                and cert["feasible"]["storage_m3"] == [10, 10, 0],
                cert,
            )
            require(
                judgments["cost-consistent"] == "pass"
                and result["cost"]["range"] == [40, 40],
                result,
            )
            require(
                judgments["optimal-for-all-prices"] == whole
                and judgments["optimal"] == actual,
                judgments,
            )
            if whole == "fail":
                require(
                    result["counterexample"]
                    == {
                        "price": 2,
                        "reservoir_m3": [10, 0],
                        "purchase_m3": [0, 10],
                        "cost": 30,
                    },
                    result,
                )
            if name == "p3":
                require(
                    result["tie"]["cost"] == 40
                    and result["tie"]["reservoir_m3"] == [10, 0],
                    result,
                )
            if name == "mixed":
                require(
                    any(q.get("concept") == PRICE for q in run["questions"]),
                    run["questions"],
                )
            answers[name] = {
                "decisions": judgments,
                "optimal_prices": cert["optimal_prices"],
                **result,
            }

        for name, state, p, cost in (
            ("joint8", facts, 8, 40),
            ("joint2", facts, 2, 30),
            ("remaining", after, 2, 40),
        ):
            run, judgments = await study(
                name,
                {FACTS: state, PRICE: {"unit_cost": p}},
                target=PROOF,
                adopt=[LINEAR],
                decide=MATH,
            )
            require(
                receipts[name]["count"] == 3 and set(judgments.values()) == {"pass"},
                receipts[name],
            )
            report = run["data"][PROOF]
            value = report["value"]
            require(
                value["cost"]["value"] == value["lower_bound"]["value"] == cost, value
            )
            require(run["data"][SCHEDULE]["cost"] == cost, run["data"][SCHEDULE])
            answers[name] = value
            if name == "joint8":
                external = {
                    MODEL: report["request"],
                    POINT: {
                        k: v
                        for k, v in report["inputs"]["candidate"].items()
                        if k != "dual"
                    },
                }

        run, judgments = await study(
            "unproved", external, target=PROOF, adopt=[LINEAR], decide=MATH
        )
        require(
            judgments
            == {
                "feasible": "pass",
                "cost-consistent": "pass",
                "relaxation-bound": "unknown",
                "optimal": "unknown",
            },
            judgments,
        )
        answers["unproved"] = run["data"][PROOF]["value"]
        integer = fixture("earth/finite-linear-solve", "integer-and-relaxation")[
            "request"
        ]
        run, judgments = await study(
            "ceiling",
            {MODEL: integer},
            target=PROOF,
            adopt=[LINEAR],
            decide=MATH
            + [question("integer-cost", {"model": MODEL}, "bounded-linear")],
        )
        proof = run["data"][PROOF]["value"]
        require(
            set(judgments.values()) == {"pass"}
            and proof["lower_bound"]["value"] == "13/4"
            and proof["optimal"]
            == {"verdict": "pass", "basis": "integer_ceiling", "bound": 4},
            proof,
        )
        answers["ceiling"] = proof
        write(root / "water.json", {"receipts": receipts, "answers": answers})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("library", type=Path)
    args = parser.parse_args()
    asyncio.run(main(args.project.resolve(), args.library.resolve()))
