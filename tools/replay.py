"""Rebuild and qualify the portable engineering release on a fresh host directory."""

import argparse
import base64
import hashlib
import json
import math
import re
import subprocess
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PYTHON = "/usr/bin/python3"
ENV = [
    "/usr/bin/env",
    "NOEMA_RUNTIME=/runtime",
    "NOEMA_ASIC_ROOT=/runtime/asic",
    "MF6_EXE=/runtime/mf6/mf6",
    "OPENBLAS_NUM_THREADS=1",
    "OMP_NUM_THREADS=1",
    "PYTHONDONTWRITEBYTECODE=1",
    "/runtime/env/core/bin/python",
]
CAMPAIGN = "/kit/library/tools/campaign/"
N = "https://w3id.org/noema/"
BASELINE_PIN = "17d221c622bc06a2139b10317ac1d9dc7ca11ab71af01aac2766afd3a3dabf32"
PREVIOUS_INVENTORY = "d3f02de85cb27cc06e10fcf7a5d3efd05669da848e209e81238330ad219456af"
REVISIONS = {
    key: f"urn:noema:component:{key}:6.0.1"
    for key in (
        "motion-verify", "aqueous-mix-fill", "dissolution-f2", "fhir-r4-sampleddata-reader",
        "food-nutrition-balance", "mit-bih-ecg-playback", "mit-bih-ecg-signal-chain",
        "paqmon-holdout-calibration", "paqmon-sensor-calibration", "energyplus-5zone-annual",
        "dual-pump-pmod-stimulus", "medical-device",
    )
}
CORE_VERSION = "0.6.0"
SEMANTICS = "7.0.0"
METHOD_SUITES = (
    "tests.evidence.test_verification_methods",
    "tests.evidence.test_measurement_evidence",
    "tests.evidence.test_qualification_scope",
    "tests.evidence.test_evidence_scope",
    "tests.evidence.test_proposition_support",
    "tests.execution.test_research_history",
    "tests.knowledge.test_authoring",
    "tests.knowledge.test_usage",
    "tests.planning.test_solve",
    "tests.planning.test_extraction",
    "tests.planning.test_studies",
)
FORMATS = {
    "dual-pump-asic": ("gds_base64", "gds_sha256", "controller.gds"),
    "dual-pump-pmod-stimulus": (
        "artifact_bundle_base64",
        "artifact_bundle_sha256",
        "board.zip",
    ),
    "france-lambert93-reprojection": ("geopackage_base64", "artifact_sha256", "france.gpkg"),
    "survey-data-product": ("database_base64", "database_sha256", "antarctic-survey.sqlite"),
    "roman-wheel": ("wheel_base64", "sha256", None),
    "python-offline-product": ("archive_base64", "digest", None),
}


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate entry {key}")
        result[key] = value
    return result


def load(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def raw(value):
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).encode()


def artifact(value):
    return "urn:noema:blob:sha256:" + hashlib.sha256(raw(value)).hexdigest()


def context_digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def point(value, pointer):
    if not pointer:
        return value
    if not pointer.startswith("/") or re.search(r"~(?![01])", pointer):
        raise ValueError(f"Wrong decision pointer: {pointer}")
    for part in pointer[1:].split("/"):
        field = part.replace("~1", "/").replace("~0", "~")
        if isinstance(value, list) and re.fullmatch(r"0|[1-9]\d*", field):
            value = value[int(field)]
        else:
            value = value[field]
    return value


def products(kit, target, batches, *, verify=False):
    declarations = unique(
        (load(path)["key"], path) for path in (kit / "library/authoring").glob("*/*/spec.json")
    )
    source = declarations["roman-wheel"]
    wheels = unique(
        (Path(name).name, checksum(source.parent / name))
        for name in load(source)["resources"]
        if name.endswith(".whl")
    )
    if not wheels:
        raise ValueError("Missing declared wheel products")
    apps = unique(
        (case["id"], case["request"]["filename"])
        for case in load(declarations["python-offline-product"].with_name("cases.json"))
    )
    if not apps or any(not re.fullmatch(r"[\w-]+\.pyz", filename) for filename in apps.values()):
        raise ValueError("Invalid declared Python applications")
    output = target / "products"
    if not verify:
        output.mkdir()
    seen = {}
    for group, components in batches.items():
        for name in components.keys() & FORMATS.keys():
            field, key, filename = FORMATS[name]
            for case in components[name]:
                path = target / "results" / group / "artifacts" / name / (case + ".json")
                report = load(path)["value"]
                product = filename or report["filename"]
                data = base64.b64decode(report[field], validate=True)
                digest = hashlib.sha256(data).hexdigest()
                app = name == "python-offline-product"
                if (
                    not data
                    or ("sha256:" + digest if app else digest) != report[key]
                    or (app and apps[case] != product)
                    or (name == "roman-wheel" and wheels.get(product) != digest)
                    or seen.setdefault(product, digest) != digest
                ):
                    raise ValueError(f"Invalid product in {path}")
                if not verify:
                    (output / product).write_bytes(data)
    required = (
        {name for _, _, name in FORMATS.values() if name} | wheels.keys() | set(apps.values())
    )
    sums = output / "sha256.json"
    if verify and load(sums) != seen:
        raise ValueError("Invalid exported product digests")
    files = {**seen, "sha256.json": checksum(sums)} if verify else seen
    if seen.keys() != required or inventory(output) != files:
        raise ValueError("Incomplete product export")
    if not verify:
        sums.write_text(json.dumps(seen, sort_keys=True, indent=2) + "\n")


def inventory(kit, *, exclude_index=True):
    result = {}
    for file in sorted(kit.rglob("*")):
        if file.is_symlink():
            raise ValueError(f"Unexpected portable link {file}")
        if file.is_file() and not (exclude_index and file == kit / "inventory.json"):
            result[file.relative_to(kit).as_posix()] = checksum(file)
    return result


def continuity(previous, frozen, revisions):
    changed = []
    count = 0
    for key, item in previous.items():
        current = frozen.get(key)
        if not current or current["revision"] != revisions.get(key):
            raise ValueError(f"Missing or replaced component: {key}")
        cases = unique((c["id"], c) for c in current["cases"])
        for name, case in unique((c["id"], c) for c in item["cases"]).items():
            if name not in cases:
                raise ValueError(f"Missing prior case: {key}/{name}")
            if raw(case) != raw(cases[name]):
                changed.append(f"{key}/{name}")
            count += 1
    return {"revisions": len(previous), "cases": count, "changed": sorted(changed)}


