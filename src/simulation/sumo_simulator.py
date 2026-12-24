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
        The daily info that is used for learning (travel and waiting times)
    outputs(day) -> {"vehroute": rows, "summary": rows, ...}
        The rest of the daily info. It is not used for learning, only saved
        for later analysis

Logic of one day:
    1. Disruption: on config.degradation_start_episode copy the degraded
       network over the constructor's network file; on config.degradation_end_episode copy
       the normal one back. Routes stay valid (only one edge's speed changes).
    2. Write a .rou.xml with one vehicle per agent: its departure time and
       the edges of the route it chose.
    3. Run the sumo CLI (sumo-gui on days in config.episodes_gui).
    4. Parse tripinfo.xml into TripResults.

Things to know that the arguments do not show:
    1. It also uses the global config (seed, time interval, GUI days and
       network degradation), although it is not received as an argument.
       To be fixed in later commits: it will be passed as an argument.
    2. The paths of the SUMO files are fixed, so each day replaces the files
       of the previous day. Disadvantages:
        * No parallelization: two trainings cannot run at the same time,
          because each one would replace the files of the other. To be fixed
          in later commits, with one folder per run.
        * outputs(day) must be called before simulating the next day.
          Otherwise, it would read the data of another day.
    3. To degrade the network (disruption), it replaces the network file with the
       degraded one, and later restores it. If the run crashes in between,
       the file stays degraded. Therefore, the disruption experiments use their own
       network file, and generate_agents restores it when a run starts.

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
    parse_summary,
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
            trip. Normally all of them do. Teleported vehicles also finish:
            SUMO puts them back further along their route.
            An agent would only be missing if we set an end time, or if we
            told SUMO to remove the stuck vehicles
            (--time-to-teleport.remove).
        Raises:
            subprocess.CalledProcessError if SUMO exits with an error. The
            whole training stops and its data is not saved. When running a
            grid (scripts/run_batch.py), the next combinations still run.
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
                    "summary":    list of rows, network state per second
                    "edgedata":   list of rows, per edge and time interval
        Must be called after simulate_day(day) and before
        simulate_day(day + 1): it reads the XML files SUMO just wrote.
        """
        return {
            "aggregated": parse_aggregated_data(day),
            "vehroute": parse_vehroute(day, VEHROUTE_XML),
            "trips_info": parse_trips_info(day, TRIPS_INFO_XML),
            "summary": parse_summary(day, SUMMARY_XML),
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
            },
        )
        return SUMO_CONF

    def _apply_degradation(self, day):
        """
        Input:  day
        Output: None. Overwrites self.network on the start/end days of
                the disruption; does nothing when degradation is off (0).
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
