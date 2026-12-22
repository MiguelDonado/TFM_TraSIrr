"""
Writers for the two SUMO XML configuration files used in this project.

write_sumo_conf(...)
    Generates a .sumocfg file. All sections except net_file and seed are
    optional, so callers only include what they need:
      - demand calibration passes only summary-output
      - main simulation passes all outputs (tripinfo, vehroute, etc.)
    This avoids maintaining multiple functions to write config files for different contexts.

write_meandata_file(...)
    Generates the additional XML file that instructs SUMO to collect
    per-edge traffic data (entered vehicle count, density and mean speed)
    aggregated over fixed time intervals. Required for the edgedata output
    used in the TDSP link cost table (density) and in the spatial analyses.
"""

from lxml import etree


def write_meandata_file(output_path, edgedata_file, time_interval):
    with open(output_path, "w+") as f:
        f.write("<additional>\n")
        f.write("\t<edgeData\n")
        f.write(f"\t\tid='density_{time_interval}s'\n")
        f.write(f"\t\tfile='{edgedata_file}'\n")
        f.write(f"\t\tperiod='{time_interval}'\n")
        f.write(f"\t\texcludeEmpty='true'\n")
        f.write(f"\t\twriteAttributes='entered density speed'/>\n")
        f.write("</additional>\n")


def write_sumo_conf(
    output_path,
    net_file,
    seed=None,
    route_files=None,
    additional_files=None,
    report_outputs=None,
    device_outputs=None,
):

    root = etree.Element("configuration")
    inp = etree.SubElement(root, "input")
    etree.SubElement(inp, "net-file", value=str(net_file))

    if route_files:
        etree.SubElement(inp, "route-files", value=str(route_files))

    if additional_files:
        etree.SubElement(inp, "additional-files", value=str(additional_files))

    if report_outputs:
        rep = etree.SubElement(root, "report")
        for tag, val in report_outputs.items():
            etree.SubElement(rep, tag, value=str(val))

    if seed:
        rnd = etree.SubElement(root, "random")
        etree.SubElement(rnd, "seed", value=str(seed))

    if device_outputs:
        dev = etree.SubElement(root, "device")
        for tag, val in device_outputs.items():
            etree.SubElement(dev, tag, value=str(val))

    etree.ElementTree(root).write(
        str(output_path), pretty_print=True, xml_declaration=True, encoding="UTF-8"
    )
