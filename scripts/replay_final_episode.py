"""
Replay the last episode of the last local run in sumo-gui, highlighting one OD pair.
Meant for recording videos (e.g. learning rate 0.3 vs 0.9, side by side).

Usage (locally, sumo-gui is needed), right after the run you want to record:
  python scripts/replay_final_episode.py --origin <origin edge> --destination <destination edge>

Uses the local files the last run left behind:
  sumo/routes/routes.rou.xml        routes of the last episode (rewritten every episode)
  data/environment/od_routes.parquet edges of every route of each OD pair
  sumo/config/basic.sumocfg         network and SUMO seed of the last run

What it adds on top of the plain replay (experiment.run_final_simulation):
  - Vehicles of the selected OD pair in a distinct colour, all others grey.
    A vehicle belongs to the OD pair if its route starts at the origin edge
    and ends at the destination edge.
  - Every available route of the selected OD pair drawn as a coloured line
    (polygons in an additional file, shapes taken from the network).
  - A minimal GUI settings file (default look + a delay so it is watchable).

The extra files are written to data/video/ (overwritten on every call).
Use the same window size for both recordings, so the side by side lines up.
"""

import argparse
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd
import sumolib

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from config.paths import BASE_DIR, OD_ROUTES, ROUTES, SUMO_CONF

VIDEO_DIR = BASE_DIR / "scripts" / "video" / "data" 
VIDEO_ROUTES = VIDEO_DIR / "replay.rou.xml"
VIDEO_POLYGONS = VIDEO_DIR / "od_routes.poly.xml"
VIDEO_GUI_SETTINGS = VIDEO_DIR / "gui_settings.xml"
# Not cleared by the script: rename the snapshots after each recording, or the next run overwrites them
SNAPSHOT_DIR = BASE_DIR / "scripts" / "video" / "snapshots"

# Colours (r,g,b or r,g,b,alpha)
OD_VEHICLE_COLOR = "255,0,0"  # vehicles of the selected OD pair
OTHER_VEHICLE_COLOR = "170,170,170"  # every other vehicle
ROUTE_COLOR = "30,110,230,140"  # available routes of the selected OD pair (semi-transparent)
ROUTE_LINE_WIDTH = "8"  # metres
ORIGIN_COLOR = "30,180,60"  # origin edge of the selected OD pair
DESTINATION_COLOR = "150,0,0"  # destination edge of the selected OD pair
ENDPOINT_LINE_WIDTH = "14"  # metres, wider than the routes so they stand out

# Simulation delay in the GUI (ms per step), so the replay is watchable
GUI_DELAY_MS = "20"
# Pause the replay every this many simulated seconds
BREAKPOINT_EVERY_S = 900
# Draw every vehicle this many times bigger (drawing only, the simulation is unchanged)
VEHICLE_SIZE_MULTIPLIER = "3"


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--origin", required=True, help="Origin edge of the OD pair to highlight")
    parser.add_argument("--destination", required=True, help="Destination edge of the OD pair to highlight")
    parser.add_argument("--snapshot-prefix", default="", help="Prefix for the snapshot file names (e.g. learning_rate_0.3_)")
    return parser.parse_args()


def colour_vehicles(origin, destination):
    """Copy of the last episode's routes, with a different colour for the vehicles 
    on the given OD pair"""
    tree = ET.parse(ROUTES)
    # Find all vehicles
    for veh in tree.getroot().findall("vehicle"):
        # edges that vehicle uses
        edges = veh.find("route").get("edges").split()
        # check if the vehicle belongs to the selected od
        is_od = edges[0] == origin and edges[-1] == destination
        veh.set("color", OD_VEHICLE_COLOR if is_od else OTHER_VEHICLE_COLOR)
    tree.write(VIDEO_ROUTES, encoding="utf-8", xml_declaration=True)

