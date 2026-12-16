#!/usr/bin/python3
"""Build current Python and heat-pump products and replay them independently."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import product_replay
from accept_studies import completed, fixture, run
from noema import api, components
from noema.model import canonical, digest
from qualify_library import configure_runtimes

ROOT = Path(__file__).resolve().parents[1]


def python_product(project, library):
    inputs = {
        "masses": {"mass_kg": 1000, "rotating_mass_kg": 100},
        "build": {
            "filename": "wheel.pyz",
            "probe": {
                "acceleration_mps2": 1,
                "resistance_N": 50,
                "projection": 0.01,
                "distance_m": 10,
            },
        },
    }
    result = completed(
        run(
            project,
            library,
            "urn:noema:study:python-production",
            "wheel-product",
            inputs,
        )
    )
    product = result["outputs"]["product"]["value"]
    product_replay_result = product_replay.python_product(
        project / "wheel", product, ROOT / "authoring/transport/longitudinal-balance"
    )
    bad = {**inputs, "masses": {**inputs["masses"], "mass_flow_kg_s": 4}}
    rejected = run(
        project,
        library,
        "urn:noema:study:python-production",
        "wheel-variable-mass",
        bad,
    )
    if rejected["status"] != "failed":
        raise AssertionError(rejected)
    return {"run": result, "independent": product_replay_result, "rejected": rejected}


def heat_pump(project, library, runtime_root):
    roots = []
    for policy, case_id in (
        ("proportional", "same-day-ifc-baseline-feedback-clock-fault"),
        ("threshold", "same-day-threshold-feedback-clock-fault"),
    ):
        case = fixture("building/boptest-building-energy-closed-loop", case_id)
        result = completed(
            run(
                project,
                library,
                "urn:noema:study:heat-pump-comparison",
                "heat-pump-" + policy,
                {
                    "request": case["inputs"]["request"],
                    "policy": policy,
                    "samples": {
                        "samples": [
                            {
                                "time_s": 0,
                                "predicted_zone_temperature_c": 18.0,
                                "occupied": True,
                            }
                        ]
                    },
                },
            )
        )
        report = result["outputs"]["report"]
        if report["inputs"]["policy"] != case["inputs"]["policy"]:
            raise AssertionError("The selected controller revision changed")
        if [item["policy_calls"] for item in report["value"]["scenarios"]] != [
            0,
            96,
            96,
        ]:
            raise AssertionError(report["value"]["scenarios"])
        component = components.resolve(
            "urn:noema:component:boptest-building-energy-closed-loop", [library]
        )
        checker = next(
            item for item in component.definition["cases"] if item["id"] == case_id
        )["checker"]
        from noema import drivers

        observed = drivers.execute(
            checker,
            {"report": report},
            directory=Path(component.directory),
            project_root=project,
            read={}.get,
            write=digest,
        )
        if observed["value"] is not True:
            raise AssertionError(observed)
        replay = product_replay.feedback(
            project / "products" / policy,
            library,
            report,
            Path(runtime_root) / "env/building/bin/python",
        )
        roots.append({"policy": policy, "run": result, "independent": replay})
    if (
        roots[0]["run"]["outputs"]["report"]["value"]
        == roots[1]["run"]["outputs"]["report"]["value"]
    ):
        raise AssertionError(
            "Two different heat-pump policies produced identical records"
        )
    return roots


def main(project, library, runtime_root):
    project, library = Path(project).resolve(), Path(library).resolve()
    project.mkdir(parents=True, exist_ok=True)
    api.open_project(str(project), libraries=[str(library)])
    configure_runtimes(project, runtime_root)
    result = {
        "format": "noema.product-acceptance/1",
        "library_digest": digest((library / "library.json").read_bytes()),
        "python": python_product(project, library),
        "heat_pump": heat_pump(project, library, runtime_root),
    }
    (project / "products.json").write_bytes(canonical(result))
    print(
        json.dumps(
            {
                "python": result["python"]["independent"],
                "heat_pump": [item["policy"] for item in result["heat_pump"]],
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("library", type=Path)
    parser.add_argument("--runtime-root", type=Path, required=True)
    arguments = parser.parse_args()
    main(arguments.project, arguments.library, arguments.runtime_root)
