"""Check EPANET mass balance, hydraulic pressure, and pipe head loss independently."""

import math
from pathlib import Path

import wntr


NETWORK_PATH = Path(__file__).resolve().parent / "resources" / "EPANET-Net1.inp"


def _node_elevation(network, node_id):
    node = network.get_node(node_id)
    if node.node_type == "Reservoir":
        return float(node.base_head)
    return float(node.elevation)


def check(outputs, parameters):
    del parameters
    try:
        request = outputs["request"]
        result = outputs["result"]
        duration_s = int(request.get("duration_s", 86400))
        if result["model"] != "EPANET Example Network 1":
            return False
        if result["report_step_s"] != 3600 or result["duration_s"] != duration_s:
            return False
        network = wntr.network.WaterNetworkModel(str(NETWORK_PATH))
        expected_times = list(range(0, duration_s + 1, 3600))
        series = result["series"]
        if [row["time_s"] for row in series] != expected_times:
            return False

        node_ids = {str(node_id) for node_id in network.node_name_list}
        link_ids = {str(link_id) for link_id in network.link_name_list}
        for row in series:
            nodes = row["nodes"]
            links = row["links"]
            if set(nodes) != node_ids or set(links) != link_ids:
                return False
            net_inflow = {node_id: 0.0 for node_id in node_ids}
            for link_id in link_ids:
                link = network.get_link(link_id)
                actual = links[link_id]
                start_id = str(link.start_node_name)
                end_id = str(link.end_node_name)
                flow = float(actual["flow_m3_s"])
                if not math.isfinite(flow):
                    return False
                if actual["start_node"] != start_id or actual["end_node"] != end_id:
                    return False
                if actual["kind"] != link.link_type:
                    return False
                net_inflow[start_id] -= flow
                net_inflow[end_id] += flow

                if link.link_type == "Pipe":
                    expected_head_change = (
                        10.67 * link.length * abs(flow) ** 1.852
                        / (link.roughness ** 1.852 * link.diameter ** 4.871)
                    )
                    measured_head_change = (
                        float(nodes[start_id]["head_m"])
                        - float(nodes[end_id]["head_m"])
                    )
                    signed_expected = math.copysign(expected_head_change, flow)
                    if not math.isclose(
                        measured_head_change, signed_expected,
                        rel_tol=7e-4, abs_tol=0.003,
                    ):
                        return False

            for node_id in node_ids:
                node = nodes[node_id]
                head = float(node["head_m"])
                pressure = float(node["pressure_m"])
                demand = float(node["demand_m3_s"])
                elevation = float(node["elevation_m"])
                if not all(math.isfinite(value) for value in (head, pressure, demand, elevation)):
                    return False
                if not math.isclose(
                    elevation, _node_elevation(network, node_id),
                    rel_tol=1e-9, abs_tol=1e-8,
                ):
                    return False
                if not math.isclose(head - elevation, pressure, rel_tol=1e-6, abs_tol=2e-4):
                    return False
                if abs(net_inflow[node_id] - demand) > 1e-6:
                    return False
        return True
    except (KeyError, TypeError, ValueError, OverflowError, ZeroDivisionError):
        return False