def colour_routes(net, origin, destination):
    """One polygon (line) per available route of the selected OD pair, drawn over the roads."""
    od_routes = pd.read_parquet(OD_ROUTES)
    od_routes = od_routes[(od_routes["origin"] == origin) & (od_routes["dest"] == destination)]
    if od_routes.empty:
        raise ValueError(f"OD pair {origin} -> {destination} not found in {OD_ROUTES}")

    root = ET.Element("additional")
    # Iterate over routes
    for route_id, route_df in od_routes.groupby("route_id"):
        # Its gonna store the shape of the given route
        shape = []
        # Loop over route edges
        for edge_id in route_df.sort_values("step")["edge"]:
            # Get edge coordinates in SUMO-GUI
            shape.extend(net.getEdge(edge_id).getShape())
        ET.SubElement(
            root,
            "poly",
            {
                "id": f"route_{route_id}",
                "type": "od_route",
                "color": ROUTE_COLOR,
                "fill": "0",
                "lineWidth": ROUTE_LINE_WIDTH,
                "layer": "1",
                "shape": " ".join(f"{x:.2f},{y:.2f}" for x, y in shape),
            },
        )

    # Origin and destination edges, drawn on top of the routes (higher layer)
    for name, edge_id, color in [
        ("origin", origin, ORIGIN_COLOR),
        ("destination", destination, DESTINATION_COLOR),
    ]:
        ET.SubElement(
            root,
            "poly",
            {
                "id": name,
                "type": name,
                "color": color,
                "fill": "0",
                "lineWidth": ENDPOINT_LINE_WIDTH,
                "layer": "2",
                "shape": " ".join(f"{x:.2f},{y:.2f}" for x, y in net.getEdge(edge_id).getShape()),
            },
        )
    ET.ElementTree(root).write(VIDEO_POLYGONS, encoding="utf-8", xml_declaration=True)
    print(f"{od_routes['route_id'].nunique()} available routes drawn")


def write_gui_settings(snapshot_prefix):
    """Minimal GUI settings: default look, bigger vehicles, and a delay so the replay is watchable."""
    root = ET.Element("viewsettings")
    scheme = ET.SubElement(root, "scheme", {"name": "real world"})
    ET.SubElement(scheme, "vehicles", {"vehicle_exaggeration": VEHICLE_SIZE_MULTIPLIER})
    ET.SubElement(root, "delay", {"value": GUI_DELAY_MS})
    # Breakpoints and snapshots at 900, 1800, 2700, 3600 s
    for t in range(BREAKPOINT_EVERY_S, 3600 + 1, BREAKPOINT_EVERY_S):
        ET.SubElement(root, "breakpoint", {"time": str(t)})
        ET.SubElement(root, "snapshot", {"file": str(SNAPSHOT_DIR / f"{snapshot_prefix}snapshot_{t}s.png"), "time": str(t)})
    ET.ElementTree(root).write(VIDEO_GUI_SETTINGS, encoding="utf-8", xml_declaration=True)


def main():
    args = parse_args()
    # Start from an empty folder, so nothing from previous executions is left
    shutil.rmtree(VIDEO_DIR, ignore_errors=True)
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)

    # Network of the last run, read from its sumocfg
    net_file = ET.parse(SUMO_CONF).getroot().find("input/net-file").get("value")
    net = sumolib.net.readNet(net_file)

    colour_vehicles(args.origin, args.destination)
    colour_routes(net, args.origin, args.destination)
    write_gui_settings(args.snapshot_prefix)

    # Same call as experiment.run_final_simulation, plus the video files.
    # --additional-files replaces the cfg's list
    cmd = [
        "sumo-gui",
        "-c", SUMO_CONF,
        "--route-files", VIDEO_ROUTES,
        "--additional-files", VIDEO_POLYGONS,
        "--gui-settings-file", VIDEO_GUI_SETTINGS,
        "--quit-on-end",
    ]
    subprocess.run(cmd)


if __name__ == "__main__":
    main()