def check_revision(previous, frozen, old_index, index):
    if previous.keys() != frozen.keys() or not REVISIONS.keys() <= previous.keys():
        raise ValueError("Changed component set")
    expected = {key: row["revision"] for key, row in previous.items()} | REVISIONS
    changes = continuity(previous, frozen, expected)
    if changes["changed"]:
        raise ValueError(f"Changed fixed cases: {changes['changed']}")
    before = unique((r["graph"], r) for r in old_index["revisions"])
    after = unique((r["graph"], r) for r in index["revisions"])
    if after.keys() != set(expected.values()) or len(after) != len(expected):
        raise ValueError("Library differs from exact revision list")
    for key, graph in expected.items():
        if key in REVISIONS:
            if graph == previous[key]["revision"] or frozen[key]["draft"] == previous[key]["draft"]:
                raise ValueError(f"Missing revision: {key}")
            for field in ("case_source", "cases"):
                if raw(frozen[key][field]) != raw(previous[key][field]):
                    raise ValueError(f"Changed qualification material: {key}/{field}")
        elif raw(frozen[key]) != raw(previous[key]) or raw(after[graph]) != raw(before[graph]):
            raise ValueError(f"Unexpected change in frozen release: {key}")
    return changes


def previous_release(kit):
    folder = kit / "verification/previous"
    if checksum(folder / "inventory.json") != PREVIOUS_INVENTORY:
        raise ValueError("Wrong previous kit inventory")
    pins = load(folder / "inventory.json")
    if (
        checksum(folder / "freeze.json") != pins["freeze.json"]
        or checksum(folder / "library.json") != pins["library/library.json"]
    ):
        raise ValueError("Previous freeze or library manifest changed")
    return load(folder / "freeze.json"), load(folder / "library.json")


def review_revisions(specs, original, previous):
    if specs.keys() != previous.keys():
        raise ValueError("Declarations differ from freeze")
    for old, keys in ((original, original.keys()), (previous, REVISIONS.keys())):
        for key in keys:
            spec = specs[key]
            revision = {"component": spec["component"], "graph": old[key]["revision"]}
            if spec["decision"]["choice"] != "revise" or revision not in spec["compared"]:
                raise ValueError(f"Missing explicit comparison with previous revision: {key}")


def release(kit):
    prior = kit / "verification/prior.json"
    if checksum(prior) != BASELINE_PIN:
        raise ValueError("Expected the complete 63-component, 129-case baseline")
    previous, old_index = previous_release(kit)
    frozen = load(kit / "freeze.json")
    original = load(prior)
    baseline = continuity(original, frozen, {k: row["revision"] for k, row in previous.items()} | REVISIONS)
    changes = check_revision(previous, frozen, old_index, load(kit / "library/library.json"))
    specs = unique(
        (spec["key"], spec)
        for path in (kit / "library/authoring").glob("*/*/spec.json")
        for spec in [load(path)]
    )
    review_revisions(specs, original, previous)
    core = kit / "core"
    project = tomllib.loads((core / "pyproject.toml").read_text())["project"]
    packages = tomllib.loads((core / "uv.lock").read_text())["package"]
    lock = load(core / "src/noema/datasets/ontology/lock.json")
    modules = unique((m["id"], m) for m in lock["noema_modules"])
    if (
        project["version"] != CORE_VERSION
        or [p["version"] for p in packages if p["name"] == "noema"] != [CORE_VERSION]
        or lock["noema_core_version"] != SEMANTICS
        or any(modules[name]["version"] != SEMANTICS for name in ("noema-core", "noema-shapes"))
    ):
        raise ValueError(f"Expected core {CORE_VERSION} with semantic version {SEMANTICS}")
    return {
        "core": project["version"],
        "semantics": lock["noema_core_version"],
        "baseline": {"sha256": BASELINE_PIN, **baseline},
        "previous": {"inventory_sha256": PREVIOUS_INVENTORY, "revised": REVISIONS, **changes},
    }


def groups(kit):
    library = kit / "library"
    result = subprocess.check_output(
        [PYTHON, "-I", library / "tools/verify_publication.py", library, "--schedule"]
    )
    batches = json.loads(result, object_pairs_hook=unique)
    missing = FORMATS.keys() - {key for batch in batches.values() for key in batch}
    if missing:
        raise ValueError(f"Missing product components: {sorted(missing)}")
    return batches


def check_install(target, installed, wheel):
    if installed != wheel:
        raise ValueError("Rebuilt core differs from frozen source inputs")
    packages = target / "env/core/lib/python3.12/site-packages"
    for name, digest in wheel["inputs"].items():
        if name.startswith("src/") and checksum(packages / name[4:]) != digest:
            raise ValueError(f"Installed core differs from source: {name}")


def check_runtime(kit, target):
    manifest = kit / "python/manifest.json"
    metadata = load(manifest)
    if metadata["core"] != "noema==" + CORE_VERSION:
        raise ValueError("Wrong runtime core wheel")
    expected = checksum(manifest)
    for profile in metadata["profiles"].keys() - {"build"}:
        installed = load(target / "env" / profile / "offline.json")
        if installed["manifest"] != expected or installed["profile"] != profile:
            raise ValueError(f"Unexpected runtime profile: {profile}")
        if profile == "core":
            check_install(target, installed["wheel"], metadata["wheels"][metadata["core"]])
    native = load(kit / "native/manifest.json")
    if load(target / "native/usr/share/noema/native.json") != {
        k: native[k] for k in ("system", "packages", "external")
    }:
        raise ValueError("Unexpected native runtime")
    for tool in native["external"]:
        executable = target / "native" / tool["executable"].lstrip("/")
        if checksum(executable) != tool["executable_sha256"]:
            raise ValueError(f"Unexpected native executable {executable}")
    for layer in ("asic", "mf6"):
        for name, digest in load(kit / layer / "manifest.json")["files"].items():
            if checksum(target / layer / name) != digest:
                raise ValueError(f"Unexpected {layer} runtime file {name}")


def check_results(kit, target, batches):
    results = target / "results"
    if {p.name for p in results.iterdir()} != batches.keys():
        raise ValueError("Incomplete or unexpected result groups")
    frozen = load(kit / "freeze.json")
    for group, batch in batches.items():
        project = results / group
        if load(project / "freeze.json") != {k: frozen[k] for k in batch}:
            raise ValueError(f"Unexpected group freeze: {group}")
        for key, names in batch.items():
            receipt = load(project / "receipts" / (key + ".json"))
            if sorted(c["id"] for c in receipt["cases"]) != sorted(names):
                raise ValueError(f"Wrong cases: {group}/{key}")


