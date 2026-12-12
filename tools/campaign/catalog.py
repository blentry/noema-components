"""Curated local study boundaries and their material closure."""

import json
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
AUTHORING = ROOT / "authoring"
BINDINGS = ROOT / "tools/bindings"
COMPARISONS = json.loads(Path(__file__).with_name("comparisons.json").read_bytes())
RUNNER = "python-process-runner"
TRACE = "requirements-trace"
GRID = "storage-inverter-grid"
ECG = "mit-bih-ecg-signal-chain"
BUILDING = "boptest-building-energy-closed-loop"
MEDICAL = "medical-device"
STUDY = "engineering-study"
FLOW = "poiseuille-channel-fe"
ALIASES = {
    RUNNER: "offline-python-process-runner",
    TRACE: "requirements-to-verification-matrix",
    "car-cycle-energy": "longitudinal-drive-cycle-energy",
}
CHAINS = {
    "roman-local-service": (("previous", "roman-wheel"), ("candidate", "roman-wheel")),
    GRID: (
        ("dispatch", "battery-dispatch"),
        ("inverter", "inverter-capability-limit"),
        ("network", "ac-grid-storage-power-flow"),
    ),
    ECG: (("segment", "mit-bih-ecg-playback"),),
    BUILDING: (("inventory", "ifc-space-inventory"),),
    "industrial-device": (("upstream", "dual-pump-interlock"),),
    "scientific-instrument": (("upstream", "paqmon-holdout-calibration"),),
    MEDICAL: (("upstream", ECG),),
    STUDY: (("matrix", TRACE),),
}
PROFILES = {
    "france-lambert93-reprojection": "gis",
    "wgs84-geodesic-polygon-area": "gis",
    "battery-dispatch": "grid",
    "water-allocation-plan": "grid",
    "ac-grid-storage-power-flow": "grid",
    "pglib-ac-operating-point": "opf",
    "roman-wheel": "building",
    "roman-local-service": "building",
}
COMMANDS = {
    "modflow-heat-column": ("MF6_EXE",),
    "dual-pump-asic": ("iverilog", "vvp", "yosys", "yosys-abc"),
    "dual-pump-interlock": ("yosys", "iverilog", "vvp", "nextpnr-ice40", "icepack"),
    "dual-pump-pmod-stimulus": ("kicad-cli", "freerouting-cli"),
    "turek-horn-fsi1": ("gmsh",),
    "poisson-mesh-study": ("gmsh",),
}
ENERGYPLUS = {
    "energyplus-5zone-annual": (
        "ENERGYPLUS_EXECUTABLE",
        "/opt/energyplus26/energyplus",
    ),
    "bestest-600-910-energyplus": (
        "ENERGYPLUS_88_EXECUTABLE",
        "/opt/energyplus88/energyplus",
    ),
}
# Stable concepts identify the delivered data. Cases and references never supply a solver input.
OVERRIDES = {
    RUNNER: ("pinned-python-invocation", "python-invocation-result"),
    TRACE: ("engineering-requirement-set", "requirement-verification-matrix"),
    "car-cycle-energy": ("vehicle-cycle-definition", "vehicle-energy-analysis"),
}
OUTPUT_NAMES = {RUNNER: "result", TRACE: "verification_matrix"}
MEASURES = {
    "car-cycle-energy": ("/value/distance_km", "km"),
    "ifc-space-inventory": ("/value/floor_area_m2", "m2"),
    "mit-bih-ecg-playback": ("/value/sampling_hz", "Hz"),
    ECG: ("/value/sample_rate_hz", "Hz"),
    "elastic-bar-fe-study": ("/value/tip_displacement_m", "m"),
    "slab-heat-conduction-fe": ("/value/probe_temperature_c", "Cel"),
    FLOW: ("/value/center_velocity_m_per_s", "m/s"),
    "thermal-cabin-equipment-bay": ("/value/final_temperature_K", "K"),
    "wgs84-geodesic-polygon-area": ("/value/area_m2", "m2"),
    "battery-dispatch": ("/value/interval_hours", "h"),
    BUILDING: ("/value/ifc_floor_area_m2", "m2"),
}


