"""Run the pinned EPANET Example Network 1 hydraulic simulation."""

import hashlib
import math
from pathlib import Path

from tempfile import TemporaryDirectory

import wntr


COMPONENT_DIR = Path(__file__).resolve().parent
NETWORK_PATH = COMPONENT_DIR / "resources" / "EPANET-Net1.inp"
NETWORK_SHA256 = "7dc5446f381d1c788ac144860da79e443bff2d80bacf7ed3cc5669a41f92beeb"


def _sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _positive_finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    value = float(value)
    if not math.isfinite(value) or value <= 0.0:
        raise ValueError(f"{name} must be a positive finite number")
    return value


def _node_elevation(network, node_id):
    node = network.get_node(node_id)
    if node.node_type == "Reservoir":
        return float(node.base_head)
    return float(node.elevation)


def run(inputs, parameters):
    del parameters
    request = inputs["request"]
    duration_s = _positive_finite(request.get("duration_s", 86400), "duration_s")
    if duration_s < 3600.0 or duration_s > 86400.0 or duration_s % 3600.0:
        raise ValueError("duration_s must be a whole-hour value from 3600 through 86400")
    if _sha256(NETWORK_PATH) != NETWORK_SHA256:
        raise RuntimeError("the pinned EPANET Net1 input failed its SHA-256 check")

    network = wntr.network.WaterNetworkModel(str(NETWORK_PATH))
    network.options.time.duration = int(duration_s)
    network.options.time.hydraulic_timestep = 3600
    network.options.time.report_timestep = 3600
    with TemporaryDirectory(prefix="hydraulics-") as directory:
        results = wntr.sim.EpanetSimulator(network).run_sim(file_prefix=str(Path(directory) / "net"))

    series = []
    for time_s in results.node["head"].index:
        if time_s > duration_s:
            continue
        nodes = {}
        for node_id in network.node_name_list:
            node_id = str(node_id)
            nodes[node_id] = {
                "head_m": float(results.node["head"].loc[time_s, node_id]),
                "pressure_m": float(results.node["pressure"].loc[time_s, node_id]),
                "demand_m3_s": float(results.node["demand"].loc[time_s, node_id]),
                "elevation_m": _node_elevation(network, node_id),
            }
        links = {}
        for link_id in network.link_name_list:
            link_id = str(link_id)
            link = network.get_link(link_id)
            links[link_id] = {
                "start_node": str(link.start_node_name),
                "end_node": str(link.end_node_name),
                "kind": link.link_type,
                "flow_m3_s": float(results.link["flowrate"].loc[time_s, link_id]),
            }
        series.append({"time_s": int(time_s), "nodes": nodes, "links": links})

    return {
        "result": {
            "model": "EPANET Example Network 1",
            "solver": "WNTR 1.3.2 EpanetSimulator",
            "duration_s": int(duration_s),
            "report_step_s": 3600,
            "units": {
                "head_m": "m",
                "pressure_m": "m",
                "demand_m3_s": "m3/s",
                "flow_m3_s": "m3/s",
                "time_s": "s",
            },
            "series": series,
        }
    }