def check_reports(target, batches, audit, imports):
    expected = {key: len(ids) for batch in batches.values() for key, ids in batch.items()}
    total = sum(len(ids) for batch in batches.values() for ids in batch.values())
    if (
        audit["status"] != "passed"
        or imports["status"] != "passed"
        or audit["projects"] != len(batches)
        or audit["revisions"] != len(expected)
        or audit["unique_cases"] != sum(expected.values())
        or audit["receipts"] != total
        or audit["claim_results"] != 2 * total
        or imports["cases"] != total
        or sum(row["graphs"] for row in imports["projects"]) != audit["graphs"]
        or sum(row["blobs"] for row in imports["projects"]) != audit["objects"]
    ):
        raise ValueError("Incomplete qualification or reimport")
    projects = unique((p["project"], p) for p in imports["projects"])
    if projects.keys() != {"/runtime/results/" + group for group in batches}:
        raise ValueError("Wrong imported projects")
    workspaces = unique((p["workspace"], p) for p in projects.values())
    if any(Path(w).parent != Path("/runtime/imports") for w in workspaces):
        raise ValueError("Reimport must use separate projects")
    for group, batch in batches.items():
        result = projects["/runtime/results/" + group]
        export = load(target / "results" / group / "export.json")
        counts = {key: len(ids) for key, ids in batch.items()}
        if (
            result["repeated_import"] is not True
            or result["components"] != counts
            or result["cases"] != sum(counts.values())
            or any(result[k] != export[k] for k in ("graphs", "blobs"))
        ):
            raise ValueError(f"Incomplete reimport: {group}")


def test_count(log):
    text = log.read_text()
    counts = re.findall(r"^Ran ([1-9]\d*) tests? in ", text, re.MULTILINE)
    passed = re.findall(r"^test_.* \.\.\. ok$", text, re.MULTILINE)
    if counts != [str(len(passed))] or not text.rstrip().endswith("\nOK"):
        raise ValueError(f"Incomplete or skipped tests: {log}")
    return len(passed)


def check_tests(kit, target):
    expected = set()
    for path in (kit / "library/authoring").rglob("test_*.py"):
        folder = path.parent.parent if path.parent.name == "tests" else path.parent
        key = load(folder / "spec.json")["key"]
        log = target / "regressions" / f"{key}-{path.stem}.log"
        if log in expected:
            raise ValueError(f"Conflicting regression log: {log}")
        expected.add(log)
    if not expected or expected != set((target / "regressions").iterdir()):
        raise ValueError("Incomplete regression suites")
    log = target / "methods.log"
    methods = set(re.findall(r"\((tests\.\w+\.test_\w+)\.", log.read_text()))
    if methods != set(METHOD_SUITES):
        raise ValueError("Incomplete verification method suites")
    return {
        "component_suites": len(expected),
        "component_tests": sum(map(test_count, expected)),
        "method_tests": test_count(log),
    }


def plan_bindings(folder, plan):
    (document,) = load(folder / "plan-graph.json")
    if document["@id"] != plan:
        raise ValueError(f"Wrong plan graph: {folder}")
    nodes = unique((n["@id"], n) for n in document["@graph"])
    result = []
    for link in nodes[plan].get(N + "stageInput", []):
        binding = nodes[link["@id"]]
        row = []
        for key in ("fromExecution", "fromKey", "actualConcept"):
            (ref,) = binding[N + key]
            row.append(ref["@id"])
        result.append(tuple(row))
    (decision_plan,) = nodes[plan].get(N + "decisionPlan", [{"@value": "{}"}])
    return sorted(result), json.loads(decision_plan["@value"], object_pairs_hook=unique)


def check_decisions(request, run, plan):
    # These studies each adopt a single checked source per question.
    questions = request.get("decide", [])
    answers = run.get("decisions", [])
    entries = plan.get("decisions", [])
    if len(questions) != len(answers) or [entry["question"] for entry in entries] != questions:
        raise ValueError(f"Missing decision: {request['goal']}")
    for entry, answer in zip(entries, answers, strict=True):
        question = entry["question"]
        (proof,) = answer["evidence"]
        (source,) = entry["sources"]
        pointers = source["argument_pointers"]
        inputs = {arg: run["data"][key] for arg, key in question["arguments"].items()}
        identity = {key: question[key] for key in ("relation", "scope")}
        identity["contracts"] = entry["contracts"]
        identity["arguments"] = {
            arg: context_digest(point(data, pointers[arg])) for arg, data in inputs.items()
        }
        (claim,) = (c for c in run["claim_results"] if c["invocation"] == proof["event"])
        output = run["data"][proof["output"]]
        value = point(output, proof["pointer"])
        if (
            any(answer[k] != v for k, v in question.items())
            or any(proof[k] != v for k, v in source.items())
            or pointers.keys() != inputs.keys()
            or entry["contracts"].keys() != inputs.keys()
            or proof["materials"] != {arg: artifact(v) for arg, v in inputs.items()}
            or answer["identity"] != identity
            or answer["proposition"] != "urn:noema:proposition:" + context_digest(identity)
            or answer["conflicts"]
            or proof["conditions"]
            or proof["execution"] != run["execution"]
            or proof["graph"] not in request["adopt"]
            or proof["graph"] != claim["component_graph"]
            or proof["component"] != claim["component"]
            or proof["artifact"] != artifact(output)
            or proof["artifact"] not in {b["artifact"] for b in claim["bindings"]}
            or not proof["checks"]
            or proof["checks"] != claim["evidence"]
            or claim["verdict"] != "pass"
            or proof["verdict"] != value["verdict"]
            or answer["verdict"] != proof["verdict"]
            or proof["basis"] != value.get("basis")
        ):
            raise ValueError(f"Wrong decision evidence: {request['goal']} {question['relation']}")