def raw(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode()


def digest(data):
    return "sha256:" + sha256(data).hexdigest()


def resources(directory):
    result = {}
    for f in sorted((directory / "resources").rglob("*")):
        if f.is_file() and "__pycache__" not in f.parts:
            result[f.relative_to(directory).as_posix()] = f
    for pattern in (
        "*.v",
        "*.pcf",
        "*.sdc",
        "*.tcl",
        "server.py",
        "build_board.py",
        "requirements-v2.json",
        "CR-001.md",
        "LICENSE*",
    ):
        result.update({f.name: f for f in directory.glob(pattern) if f.is_file()})
    if directory.name == "dual-pump-asic":
        result.update(
            {
                p.name: p
                for p in directory.glob("*.py")
                if not p.name.startswith("test")
                and p.name not in {"check.py", "oracle.py", "run.py"}
            }
        )
    return result


@dataclass
class Study:
    directory: Path
    spec: dict
    cases: list

    def __post_init__(self):
        self.key = key = self.directory.name
        self.version = self.spec.get("version", "1.1.0")
        self.component = "urn:noema:component:" + ALIASES.get(key, key)
        self.graph = self.component + ":" + self.version
        self.out = OUTPUT_NAMES.get(key, "report")
        concepts = OVERRIDES.get(
            key, (self.spec["input_concept"], self.spec["output_concept"])
        )
        self.input, self.output = ("urn:noema:concept:" + name for name in concepts)
        self.chain = CHAINS.get(key, ())
        self.profile = PROFILES.get(key)
        if self.directory.parent.name in {"mechanics", "building"}:
            self.profile = self.directory.parent.name
        self.resources = resources(self.directory)
        if not self.cases or len({c["id"] for c in self.cases}) != len(self.cases):
            raise ValueError(f"Empty or repeated cases in {key}")
        for case in self.cases:
            if not case["basis"].strip() or not case["expected"]:
                raise ValueError(f"Missing independent reference in {key}")

    def case_id(self, case):
        return self.graph + "/case/" + quote(case["id"], safe="")

    def request(self, case):
        if self.key == RUNNER:
            defaults = case["parameters"]
            return {
                **case["request"],
                **defaults,
                "entry_source": {
                    "@id": "urn:noema:blob:" + defaults["entry_source_digest"]
                },
            }
        return {**case["request"], **case.get("parameters", {})}

    def runtime(self):
        packages = {}
        for item in self.spec.get("packages", ()):
            if isinstance(item, dict) and item["distribution"] not in {"GDAL"}:
                packages[item["distribution"]] = item["version"]
        if self.key == "pglib-ac-operating-point":
            packages.pop("pandapower", None)
        if self.key in {"roman-local-service", "roman-wheel"}:
            packages["pip"] = "25.3"
        tools = {name: name for name in COMMANDS.get(self.key, ())}
        opts = {}
        if self.key in ENERGYPLUS:
            variable, default = ENERGYPLUS[self.key]
            tools[variable] = default
            opts["energyplus_executable"] = variable
        return {
            "python": "profile:" + self.profile if self.profile else "/usr/bin/python3",
            "python_version": "3.12.3",
            "packages": packages,
            "commands": tools,
            "options": opts,
        }


def load(keys=()):
    paths = {p.parent.name: p.parent for p in sorted(AUTHORING.glob("*/*/spec.json"))}
    studies = {}

    def include(key):
        if key in studies:
            return
        for _, predecessor in CHAINS.get(key, ()):
            include(predecessor)
        if key not in {RUNNER, TRACE}:
            include(RUNNER)
        folder = paths[key]
        studies[key] = Study(
            folder,
            json.loads((folder / "spec.json").read_bytes()),
            json.loads((folder / "cases.json").read_bytes()),
        )

    for key in keys or paths:
        include(key)
    return studies
