"""
SUMO behind a day-by-day interface.

SumoSimulator turns one day of decisions into one TripResult per agent. The
population that makes the decisions never sees SUMO files, commands or XML.

Input (constructor):
    network: SUMO .net.xml used for every day
    agents:  list of AgentInfo (id, OD, departure time); their order is the
             order in which vehicles are written to the routes file
    routes:  RouteSet, the route alternatives per OD (from compute_routes)
Output (per day):
    simulate_day(day, decisions) -> {agent_id: TripResult}
    outputs(day) -> SUMO-specific rows for analysis (vehroute, fcd, ...)

Logic of one day:
    1. RQ4 degradation: on config.degradation_start_episode copy the degraded
       network over the constructor's network file; on config.degradation_end_episode copy
       the normal one back. Routes stay valid (only one edge's speed changes).
    2. Write a .rou.xml with one vehicle per agent: its departure time and
       the edges of the route it chose.
    3. Run the sumo CLI (sumo-gui on days in config.episodes_gui).
    4. Parse tripinfo.xml into TripResults.

What callers must know (not visible in the signatures):
    - Reads global config: seed, time_interval, episodes_gui and the RQ4
      fields (degradation_start/end_episode, network_normal/_degraded).
    - Writes to fixed paths from config.paths (ROUTES, SUMO_CONF,
      TRIPS_INFO_XML, VEHROUTE_XML, FCD_XML, EDGEDATA_XML, ...), and every
      day overwrites the previous day's files. Consequences:
        * Ordering: outputs(n), which reads those XML, must be called
          after simulate_day(n) and before simulate_day(n + 1).
        * Only one SumoSimulator per directory at a time: two runs in
          parallel would overwrite each other's files (per-run directory
          is T1 phase 4).
    - RQ4 degradation overwrites the network file passed to the
      constructor, so pass a copy if the original must stay untouched.

No-TraCI design: routes go to SUMO through a file instead of step-by-step
TraCI control, which is much faster for large fleets. Routes cannot change
mid-day, which day-to-day learning does not need.
"""

import shutil
import subprocess
import xml.etree.ElementTree as ET

from config.config import config
from config.paths import (
    EDGEDATA_XML,
    FCD_XML,
    MEANDATA,
    ROUTES,
    STATISTICS_XML,
    SUMMARY_XML,
    SUMO_CONF,
    TRIPS_INFO_XML,
    VEHROUTE_XML,
)
from domain import TripResult
from parsing.sumo_outputs import (
    parse_aggregated_data,
    parse_edgedata,
    parse_fcd,
    parse_trips_info,
    parse_vehroute,
)
from simulation.base import Simulator
from utils.sumo_xml import write_meandata_file, write_sumo_conf