def check_trial(folder, receipt):
    # The campaign stores one full round and a separate copy of each step.
    keys = ("draft", "proposal", "plan", "run")
    records = load(folder / "records.json")
    work = {k: load(folder / (k + ".json")) for k in keys}
    request = load(folder / "request.json")
    if (
        len(records["rounds"]) != 1
        or raw(request) != raw(records["request"])
        or raw(work["draft"]) != raw(records["draft"])
        or raw({k: records["rounds"][0][k] for k in keys}) != raw(work)
    ):
        raise ValueError(f"Receipt records differ: {folder}")
    draft, proposal, plan, run = (work[k] for k in keys)
    summary = load(folder / "advance.json")
    # The studies supply values and an independently chosen method. No routes or history keys.
    allowed = {
        "request",
        "task",
        "given",
        "want",
        "change",
        "base",
        "simulation",
        "decide",
        "adopt",
        "adoption_basis",
    }
    if (
        request.keys() - allowed
        or not request.get("request")
        or any(not isinstance(request.get(k, {}), dict) for k in ("given", "change"))
        or any(result.get("unverified") for result in (summary, proposal, plan, run))
        or any(row["semantic_check"]["status"] != "consistent" for row in (proposal, plan))
    ):
        raise ValueError(f"Unverified or manual study: {folder}")
    (chosen,) = (c for c in plan["candidates"] if c["id"] == plan["selected"])
    (offered,) = (c for c in proposal["candidates"] if c["id"] == receipt["candidate"])
    history, decision_plan = plan_bindings(folder, receipt["plan"])
    inherited = [p for step in chosen["steps"] for p in step["inputs"] if "execution" in p]
    used = {(p["execution"], p["data_key"]) for p in inherited}
    outputs = unique(
        (entry["goal_key"], run["data"][entry.get("mapped_key", entry["data_key"])])
        for entry in chosen["outputs"]
    )
    name = receipt["receipt"]
    fields = ("receipt", "goal", "judgment")
    questions = []
    for q in run.get("questions", []):
        if isinstance(q, dict) and "condition" in q:
            (issuer,) = (
                a for a in run["decisions"] for p in a["evidence"] if q in p.get("questions", [])
            )
            subject = issuer["proposition"]
            ident = "urn:noema:question:" + context_digest([name, subject, q])
            q = dict(q, id=ident, proposition=subject)
        questions.append(q)
    if (
        any(receipt[k] != summary[k] for k in fields)
        or any(summary[k + "s"] != [receipt[k]] for k in ("proposal", "plan", "execution"))
        or summary["base"] != request.get("base")
        or summary["status"] != run["status"]
        or summary["accepted"] is not run["accepted"]
        or summary["work"] != receipt["calls"]
        or raw(summary["outputs"]) != raw(outputs)
        or raw(summary["questions"]) != raw(questions)
        or any(
            raw(summary[k]) != raw(run.get(k, []))
            for k in ("claim_results", "decisions", "activities")
        )
        or not run["claim_results"]
        or run.get("claim_conditions")
        or run.get("output_conditions")
        or any(c["verdict"] != "pass" or not c["evidence"] for c in run["claim_results"])
        or name + "/run/0" != receipt["execution"]
        or "urn:noema:goal:" + context_digest(receipt["execution"]) != receipt["goal"]
        or draft["document"]["@id"] != receipt["goal"]
        or proposal["goal"] != receipt["goal"]
        or draft["missing_values"]
        or proposal["status"] != "proposed"
        or proposal["proposal_graph"] != receipt["proposal"]
        or receipt["count"] != len(receipt["calls"])
        or offered["calls"] != receipt["calls"]
        or chosen["calls"] != receipt["calls"]
        or plan["submitted_calls"] != receipt["calls"]
        or any(p.get("automatic") is not True for p in inherited)
        or history != sorted((s["execution"], s["key"], s["concept"]) for s in summary["reused"])
        or history != sorted((s["execution"], s["key"], s["concept"]) for s in receipt["reused"])
        or used != {(e, k) for e, k, _ in history}
        or plan["goal"] != receipt["goal"]
        or plan["status"] != "ready"
        or plan["plan_graph"] != receipt["plan"]
        or run["plan"] != receipt["plan"]
        or run["status"] != "completed"
        or run["steps"] != receipt["steps"]
        or run["judgment"] != receipt["judgment"]
        or run["execution"] != receipt["execution"]
    ):
        raise ValueError(f"Incomplete study: {folder}")
    (goal,) = (n for n in draft["document"]["@graph"] if n["@type"] == "Goal")
    questions = (
        json.loads(goal["decide"]["@value"], object_pairs_hook=unique) if "decide" in goal else []
    )
    adopted = [ref["@id"] for ref in goal.get("adopt", [])]
    basis = json.loads(goal.get("adoptionBasis", {}).get("@value", "{}"), object_pairs_hook=unique)
    parent = (
        "urn:noema:goal:" + context_digest(request["base"] + "/run/0")
        if "base" in request
        else None
    )
    if (
        request.get("decide", questions) != questions
        or sorted(request.get("adopt", adopted)) != sorted(adopted)
        or set(adopted) != basis.keys()
        or any(not row["reason"].strip() or not row["source"] for row in basis.values())
        or any(
            basis[key] != {"source": receipt["goal"], "reason": reason}
            for key, reason in request.get("adoption_basis", {}).items()
        )
        or parent != goal.get("revises", {}).get("@id")
    ):
        raise ValueError(f"Changed decision request: {folder}")
    check_decisions(
        {"goal": receipt["goal"], "decide": questions, "adopt": adopted}, run, decision_plan
    )
    return run, history


def invoice(run):
    report = run["data"]["urn:noema:concept:StorageGridCostComparison"]
    return raw({k: report[k] for k in ("request", "inputs", "value")})


def check_recalculation(name, record, revised, cold):
    bill = invoice(revised)
    if (
        invoice(cold) != bill
        or record["execution"] != cold["execution"]
        or record["bill"] != "sha256:" + hashlib.sha256(bill).hexdigest()
    ):
        raise ValueError(f"Different cold recomputation: {name}")


def check_studies(target):
    studies = load(target / "natural.json")
    receipts = studies["receipts"]
    expected = {
        "storage": (3, 0),
        "reprice": (1, 2),
        "redispatch": (2, 1),
        "reload": (3, 0),
        "rejudge": (1, 1),
        "cold-reprice": (3, 0),
        "cold-redispatch": (3, 0),
        "cold-reload": (3, 0),
        "cold-rejudge": (4, 0),
        "instrument": (2, 0),
        "detached": (1, 1),
    }
    if receipts.keys() != expected.keys() or studies["instrument"] != {
        "first": "pass",
        "detached": "unknown",
    }:
        raise ValueError("Incomplete natural studies")
    runs = {}
    for name, (calls, reused) in expected.items():
        receipt = receipts[name]
        folder = target / "natural" / name
        request = load(folder / "request.json")
        parent = {
            "reprice": "storage",
            "redispatch": "reprice",
            "reload": "redispatch",
            "rejudge": "reload",
            "detached": "instrument",
        }.get(name)
        if request.get("base") != (receipts[parent]["receipt"] if parent else None):
            raise ValueError(f"Wrong branch: {name}")
        if name == "storage" and request["want"] != ["urn:noema:concept:StorageGridCostComparison"]:
            raise ValueError("The first question must request the bill alone")
        run, history = check_trial(folder, receipt)
        source = {"detached": "instrument", "rejudge": "reload"}.get(name, "storage")
        if (
            receipt["count"] != calls
            or len(history) != reused
            or any(e != runs[source]["execution"] for e, _, _ in history)
            or run["accepted"] is not True
        ):
            raise ValueError(f"Incomplete study: {name}")
        runs[name] = run
        if name.startswith("cold-"):
            branch = name.removeprefix("cold-")
            check_recalculation(branch, receipts[branch]["recalculation"], runs[branch], run)
        if name in {"rejudge", "cold-rejudge"}:
            (decision,) = run["decisions"]
            if decision["verdict"] != "pass" or not decision["evidence"]:
                raise ValueError(f"Unverified budget: {name}")
    unique((r["execution"], r) for r in runs.values())
    return len(receipts)


