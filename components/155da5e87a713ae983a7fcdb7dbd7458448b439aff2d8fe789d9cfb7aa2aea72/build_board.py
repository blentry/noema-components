"""Create the Pmod stimulus-board layout with the pinned local footprints."""

import argparse
from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parent
FOOTPRINTS = ROOT / "resources" / "footprints"


def build(output, session=None, dsn=None):
    board = pcbnew.BOARD()
    board.GetDesignSettings().SetCopperLayerCount(2)
    mm = pcbnew.FromMM

    nets = {}
    net_names = [
        "GND",
        "+3V3",
        "AUTO_MODE",
        "AUTO_REQUEST_0",
        "AUTO_REQUEST_1",
        "MANUAL_REQUEST_0",
        "MANUAL_REQUEST_1",
        "SAFETY_OK",
        "PUMP_FAULT_0",
        "PUMP_FAULT_1",
    ]
    for name in net_names:
        net = pcbnew.NETINFO_ITEM(board, name)
        board.Add(net)
        nets[name] = net

    def add_footprint(library, name, reference, value, x, y, angle, pad_nets):
        footprint = pcbnew.FootprintLoad(str(FOOTPRINTS / library), name)
        footprint.SetReference(reference)
        footprint.SetValue(value)
        footprint.Reference().SetLayer(pcbnew.F_Fab)
        footprint.Value().SetLayer(pcbnew.F_Fab)
        footprint.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        footprint.SetOrientationDegrees(angle)
        board.Add(footprint)
        for pad in footprint.Pads():
            if pad.GetNumber() in pad_nets:
                pad.SetNet(nets[pad_nets[pad.GetNumber()]])
        return footprint

    input_nets = {
        "1": "AUTO_MODE",
        "2": "MANUAL_REQUEST_1",
        "3": "AUTO_REQUEST_0",
        "4": "SAFETY_OK",
        "5": "AUTO_REQUEST_1",
        "6": "PUMP_FAULT_0",
        "7": "MANUAL_REQUEST_0",
        "8": "PUMP_FAULT_1",
        "9": "GND",
        "10": "GND",
        "11": "+3V3",
        "12": "+3V3",
    }
    connector_nets = input_nets
    add_footprint(
        "Connector_PinSocket_2.54mm.pretty",
        "PinSocket_2x06_P2.54mm_Vertical",
        "J1",
        "iCEstick Pmod input",
        15,
        15,
        0,
        connector_nets,
    )

    signal_names = [
        "AUTO_MODE",
        "AUTO_REQUEST_0",
        "AUTO_REQUEST_1",
        "MANUAL_REQUEST_0",
        "MANUAL_REQUEST_1",
        "SAFETY_OK",
        "PUMP_FAULT_0",
        "PUMP_FAULT_1",
    ]
    switch_nets = {
        **{str(index): signal_names[index - 1] for index in range(1, 9)},
        **{str(17 - index): "+3V3" for index in range(1, 9)},
    }
    add_footprint(
        "Button_Switch_THT.pretty",
        "SW_DIP_SPSTx08_Slide_9.78x22.5mm_W7.62mm_P2.54mm",
        "SW1",
        "Input switches ON=1",
        47,
        13,
        0,
        switch_nets,
    )

    resistor_nets = {"1": "GND"}
    resistor_nets.update(
        {str(index): name for index, name in enumerate(signal_names, start=2)}
    )
    add_footprint(
        "Resistor_THT.pretty",
        "R_Array_SIP9",
        "RN1",
        "8 x 10 kOhm pull-down",
        30,
        36,
        0,
        resistor_nets,
    )

    def board_edge(x1, y1, x2, y2):
        shape = pcbnew.PCB_SHAPE(board)
        shape.SetShape(pcbnew.SHAPE_T_SEGMENT)
        shape.SetStart(pcbnew.VECTOR2I(mm(x1), mm(y1)))
        shape.SetEnd(pcbnew.VECTOR2I(mm(x2), mm(y2)))
        shape.SetLayer(pcbnew.Edge_Cuts)
        shape.SetWidth(mm(0.05))
        board.Add(shape)

    for coordinates in (
        (5, 5, 65, 5),
        (65, 5, 65, 43),
        (65, 43, 5, 43),
        (5, 43, 5, 5),
    ):
        board_edge(*coordinates)

    def add_silkscreen(text, x, y, size=1.0):
        label = pcbnew.PCB_TEXT(board)
        label.SetText(text)
        label.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        label.SetLayer(pcbnew.F_SilkS)
        label.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        label.SetTextThickness(mm(0.15))
        board.Add(label)

    add_silkscreen("DUAL PUMP INPUT FIXTURE", 35, 8, 1.1)
    add_silkscreen("iCEstick Pmod - 3V3 ONLY", 35, 10.5, 0.8)
    add_silkscreen("SW1 ON = HIGH; OFF = LOW", 35, 40, 0.8)
    add_silkscreen("J1", 15, 12, 0.8)
    add_silkscreen("SW1", 61, 11, 0.8)
    add_silkscreen("RN1", 40, 39, 0.8)
    for index, label in enumerate(
        ["AUTO", "AUTO0", "AUTO1", "MAN0", "MAN1", "SAFE", "FLT0", "FLT1"]
    ):
        add_silkscreen(label, 61, 14 + 2.54 * index, 0.8)

    for net_name, layer in (("+3V3", pcbnew.F_Cu),):
        zone = pcbnew.ZONE(board)
        zone.SetLayer(layer)
        zone.SetNet(nets[net_name])
        zone.SetLocalClearance(mm(0.3))
        zone.SetThermalReliefGap(mm(0.3))
        zone.SetThermalReliefSpokeWidth(mm(0.3))
        zone.SetMinThickness(mm(0.25))
        outline = zone.Outline()
        outline.NewOutline()
        for x, y in ((6, 6), (64, 6), (64, 42), (6, 42)):
            outline.Append(mm(x), mm(y))
        board.Add(zone)

    output = Path(output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    if dsn:
        if not pcbnew.ExportSpecctraDSN(board, str(Path(dsn).resolve())):
            raise RuntimeError("KiCad failed to export the Specctra DSN board")
    if session:
        if not pcbnew.ImportSpecctraSES(board, str(Path(session).resolve())):
            raise RuntimeError("KiCad failed to import the FreeRouting session")
    if not pcbnew.SaveBoard(str(output), board):
        raise RuntimeError(f"KiCad failed to save the board to {output}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output")
    parser.add_argument("--dsn")
    parser.add_argument("--session")
    arguments = parser.parse_args()
    build(arguments.output, arguments.session, arguments.dsn)


if __name__ == "__main__":
    main()
