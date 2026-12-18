"""Run one arm in a fresh directory. The direct arm does not import Noema."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
from time import perf_counter

import rotor
import screening


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode()


def save(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_bytes(encode(data) + b"\n")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def inventory(folder):
    return {p.relative_to(folder).as_posix(): sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


def method_folder(name):
    candidates = [folder / name for folder in (HERE / "methods", ROOT / "authoring/methods")
                  if (folder / name / "component.json").is_file()]
    require(len(candidates) == 1, f"Expected one authored method {name}")
    return candidates[0]


def io_counts():
    # Linux logical I/O includes served cache reads, not just block device I/O.
    path = Path("/proc/self/io")
    if not path.exists():
        return {}
    return {k: int(v) for k, v in (s.split(":") for s in path.read_text().splitlines())
            if k in ("rchar", "wchar")}


def copy_files(source, destination, names):
    destination.mkdir(parents=True, exist_ok=True)
    for name in names:
        shutil.copyfile(source / name, destination / name)


def ref(component):
    return {"id": component.id, "revision": component.revision}


class Study:
    """Collect actual public calls, immutable receipts and costs for one project."""

    def __init__(self, args):
        self.args = args
        self.root = args.directory
        self.project = self.root / "project"
        self.project.mkdir(parents=True)
        self.libraries = [str(args.library)]
        self.calls, self.launches, self.cases = [], [], []
        self.previous = None
        self.values = {}
        sys.addaudithook(self.observe)

    def observe(self, event, args):
        if event == "subprocess.Popen":
            self.launches.append(str(args[0]))

    def api(self, tool, **kwargs):
        from noema import api
        start = perf_counter()
        value = getattr(api, tool)(str(self.project), **kwargs)
        self.calls.append({"tool": tool, "operation": kwargs.get("operation"),
                           "request": kwargs.get("request"), "elapsed_s": perf_counter() - start,
                           "request_bytes": len(encode(kwargs)), "response_bytes": len(encode(value))})
        return value

    def operate(self, operation, **arguments):
        return self.api("operate", operation=operation, arguments=arguments)

    def select(self, identity):
        from noema import components
        found = self.api("discover", query=identity, libraries=self.libraries)
        match, = [item for item in found["components"] if item["id"] == identity]
        pin = {k: match[k] for k in ("id", "revision")}
        info = self.api("inspect", component=pin, libraries=self.libraries)
        require(info["component"] == pin, "Inspection did not preserve the selected revision")
        return components.resolve(pin, self.libraries)

    def prepare(self):
        args = self.args
        ordinary = self.project / "files"
        self.domain = {"A": None, "B": "heat", "C": "tanks"}[args.stage]
        if self.domain:
            require(args.prior and args.prior.is_dir(), "Select the previous frozen handoff")
            if args.arm != "direct":
                copy_files(HERE, self.project, [self.domain + ".py"])
        if args.arm != "accumulated":
            limits_source = args.prior / "files/limits" if args.prior else method_folder("sampled-window-limits")
            copy_files(limits_source, ordinary / "limits", ["run.py", "check.py"])
            if args.stage == "B":
                copy_files(method_folder("held-schedule-screen"), ordinary / "screen", ["arrange.py", "verify.py"])
            if args.stage == "C":
                if args.arm == "base":
                    shutil.copytree(args.prior / "files/screen", ordinary / "screen")
                else:
                    copy_files(args.prior / "files/screen", ordinary / "screen", ["arrange.py", "verify.py"])
        if args.arm == "direct":
            from direct import Direct
            if self.domain:
                copy_files(HERE, ordinary / "domain", [self.domain + ".py"])
            self.engine = Direct(args.library, {name: ordinary / name for name in ("limits", "screen", "domain")},
                                 self.project)
            return
        self.api("open_project", libraries=self.libraries)
        self.operate("configure_runtime", profile="mechanics", python=str(args.mechanics))
        held = self.select(rotor.HELD) if args.stage != "C" else None
        limits = None
        if self.domain:
            self.prepare_screen(held, ordinary)
        elif args.arm == "accumulated":
            local = self.project / "candidate"
            self.operate("publish", component=str(method_folder("sampled-window-limits")), library=str(local))
            self.libraries.append(str(local))
            self.api("open_project", libraries=self.libraries)
            limits = self.select(rotor.LIMITS)
            self.candidate = limits
        else:
            # Relative driver paths are interpreted next to the local definition.
            shutil.copytree(ordinary / "limits", self.project / "limits")
        if not self.domain:
            self.definition = rotor.definition(held, limits)
        save(self.project / "component.json", self.definition)

    def prepare_screen(self, held, ordinary):
        comparison = self.select(screening.COMPARISON) if self.args.stage == "B" else None
        if self.args.arm == "base":
            folder = ordinary / "screen"
            if self.args.stage == "B":
                shutil.copytree(ordinary / "limits", folder / "window/limits")
                save(folder / "window/component.json", screening.window_files(held))
                save(folder / "component.json", screening.compose(held, comparison, None))
            screen = json.loads((folder / "component.json").read_bytes())
            target = "files/screen/component.json"
        else:
            imported = self.operate("import_bundle", bundle=str(self.args.prior / "bundle"))
            require(not imported["active_evidence"] and not imported["run_records"], "Unexpected imported evidence")
            # The last recipient needs only the exported closure, not the producer's library.
            self.libraries = ([imported["library"]] if self.args.stage == "C" else
                              [*self.libraries, imported["library"]])
            self.api("open_project", libraries=self.libraries)
            if self.args.stage == "B":
                limits = self.select(rotor.LIMITS)
                folder = method_folder("held-schedule-screen")
                require(screening.compose(held, comparison, limits) == json.loads((folder / "component.json").read_bytes()),
                        "Candidate source changed")
                outgoing = self.project / "screen-bundle"
                self.operate("export_bundle", items=[str(folder)], destination=str(outgoing))
                package = self.operate("import_bundle", bundle=str(outgoing))
                self.libraries.append(package["library"])
                self.api("open_project", libraries=self.libraries)
            self.candidate = self.select(screening.SCREEN)
            target = ref(self.candidate)
            screen = self.candidate.definition
        self.definition = screening.definition(self.domain, screen, target)

    def record(self, fixture):
        label = fixture["id"]
        before, launched, start = io_counts(), len(self.launches), perf_counter()
        values = fixture["inputs"] if self.domain else rotor.inputs(fixture["inputs"])
        changed = {k: v for k, v in values.items() if k not in self.values or encode(v) != encode(self.values[k])}
        stats = {"id": label, "changed": sorted(changed), "delta_bytes": len(encode(changed))}
        if self.args.arm == "direct":
            index = len(self.engine.events)
            result = (screening.direct(self.engine, values, self.domain) if self.domain
                      else rotor.direct(self.engine, values))
            events = self.engine.events[index:]
            stats.update(events=events, new=sum(not event["reused"] for event in events),
                         reused=sum(event["reused"] for event in events))
        else:
            sources = {name: {"source": f"urn:example:series:{self.args.stage}:{name}"} for name in changed}
            params = ({"definition": self.definition, "inputs": values, "simulation": True}
                      if not self.previous else {"action": "revise", "base": self.previous,
                                                "change": {"inputs": changed}})
            if not self.previous:
                preview = self.api("advance", request="preview", mode="preview", sources=sources, **params)
                require(not preview["executed"] and not preview["unresolved"], preview)
                save(self.root / "preview.json", preview)
            record = self.api("advance", request=label, detail=True, sources=sources, **params)
            save(self.root / "receipts" / (label + ".json"), record)
            require(record["status"] == "completed" and record["acceptance"]["accepted"] is True,
                    (label, record.get("error"), record.get("acceptance")))
            self.previous = record["run"]
            result = record["outputs"]
            stats.update(run=record["run"], record=record["record"], new=len(record["work"]),
                         reused=len(record["reused"]), revision=record["revision"])
            if label in {"A-02", "A-03"}:
                require(not any(w["step"].startswith("root/simulate/") for w in record["work"]),
                        "Changing a criterion or window recomputed the dynamics")
                require(len([w for w in record["reused"] if w["step"].startswith("root/simulate/")]) == 5,
                        "Missing checked trajectory origins")
        stats.update(execution_s=perf_counter() - start, launches=len(self.launches) - launched)
        start = perf_counter()
        if self.args.arm != "direct":
            review = self.api("inspect", run=self.previous, current=True)["current"]
            require(review["integrity"]["ok"] and not review["changes"] and not review["reexecuted"],
                    (label, review["integrity"], review["changes"]))
            stats.update(integrity=review["integrity"])
        stats["review_s"] = perf_counter() - start
        stats["process_io"] = {k: v - before[k] for k, v in io_counts().items()}
        self.values = values
        if self.args.stage == "C":
            result = tank_report(result)
        save(self.root / "submissions" / (label + ".json"), {**fixture, "result": result})
        self.cases.append(stats)
        print(label, self.args.arm, stats["new"], stats["reused"], flush=True)

    def handoff(self):
        if self.args.arm != "accumulated" or self.args.stage == "C":
            return {}
        selected = ref(self.candidate)
        draft = self.operate("extract", run=self.previous, invocation="root/screen" if self.domain else "root/assess",
                             open_inputs=list(self.candidate.inputs), destination=str(self.root / "extracted"))
        require(draft["source_component"] == selected["id"] + "@" + selected["revision"], draft)
        require(not any("default" in v or "default_source" in v for v in draft["definition"]["inputs"].values()),
                "An opened observation survived extraction")
        bundle = self.operate("export_bundle", items=[selected], destination=str(self.root / "bundle"))
        require(not bundle["runs"], "A transferred method must not import results")
        return {"component": selected, "bundle": inventory(self.root / "bundle"),
                "extracted": draft["revision"], "source_invocation": draft["source_invocation"]}

    def run(self):
        args = self.args
        before, start = io_counts(), perf_counter()
        self.prepare()
        setup = perf_counter() - start
        paths = sorted(args.fixtures.glob(f"*/{args.stage}-*.json"))
        require(len(paths) == 6, "Need all six registered fixtures")
        for path in paths:
            self.record(json.loads(path.read_bytes()))
        begin = perf_counter()
        transfer = self.handoff()
        elapsed = perf_counter() - begin
        report = {"arm": args.arm, "stage": args.stage, "cases": self.cases, "calls": self.calls,
                  "launches": self.launches, "setup_s": setup, "handoff_s": elapsed, "handoff": transfer,
                  "elapsed_s": perf_counter() - start, "process_io": {k: v - before[k] for k, v in io_counts().items()},
                  "stored_bytes": sum(p.stat().st_size for p in self.root.rglob("*") if p.is_file()),
                  "author_seconds": None, "fixtures": {p.name: sha256(p.read_bytes()).hexdigest() for p in paths}}
        save(self.root / "summary.json", report)


def tank_report(result):
    """Join the independently checked physical scope to, not into, the numerical result."""
    balances = {(b["plan"], b["scenario"]): b for b in result["account"]["balances"]}
    rows = []
    for row in result["rows"]:
        balance = balances[row["plan"], row["scenario"]]
        scope = {name: balance[name] for name in ("physical_terminal_supported", "first_sampled_bound_violation")}
        rows.append({**row, "report": {**row["report"], **scope}})
    return {**result, "rows": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["A", "B", "C"])
    parser.add_argument("arm", choices=["base", "accumulated", "direct"])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--fixtures", type=Path, default=HERE / "reference/fixtures")
    parser.add_argument("--library", type=Path, default=ROOT)
    parser.add_argument("--mechanics", type=Path, required=True)
    parser.add_argument("--prior", type=Path)
    Study(parser.parse_args()).run()