def check_water(target):
    records = load(target / "water.json")
    receipts, answers = records["receipts"], records["answers"]
    price = {"p8", "p5", "p3", "p2", "above", "mixed", "executed"}
    costs = {"joint8": 40, "joint2": 30, "remaining": 40}
    expected = price | costs.keys() | {"unproved", "ceiling"}
    if receipts.keys() != expected or answers.keys() != expected:
        raise ValueError("Incomplete water studies")
    unique((r["execution"], r) for r in receipts.values())
    count = 0
    for name, receipt in receipts.items():
        run, history = check_trial(target / "water" / name, receipt)
        verdicts = unique(
            (a["relation"].removeprefix("urn:noema:relation:"), a["verdict"])
            for a in run["decisions"]
        )
        count += len(verdicts)
        expected_history = []
        wanted = {"feasible": "pass", "cost-consistent": "pass", "optimal": "pass"}
        if name in price:
            fresh = name in {"p8", "executed"}
            calls = 2 if fresh else 1
            if fresh:
                wanted["water-supply"] = "pass"
            else:
                del wanted["feasible"]
                cert = "urn:noema:concept:WaterExchangeCertificate"
                expected_history = [(receipts["p8"]["execution"], cert, cert)]
            wanted["optimal-for-all-prices"] = "fail" if name in {"mixed", "p2"} else "pass"
            wanted["optimal"] = {"mixed": "unknown", "p2": "fail"}.get(name, "pass")
            report = run["data"]["urn:noema:concept:WaterPriceProof"]
            bound = {"lower": 1 if name == "executed" else 3, "upper": None}
            result = {"decisions": verdicts, "optimal_prices": bound, **report["value"]}
            if report["inputs"]["certificate"]["optimal_prices"] != bound:
                raise ValueError(f"Wrong water certificate: {name}")
        else:
            result = run["data"]["urn:noema:concept:FiniteLinearProof"]["value"]
            wanted["relaxation-bound"] = "pass"
            calls = 3
            if name == "unproved":
                calls = 1
                wanted["relaxation-bound"] = wanted["optimal"] = "unknown"
            elif name == "ceiling":
                calls = 2
                wanted["integer-cost"] = "pass"
            elif (
                result["lower_bound"]["value"] != costs[name]
                or result["cost"]["value"] != costs[name]
            ):
                raise ValueError(f"Wrong water optimum: {name}")
        if (
            verdicts != wanted
            or receipt["count"] != calls
            or history != expected_history
            or run["accepted"] is not (None if "unknown" in wanted.values() else True)
            or raw(result) != raw(answers[name])
        ):
            raise ValueError(f"Incomplete water decision: {name}")
    return {"water_studies": len(receipts), "water_decisions": count}


def check_factory(target):
    records = load(target / "factory.json")
    expected = {
        "three-hours": ({"buy": 1, "make": 1}, "5/2", 3, "integer_ceiling"),
        "four-hours": ({"buy": 0, "make": 2}, 2, 2, "matching_bound"),
    }
    if (
        records["receipts"].keys() != expected.keys()
        or records["results"].keys() != expected.keys()
    ):
        raise ValueError("Incomplete factory studies")
    propositions = set()
    for name, (point, lower, cost, basis) in expected.items():
        receipt = records["receipts"][name]
        run, history = check_trial(target / "factory" / name, receipt)
        (answer,) = run["decisions"]
        proof = run["data"]["urn:noema:concept:FiniteLinearProof"]["value"]
        candidate = run["data"]["urn:noema:concept:FiniteLinearCandidate"]
        row = {
            "point": point,
            "lower_bound": lower,
            "cost": cost,
            "basis": basis,
            "proposition": answer["proposition"],
        }
        if (
            history
            or run["accepted"] is not True
            or answer["verdict"] != "pass"
            or answer["relation"] != "urn:noema:relation:optimal"
            or answer["proposition"] in propositions
            or [c["component"].removeprefix("urn:noema:component:") for c in receipt["calls"]]
            != ["factory-batch-model", "finite-linear-solve", "finite-linear-proof"]
            or raw(row) != raw(records["results"][name])
            or raw(candidate["point"]) != raw(point)
            or proof["lower_bound"]["value"] != lower
            or proof["cost"]["value"] != cost
            or proof["optimal"] != {"basis": basis, "bound": cost, "verdict": "pass"}
        ):
            raise ValueError(f"Wrong factory decision: {name}")
        propositions.add(answer["proposition"])
    return len(propositions)


def check_detached(kit, target):
    root = target / "detached"
    detached = load(root / "acceptance.json")
    program, feedback = detached["program"], detached["feedback"]
    if (
        program["archive"] != "sha256:" + checksum(root / "wheel.pyz")
        or program["standalone"]["mass_flow_rejected"] is not True
        or program["standalone"]["output"]["work_J"] != -5250
        or program["standalone"]["output"]["positive_work_J"] != 0
        or program["standalone"]["output"]["acceleration_mps2"] != -1
        or set(feedback) != {"heat-pump-control-policy", "heat-pump-threshold-policy"}
    ):
        raise ValueError("Incomplete detached products")
    index = load(kit / "library/library.json")
    frozen = load(kit / "freeze.json")
    graphs = unique((row["graph"], row["digest"]) for row in index["revisions"])
    for folder, records in [("solver", [program]), ("loop", feedback.values())]:
        manifest = load(root / folder / "manifest.json")
        pin = graphs[manifest["graph"]]
        if pin != manifest["graph_digest"] or any(r["source_graph_digest"] != pin for r in records):
            raise ValueError(f"Wrong detached source revision: {folder}")
        for path, digest in manifest["files"].items():
            if digest != "sha256:" + checksum(root / folder / path):
                raise ValueError(f"Changed detached material: {path}")
    for field in ("execution", "assessment_graph", "scope"):
        unique((r["assessment"][field], r) for r in feedback.values())
    for key, record in feedback.items():
        assessment = record["assessment"]
        report = load(root / f"{key}.json")
        if (
            record["report_digest"] != "sha256:" + checksum(root / f"{key}.json")
            or assessment["status"] != "passed"
            or assessment["positive"] is not True
            or assessment["scope"] != record["case"] + "/scope"
            or record["used"] != report["value"]["used_policy"]
            or record["used"]["implementation"] != frozen[key]["revision"] + "/delivery/policy"
            or record["used"]["digest"]
            != "sha256:" + checksum(kit / "library/authoring/building" / key / "run.py")
            or record["standalone"]["same_trajectory"] is not True
            or record["standalone"]["policy_calls"] != [0, 96, 96]
        ):
            raise ValueError(f"Incomplete feedback record: {key}")
    return {"detached_programs": 1, "feedback_policies": len(feedback)}