class SumoSimulator(Simulator):
    def __init__(self, network, agents, routes):
        """
        Input:  network, agents (list of AgentInfo), routes (RouteSet)
        Output: None. Writes the SUMO config and meandata files once.
        """
        self.network = network
        self.agents = agents
        self.routes = routes
        self.conf = self._write_sumo_config()

    def simulate_day(self, day, decisions):
        """
        Input:
            day: day number, starting at 1 (drives GUI days and degradation)
            decisions: {agent_id: Decision(departure, route)}. Must contain
                       every agent given to the constructor (KeyError if
                       one is missing); extra ids are ignored.
        Output:
            {agent_id: TripResult} only for vehicles that finished their
            trip. An agent SUMO removed (e.g. teleport limit) or that had
            not arrived when the simulation ended is absent, so callers
            must not assume one result per decision.
        Raises:
            subprocess.CalledProcessError if SUMO exits with an error.
        Logic:
            degrade/restore network if due -> write routes file -> run sumo
            -> parse tripinfo.xml
        """
        self._apply_degradation(day)
        self._write_routes_file(decisions)
        self._run_sumo(gui=day in config.episodes_gui)
        return self._read_trip_results()

    def outputs(self, day):
        """
        Input:  day, the day just simulated (only used to tag the rows)
        Output: SUMO-specific rows of that day, for every vehicle (warm-up
                ones included; filtering is the caller's job):
                    "aggregated": dict, network-level statistics
                    "vehroute":   list of rows, per vehicle and edge
                    "trips_info": list of rows, per vehicle trip
                    "fcd":        list of rows, sampled vehicle positions
                    "edgedata":   list of rows, per edge and time interval
        Must be called after simulate_day(day) and before
        simulate_day(day + 1): it reads the XML files SUMO just wrote.
        """
        return {
            "aggregated": parse_aggregated_data(day),
            "vehroute": parse_vehroute(day, VEHROUTE_XML),
            "trips_info": parse_trips_info(day, TRIPS_INFO_XML),
            "fcd": parse_fcd(day),
            "edgedata": parse_edgedata(day, EDGEDATA_XML),
        }

    ########################
    ### HELPER FUNCTIONS ###
    ########################

    def _write_sumo_config(self):
        """
        Output: path of the .sumocfg. Also writes the meandata file that
                makes SUMO aggregate per-edge density and flow over
                config.time_interval into the edgedata output.
        """
        write_meandata_file(MEANDATA, EDGEDATA_XML, config.time_interval)

        write_sumo_conf(
            output_path=SUMO_CONF,
            net_file=self.network,
            seed=config.seed,
            additional_files=MEANDATA,
            report_outputs={
                "tripinfo-output": TRIPS_INFO_XML,
                "statistic-output": STATISTICS_XML,
                "summary-output": SUMMARY_XML,
                "vehroute-output": VEHROUTE_XML,
                "vehroute-output.exit-times": "true",
                "fcd-output": FCD_XML,
                "fcd-output.attributes": "x,y",
            },
            device_outputs={"device.fcd.probability": "0.2"},
        )
        return SUMO_CONF

    def _apply_degradation(self, day):
        """
        Input:  day
        Output: None. Overwrites self.network on the start/end days of
                RQ4 degradation; does nothing when degradation is off (0).
        """
        if config.degradation_start_episode <= 0:
            return
        # Copy over self.network, the file SUMO actually reads (it is the
        # net-file in self.conf), so degradation and simulation cannot drift
        # apart if the simulator is given a network other than config.network
        if day == config.degradation_start_episode:
            print(f"--- Degrading network at episode {day} ---")
            shutil.copy(config.network_degraded, self.network)
        elif day == config.degradation_end_episode:
            print(f"--- Restoring network at episode {day} ---")
            shutil.copy(config.network_normal, self.network)

    def _write_routes_file(self, decisions):
        """
        Input:  decisions, {agent_id: Decision}
        Output: None. Writes ROUTES (.rou.xml): one <vehicle> per agent, in
                self.agents order, with depart = decision.departure and the
                edges of route decision.route of the agent's OD.
        """
        root = ET.Element("routes")

        for agent in self.agents:
            decision = decisions[agent.id]
            route_edges = self.routes[agent.od][decision.route]

            veh = ET.SubElement(
                root,
                "vehicle",
                {
                    "id": str(agent.id),
                    "type": "DEFAULT_VEHTYPE",
                    "depart": str(decision.departure),
                },
            )
            ET.SubElement(veh, "route", {"edges": " ".join(route_edges)})

        ET.ElementTree(root).write(ROUTES, encoding="utf_8", xml_declaration=True)

    def _run_sumo(self, gui):
        """
        Input:  gui, True to open sumo-gui instead of the headless CLI
        Output: None. SUMO writes all outputs listed in the config.
        """
        cmd = [
            "sumo-gui" if gui else "sumo",
            "-c",
            self.conf,
            # Routes go through the CLI so the config file never changes
            "--route-files",
            ROUTES,
            # One end-of-run summary (duration, vehicles, teleports,
            # collisions) instead of the per-step log
            "--no-step-log",
            "--duration-log.statistics",
        ]
        # check=True: if SUMO fails, stop here. Otherwise tripinfo.xml would
        # still hold the previous day's trips and agents would learn from them
        subprocess.run(cmd, check=True)

    def _read_trip_results(self):
        """
        Output: {agent_id: TripResult} parsed from tripinfo.xml.
                travel_time is SUMO's duration; waiting_time is SUMO's
                waitingTime (seconds below 0.1 m/s).
        """
        results = {}
        for trip in ET.parse(TRIPS_INFO_XML).getroot().findall("tripinfo"):
            agent_id = trip.attrib["id"]
            results[agent_id] = TripResult(
                agent_id=agent_id,
                departure=float(trip.attrib["depart"]),
                arrival=float(trip.attrib["arrival"]),
                travel_time=float(trip.attrib["duration"]),
                waiting_time=float(trip.attrib["waitingTime"]),
            )
        return results