def check_comparison(root, frozen):
    """Check both quantifiers against observed values and the fixed policy domain."""
    base = "urn:noema:comparison:heat-pump:"
    regimes = ["feedback", "clock_fault"]
    policies = ["heat-pump-control-policy", "heat-pump-threshold-policy"]
    limits = {"electricity_kwh": (38.5, "kWh"), "occupied_comfort_degree_hours": (18, "K.h")}
    subject = root / "comparison/policies"
    records = load(subject / "records.json")
    summary = load(subject / "advance.json")
    result = load(root / "comparison.json")
    prepared = result["preparations"]
    request = records["request"]["study"]
    study = summary["study"]
    options = [frozen[key]["revision"] + "/delivery/policy" for key in policies]
    regimes_iri = [base + r for r in regimes]
    if (
        set(prepared) != set(policies)
        or raw(prepared) != raw(load(root / "preparations.json"))
        or raw(result["receipts"]["policies"])
        != raw({k: summary[k] for k in ("receipt", "plans", "executions", "proposals", "study")})
        or raw(records["study"]) != raw(study)
        or summary["accepted"] is not True
        or study["complete"] is not True
        or study["remaining"]
        or len(study["rows"]) != 4
        or len(set(summary["executions"])) != 4
        or len(set(summary["plans"])) != 4
        or request["choice"] != base + "trajectory"
        or request["depends_on"] != [base + "regime"]
        or request["scenarios"]
        != [
            {"name": base + r, "given": {base + "regime": r}, "available": [base + "regime"]}
            for r in regimes
        ]
        or request["metrics"]
        != [
            {
                "name": base + k,
                "pointer": "/" + k,
                "output": base + "metrics",
                "unitCode": unit,
                "max": limit,
            }
            for k, (limit, unit) in limits.items()
        ]
    ):
        raise ValueError("Changed policy comparison or information constraints")
    successes = {r: [] for r in regimes_iri}
    for i, (row, step) in enumerate(zip(study["rows"], records["rounds"], strict=True)):
        index, regime = i % 2, regimes[i // 2]
        option = options[index]
        source = prepared[policies[index]]
        run = step["run"]
        data = run["data"]
        trajectory = data[request["choice"]]
        (actual,) = [s for s in trajectory["value"]["scenarios"] if s["scenario"] == regime]
        original = {
            "concept": source["output"],
            "execution": source["execution"],
            "key": source["output"],
            "name": request["choice"],
        }
        measured = {
            base + key: {
                "unitCode": unit,
                "value": actual["metrics"][key],
                "meets": actual["metrics"][key] <= limit,
            }
            for key, (limit, unit) in limits.items()
        }
        passed = all(m["meets"] for m in measured.values())
        if passed:
            successes[base + regime].append(option)
        history, _ = plan_bindings(subject / "rounds" / str(i), run["plan"])
        if (
            history != [(source["execution"], source["output"], source["output"])]
            or request["options"][index] != {"name": option, "given": [original]}
            or run["accepted"] is not True
            or data[base + "regime"] != regime
            or data[base + "metrics"] != {k: actual["metrics"][k] for k in limits}
            or artifact(trajectory) != "urn:noema:blob:" + source["report_digest"]
            or trajectory["value"]["used_policy"]["implementation"] != option
            or row["option"] != option
            or row["scenario"] != base + regime
            or row["executions"] != [run["execution"]]
            or row["plans"] != [run["plan"]]
            or row["digest"] != context_digest(request)
            or row["index"] != i
            or raw(row["measurements"]) != raw(measured)
            or row["verdict"] != ("pass" if passed else "fail")
        ):
            raise ValueError(f"Wrong controlled observation: {option} {regime}")
    per_case = {
        "verdict": "pass",
        "groups": [{"scenarios": [s], "choices": v} for s, v in successes.items()],
    }
    fixed = {"verdict": "fail", "groups": [{"scenarios": regimes_iri, "choices": []}]}
    if (
        list(successes.values()) != [[options[1]], [options[0]]]
        or study["shared"] != fixed
        or study["per_scenario"] != per_case
        or study["adjustable"] != per_case
    ):
        raise ValueError("Invalid common or conditionally selected strategy")
    return {"comparison_rounds": 4, "fixed_policy": "fail", "adaptive_policy": "pass"}


def motion_products(library, product, model, design, report, independent, *, contrast=None):
    # Bind the independent deployment to the program and traces of this exact run.
    motion = library / "authoring/motion"
    originals = {
        "verify.py": library / "tools/motion_product.py",
        "check.py": motion / "motion-verify/check.py",
        "LICENSE": motion / "motion-design/LICENSE",
    }
    prefix = contrast + "-" if contrast else ""
    program = product / ((contrast or "controller") + ".py")
    deliveries = {
        "model.json": model,
        prefix + "design.json": {k: v for k, v in design.items() if k != "program"},
        prefix + "report.json": {k: v for k, v in report.items() if k != "traces"},
        prefix + "traces.json": report["traces"],
        prefix + "independent.json": independent,
    }
    if not contrast:
        deliveries["controller.json"] = design["controller"]
    environment = load(product / "environment.json")
    if (
        any(checksum(product / k) != checksum(path) for k, path in originals.items())
        or any(raw(load(product / k)) != raw(v) for k, v in deliveries.items())
        or program.read_bytes() != design["program"].encode()
        or checksum(program) != design["sha256"]
        or independent["controller_sha256"] != design["sha256"]
        or environment["deployment"] != {"python": "3.12.3", "packages": {}}
        or environment["independent_check"] != "python3 -I -S -B verify.py"
    ):
        raise ValueError(f"Substituted motion product: {product}")
    bench = model["bench"]
    cases = unique((case["id"], case) for case in bench["cases"])
    if len(cases) != 3 or not (
        cases.keys()
        == independent["metrics"].keys()
        == report["metrics"].keys()
        == report["traces"].keys()
    ):
        raise ValueError(f"Different motion cases: {product}")
    passed = True
    for key in cases:
        measured = independent["metrics"][key]
        expected = report["metrics"][key]
        limits = {**bench["limits"], "peak_command": bench["limit"]}
        meets = all(measured[k] is not None and measured[k] <= v for k, v in limits.items())
        passed &= meets
        if (
            measured["passed"] is not meets
            or expected["passed"] is not meets
            or any(
                not math.isclose(measured[k], expected[k], abs_tol=2e-9, rel_tol=2e-8)
                for k in limits
                if measured[k] is not None and expected[k] is not None
            )
            or any((measured[k] is None) != (expected[k] is None) for k in limits)
        ):
            raise ValueError(f"Incorrect motion measurement: {product} {key}")
    sizes = {"load": bench["steps"] + 1, "command": bench["steps"]}
    if not independent["verdict"] == report["decision"]["verdict"] == (
        "pass" if passed else "fail"
    ) or any(
        {key: len(values) for key, values in trace.items()} != sizes
        for trace in report["traces"].values()
    ):
        raise ValueError(f"Incorrect motion verdict: {product}")
    return len(cases)


def deliver_bench(library, root):
    # Invoked only in the installed core environment after the MCP sessions close.
    from noema.api import dispatch

    graph = load(library / "docs/qualification/freeze.json")["motion-verify"]["revision"]
    directory = root / "bench"
    response = dispatch(
        root / ".noema/store",
        {
            "action": "deliver",
            "project_root": str(root / "projects/A"),
            "graph": graph,
            "implementation": graph + "/delivery/bench",
            "directory": str(directory),
        },
        library=library,
    )
    if response.get("result") != load(directory / "manifest.json"):
        raise ValueError(f"Different bench delivery: {response}")


def replay_programs(root):
    # Run the actual init/step programs in the mechanics environment without Noema.
    import importlib.metadata
    import runpy
    import sys

    folder = root / "bench"
    manifest = load(folder / "manifest.json")
    env = manifest["environment"]
    if sys.version.split()[0] != env["python"] or any(
        importlib.metadata.version(k) != v for k, v in env["packages"].items()
    ):
        raise ValueError("Different bench runtime")
    bench = runpy.run_path(str(folder / manifest["entry"]))[manifest["function"]]
    verify = runpy.run_path(str(folder / "motion-verify/check.py"))["verify_program"]
    records = {}
    for device in ("A", "B", "C"):
        product = root / device / "product"
        model = load(product / "model.json")["bench"]
        trial = bench(model)
        for name in ("controller", "incumbent", "rigid") if device == "C" else ("controller",):
            program = product / (name + ".py")
            code = runpy.run_path(str(program))
            report = trial(code["init"], code["step"])
            if verify(model, code["init"], code["step"], report) is not True:
                raise ValueError(f"Bench replay disagrees: {program}")
            key = device if name == "controller" else name + "-on-C"
            records[key] = {
                "model": artifact(model),
                "controller_sha256": checksum(program),
                "checker": manifest["files"]["motion-verify/check.py"],
                "report": report,
            }
    with (root / "programs.json").open("xb") as stream:
        stream.write(raw(records))


def check_bench(library, root, graph):
    folder = root / "bench"
    source = library / "authoring/motion/motion-verify"
    spec = load(source / "spec.json")
    offer = spec["delivery"]["bench"]
    (row,) = (r for r in load(library / "library.json")["revisions"] if r["graph"] == graph)
    files = {
        "motion-verify/" + name: "sha256:" + checksum(source / name) for name in offer["files"]
    }
    expected = {
        "component": spec["component"],
        "owner": spec["component"],
        "graph": graph,
        "component_graph": graph,
        "graph_digest": row["digest"],
        "implementation": graph + "/delivery/bench",
        "entry": "motion-verify/" + offer["entry"],
        "function": "bench",
        "environment": offer["environment"],
        "license": "motion-verify/" + offer["license"],
        "resources": files,
        "files": files,
        "dependencies": [],
        "materials": [],
    }
    contents = {k: v.removeprefix("sha256:") for k, v in files.items()}
    contents["manifest.json"] = checksum(folder / "manifest.json")
    if (
        offer["function"] != "bench"
        or raw(load(folder / "manifest.json")) != raw(expected)
        or inventory(folder, exclude_index=False) != contents
    ):
        raise ValueError("Changed motion bench delivery")
    return files["motion-verify/check.py"]


def same_samples(actual, expected):
    if isinstance(expected, dict):
        return (
            isinstance(actual, dict)
            and actual.keys() == expected.keys()
            and all(same_samples(actual[k], v) for k, v in expected.items())
        )
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(same_samples(a, b) for a, b in zip(actual, expected, strict=True))
        )
    if type(expected) in (int, float):
        return (
            type(actual) in (int, float)
            and math.isfinite(actual)
            and math.isclose(actual, expected, abs_tol=2e-9, rel_tol=2e-8)
        )
    return type(actual) is type(expected) and actual == expected


def check_motion(library, root):
    frozen = load(library / "docs/qualification/freeze.json")
    devices = {"A": "motion-linear", "B": "motion-rotary", "C": "motion-transmission"}
    negative = {"incumbent-on-C": "incumbent", "rigid-on-C": "rigid"}
    records = load(root / "motion.json")
    receipts = records["receipts"]
    checker = check_bench(library, root, frozen["motion-verify"]["revision"])
    programs = load(root / "programs.json")
    if (
        receipts.keys() != devices.keys() | negative.keys()
        or receipts.keys() != records["results"].keys()
        or receipts.keys() != programs.keys()
    ):
        raise ValueError("Incomplete motion studies")
    unique((r["execution"], r) for r in receipts.values())
    original = library / "authoring/motion/motion-transmission/incumbent.py"
    designs = {
        "incumbent": {
            "program": original.read_text(),
            "sha256": "34d9585bbded3db922608bbc516fb9bbea4887f09e2f066841f8afeeba7e1321",
            "controller": {
                "A": [[0]],
                "B": [[0, 1]],
                "C": [300],
                "D": [16, -316],
                "limit": 5,
                "dt_s": 0.005,
            },
        }
    }
    concept = "urn:noema:concept:"
    cases = {}
    models = {}
    for name in (*devices, *negative):
        receipt = receipts[name]
        run, history = check_trial(root / "motion" / name, receipt)
        (decision,) = run["decisions"]
        contrast = negative.get(name)
        key = "C" if contrast else name
        source = devices[key]
        data = run["data"]
        report = data[concept + "MotionVerificationReport"]
        folder = library / "authoring/motion" / source
        (port,) = load(folder / "spec.json")["inputs"]
        physical = load(folder / "cases.json")[0]["request"]
        if not contrast:
            models[key] = {
                "physical": physical,
                "design": data[concept + "MotionDesignRequest"],
                "bench": data[concept + "MotionBench"],
            }
            designs[key] = data[concept + "MotionDesignReport"]["value"]
        design = designs[{"rigid": "B", "incumbent": "incumbent"}.get(contrast, key)]
        path = [source, "motion-verify"] if contrast else [source, "motion-design", "motion-verify"]
        if (
            history
            or run["accepted"] is not True
            or [c["graph"] for c in receipt["calls"]] != [frozen[k]["revision"] for k in path]
            or [p["graph"] for p in decision["evidence"]] != [frozen["motion-verify"]["revision"]]
            or decision["relation"] != "urn:noema:relation:meets-position-limits"
            or decision["verdict"] != ("fail" if contrast else "pass")
            or raw(data[port["concept"]]) != raw(physical)
            or raw(data[concept + "MotionBench"]) != raw(models[key]["bench"])
            or raw(report["request"]) != raw(models[key]["bench"])
            or raw(report["inputs"]["controller"]) != raw(design["controller"])
            or programs[name]["controller_sha256"] != design["sha256"]
            or programs[name]["model"] != artifact(models[key]["bench"])
            or programs[name]["checker"] != checker
            or not same_samples(programs[name]["report"], report["value"])
        ):
            raise ValueError(f"Wrong fixed motion controller or experiment: {name}")
        cases[name] = motion_products(
            library,
            root / key / "product",
            models[key],
            design,
            report["value"],
            records["results"][name],
            contrast=contrast,
        )
    return {
        "motion_programs": len(devices),
        "motion_counterexamples": len(negative),
        "motion_scenarios": cases,
        "motion_program_replays": len(programs),
        "motion_programs_sha256": checksum(root / "programs.json"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument(
        "--step", choices=["all", "build", "cases", "audit", "verify"], default="all"
    )
    args = parser.parse_args()
    kit, target = args.kit.resolve(), args.target.resolve()
    if target == kit or kit in target.parents or target in kit.parents:
        parser.error("Kit and target need separate directories")
    if args.jobs < 1:
        parser.error("Jobs must be positive")
    if inventory(kit) != load(kit / "inventory.json"):
        raise ValueError("Portable files differ from inventory")
    versions = release(kit)
    native = [PYTHON, "-I", kit / "native/offline_native.py"]
    isolated = [*native, "run", kit, target, "--"]
    batches = groups(kit)
    if args.step in ("all", "build"):
        if target.exists() and any(target.iterdir()):
            parser.error("Build requires a fresh target directory")
        target.mkdir(parents=True, exist_ok=True)
        subprocess.run(["unshare", "-Urn", *native, "rebuild", kit, target], check=True)
        for name in ("python", "asic", "mf6"):
            options = ["--core-source", "/kit/core"] if name == "python" else []
            subprocess.run(
                [
                    *isolated,
                    PYTHON,
                    "-I",
                    f"/kit/{name}/offline_{name}.py",
                    "rebuild",
                    "/kit",
                    "/runtime",
                    *options,
                ],
                check=True,
            )
    check_runtime(kit, target)
    probe = subprocess.check_output(
        [
            *isolated,
            *ENV,
            "-I",
            "-B",
            "-c",
            "import socket, json, importlib.metadata; print(json.dumps([importlib.metadata.version('noema'), socket.if_nameindex()]))",
        ]
    )
    if json.loads(probe) != [versions["core"], [[1, "lo"]]]:
        raise ValueError(f"Unexpected installed version or network interfaces: {probe!r}")
    print("Isolated runtime", probe.decode().strip(), flush=True)

    def qualify(group):
        print("Starting", group, flush=True)
        with (target / f"{group}.log").open("x") as log:
            subprocess.run(
                [
                    *isolated,
                    *ENV,
                    CAMPAIGN + "qualify.py",
                    "/runtime/results/" + group,
                    "/kit/library",
                    "--lock",
                    "/kit/freeze.json",
                    *batches[group],
                ],
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
            )
        print("Finished", group, flush=True)

    if args.step in ("all", "cases"):
        if (target / "results").exists():
            parser.error("Cases require a fresh results directory")
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            list(pool.map(qualify, batches))
    if args.step != "build":
        check_results(kit, target, batches)
    if args.step in ("all", "audit", "verify"):
        verify = args.step == "verify"
        if not verify and (target / "audit.json").exists():
            parser.error("Target already audited")
        projects = ["/runtime/results/" + group for group in batches]
        checks = [
            [CAMPAIGN + "natural_studies.py", "/runtime/studies", "/kit/library"],
            [CAMPAIGN + "water_study.py", "/runtime/water", "/kit/library"],
            [CAMPAIGN + "factory_study.py", "/runtime/factory", "/kit/library"],
            ["/kit/library/tools/motion_study.py", "/runtime/motion", "/kit/library"],
            [
                "/kit/library/tools/compare_policies.py",
                "/runtime/comparison",
                "--library",
                "/kit/library",
            ],
            [
                "/kit/library/tools/accept_products.py",
                "/runtime/detached",
                "--library",
                "/kit/library",
            ],
            [CAMPAIGN + "regressions.py"],
            [CAMPAIGN + "handoff.py", "/runtime/handoff", "/kit/library"],
        ]

        def execute(command):
            print("Starting", command[0], flush=True)
            subprocess.run([*isolated, *ENV, *command], check=True)
            if command[0] == CAMPAIGN + "water_study.py":
                execute([CAMPAIGN + "price_answers.py", *command[1:]])
            if command[0] == "/kit/library/tools/motion_study.py":
                setup = "from pathlib import Path\nfrom runpy import run_path\napi = run_path('/kit/replay.py')\n"
                for python, call in (
                    (
                        ENV[-1],
                        "api['deliver_bench'](Path('/kit/library'), Path('/runtime/motion'))",
                    ),
                    (
                        "/runtime/env/mechanics/bin/python",
                        "api['replay_programs'](Path('/runtime/motion'))",
                    ),
                ):
                    subprocess.run(
                        [*isolated, *ENV[:-1], python, "-I", "-B", "-c", setup + call], check=True
                    )

        def reimport():
            print("Starting repeated import", flush=True)
            with (target / "import.json").open("x") as report:
                subprocess.run(
                    [*isolated, *ENV, CAMPAIGN + "reimport.py", "/runtime/imports", *projects],
                    check=True,
                    stdout=report,
                )

        def audit(*targets):
            print("Starting evidence audit", flush=True)
            command = [
                "-I",
                "/kit/library/tools/verify_publication.py",
                "--core",
                "/kit/core",
                "/kit/library",
                *targets,
            ]
            result = subprocess.check_output([*isolated, *ENV, *command])
            return json.loads(result, object_pairs_hook=unique)

        def methods():
            print("Starting verification method suites", flush=True)
            with (target / "methods.log").open("x") as log:
                subprocess.run(
                    [
                        *isolated,
                        *ENV[:-1],
                        "PYTHONPATH=/kit/verification",
                        ENV[-1],
                        "-m",
                        "unittest",
                        "-v",
                        *METHOD_SUITES,
                    ],
                    check=True,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )

        # All jobs read the sealed kit and completed groups; they write to separate projects.
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            tasks = []
            if not verify:
                tasks.extend(pool.submit(execute, c) for c in checks[:2])
                tasks.append(pool.submit(reimport))
                tasks.extend(pool.submit(execute, c) for c in checks[2:])
                tasks.append(pool.submit(methods))
            evidence = pool.submit(audit, *projects)
            for task in tasks:
                task.result()
            summary = evidence.result()
        extra = {
            **versions,
            **audit("--studies", "/runtime"),
            **check_tests(kit, target),
            "studies": check_studies(target / "studies"),
            **check_water(target / "water"),
            "factory_studies": check_factory(target / "factory"),
            **check_comparison(target / "comparison", load(kit / "freeze.json")),
            **check_motion(kit / "library", target / "motion"),
            **check_detached(kit, target),
        }
        products(kit, target, batches, verify=verify)
        check_reports(target, batches, summary, load(target / "import.json"))
        summary.update(extra)
        if verify:
            if raw(summary) != raw(load(target / "audit.json")):
                raise ValueError("Recorded audit differs from evidence")
        else:
            (target / "audit.json").write_text(json.dumps(summary, indent=2) + "\n")
        print(json.dumps(summary), flush=True)
        print("Reimport checked. See", target / "import.json")


if __name__ == "__main__":
    main()
