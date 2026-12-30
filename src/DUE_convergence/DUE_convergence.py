"""
Orchestrates DUE convergence checks for BM and duaIterate.

Entry point: check_due_state_convergence(), called once at the end of
the training loop in main.py.

Shared prerequisites (generated first)
---------------------------------------
- Free-flow travel times per edge (imputation fallback for the TDSP link cost table)
- Time intervals table
- Demand ODT table (agents per OD per time interval)
- TDSP trips file (OD × time interval combinations with demand)

R-gap pipeline (applied to both algorithms)
--------------------------------------------
The R-gap requires exactly three tables:

  1. flows_odtp_k          — agents choosing each path (p), per OD (od), interval (t), episode (k)
  2. costs_paths_odtp_k    — average travel time on each path (p), per OD (od), interval (t), episode (k)
  3. cost_min_paths_odt_k  — time-dependent shortest path cost per OD (od), interval (t), episode (k) (from TDSP pipeline)

BM produces these tables with information of all training episodes, so R-gap is
tracked as a time series showing convergence behaviour.

duaIterate produces them with information of the last iteration only, since it serves
as a sanity check: if duaIterate also fails to reach a low R-gap, the
cause is the network/demand configuration, not the learning algorithm.


"""

from shutil import copy2

from config.config import config
from config.paths import (
    ACTIONS,
    AGENTS_OD,
    BM_DUE_PATHS,
    DUAITERATE_DUE_EXTRA,
    DUAITERATE_DUE_PATHS,
    EDGEDATA_PARQUET,
    ROUTES,
    ROUTES_LAST_EPISODE_BM,
    TRIPS_INFO_PARQUET,
    VEHROUTE_PARQUET,
    UNDESIRED_duaIterate_FILES,
)
from utils.generate_free_flow_tt import generate_free_flow_tt_links

from .aggregation import compute_flows_odtp_k, compute_travel_time_paths_odtp_k
from .duaiterate import (
    call_duaIterate,
    compute_actions_table_duaIterate,
    compute_avg_tt_duaIterate,
    compute_od_routes_table_duaIterate,
    delete_duaIterate_folders,
    extract_routes_file_duaIterate,
    generate_edgedata_file,
    generate_meandata_file,
    generate_trips_file_duaIterate,
    process_edgedata_duaIterate,
    process_trips_info_duaIterate,
    process_vehroute_duaIterate,
    run_simulation_duaIterate,
)
from .rgap import (
    compute_rgap_and_refined_rgap,
    generate_demand_odt,
    generate_time_intervals_table,
    generate_trips_odt_file,
)
from .tdsp import run_tdsp_pipeline


def check_due_state_convergence(
    duaIterate=True, agents=None, threshold_density=None
):
    threshold_density = (
        threshold_density if threshold_density is not None else config.threshold_density
    )

    _generate_generic_files_due_convergence()

    # agents are only needed by duaIterate, to generate its trips file and run its
    # own simulations. The implemented algorithm does not need them: its data is already saved from training
    if duaIterate:
        _check_due_convergence_duaIterate(
            agents=agents,
            threshold_density=threshold_density,
        )

    # Algorithm-specific
    # Bush-Mosteller
    if config.algorithm == "BM":
        print("--- Bush-Mosteller algorithm ---")
        _check_due_convergence_learner(
            due_paths=BM_DUE_PATHS,
            routes_last_episode=ROUTES_LAST_EPISODE_BM,
            threshold_density=threshold_density,
        )


def _generate_generic_files_due_convergence():
    # 1. Generate essential files
    ## Parquet
    generate_free_flow_tt_links()
    generate_time_intervals_table()
    generate_demand_odt()
    ## XML (it reads the demand table, so it has to be generated after it)
    generate_trips_odt_file()


def _check_due_convergence_learner(due_paths, routes_last_episode, threshold_density):
    """
    Computes the R-gap of the learning algorithm used in the simulation.

    The steps are the same for every learning algorithm, only the output
    paths change.

    Arguments explanation:
    due_paths: DuePaths of the algorithm (e.g. BM_DUE_PATHS)
    routes_last_episode: File where the routes of the last episode are saved
    threshold_density: Passed to the TDSP pipeline
    """

    # 2. Compute the path flows for all origin–destination pairs and all time intervals across all episodes
    compute_flows_odtp_k(actions_path=ACTIONS, output_file=due_paths.flows_paths)

    # 3. Compute avg path travel times for all od-pairs and all time intervals across all episodes
    compute_travel_time_paths_odtp_k(
        actions_path=ACTIONS,
        trips_info_processed_path=TRIPS_INFO_PARQUET,
        output_file=due_paths.cost_paths,
    )

    # 4. TIME DEPENDENCE SHORTEST PATH
    run_tdsp_pipeline(
        vehroute_file=VEHROUTE_PARQUET,
        edgedata_file=EDGEDATA_PARQUET,
        agents_od_file=AGENTS_OD,
        missingness_edge_file=due_paths.missingness_edge,
        missingness_episode_file=due_paths.missingness_episode,
        missingness_interval_file=due_paths.missingness_int,
        missingness_report_file=due_paths.missingness_report,
        cost_links=due_paths.cost_links,
        weights_dir=due_paths.weights_dir,
        shortest_path_dir=due_paths.shortest_paths_dir,
        cost_min_paths=due_paths.cost_min_paths,
        threshold_density=threshold_density,
    )

    # Computation Rgap
    compute_rgap_and_refined_rgap(
        flow_paths=due_paths.flows_paths,
        cost_paths=due_paths.cost_paths,
        cost_min_paths=due_paths.cost_min_paths,
        rgap_path=due_paths.rgap,
        refined_rgap_path=due_paths.refined_rgap,
        rgap_by_od_path=due_paths.rgap_by_od,
        refined_rgap_by_od_path=due_paths.refined_rgap_by_od,
    )

    # Snapshot the last episode's routes (ROUTES is overwritten every
    # episode) so it survives as an MLflow artifact for the sumo-gui
    # edge-visualization replay (spatial comparison)
    copy2(ROUTES, routes_last_episode)


def _check_due_convergence_duaIterate(agents, threshold_density):
    ########################
    # Check duaIterate Rgap
    ########################
    print("--- duaIterate ---")

    # 1. Generate trips file used by dueIterate (only ODs, no routes).
    # I need to pass all agents, even warm-up because simulation has to be 
    # run with all the agents
    generate_trips_file_duaIterate(agents)

    # 2. Execute duaIterate
    call_duaIterate()

    # 3. Run simulation
    if config.last_episode_gui_duaIterate:
        run_simulation_duaIterate()

    # 4. Extract routes file last iteration duaIterate
    routes_file = extract_routes_file_duaIterate()
    # 5. Compute od routes table
    dict_agent_routes, od_routes = compute_od_routes_table_duaIterate(
        routes_file=routes_file
    )

    # 6. Compute actions table (post-warm-up agents only — dict_agent_routes
    # still has every agent, since duaIterate simulated the full population,
    # but the saved actions table should only reflect the demand under study)
    post_warm_up_agents = [a for a in agents if a["post_warm_up"]]
    post_warm_up_ids = {a["id"] for a in post_warm_up_agents}
    compute_actions_table_duaIterate(
        agents=post_warm_up_agents,
        dict_agent_routes=dict_agent_routes,
        od_routes=od_routes,
    )

    # 7. Compute the path flows for all origin–destination pairs and all time intervals across all episodes
    compute_flows_odtp_k(
        actions_path=DUAITERATE_DUE_EXTRA.actions, output_file=DUAITERATE_DUE_PATHS.flows_paths
    )

    # 8. Process trips_info file
    process_trips_info_duaIterate(post_warm_up_ids = post_warm_up_ids)

    # 9. Compute avg path travel times for all od-pairs and all time intervals across all episodes
    compute_travel_time_paths_odtp_k(
        actions_path=DUAITERATE_DUE_EXTRA.actions,
        trips_info_processed_path=DUAITERATE_DUE_EXTRA.trips_info_processed,
        output_file=DUAITERATE_DUE_PATHS.cost_paths,
    )

    # 10. Process vehroute duaIterate
    process_vehroute_duaIterate(post_warm_up_ids = post_warm_up_ids)

    # 11. Generate meandata_file
    meandata_duaIterate_file = generate_meandata_file()

    # 12. Generate edgedata file
    generate_edgedata_file(
        meandata_duaIterate_file=meandata_duaIterate_file,
    )

    # 13. Process edgedata file
    process_edgedata_duaIterate()

    ######
    # 14. TIME DEPENDENCE SHORTEST PATH
    run_tdsp_pipeline(
        vehroute_file=DUAITERATE_DUE_EXTRA.vehroute_processed,
        edgedata_file=DUAITERATE_DUE_EXTRA.edgedata_processed,
        threshold_density=threshold_density,
        agents_od_file=AGENTS_OD,
        missingness_edge_file=DUAITERATE_DUE_PATHS.missingness_edge,
        missingness_episode_file=DUAITERATE_DUE_PATHS.missingness_episode,
        missingness_interval_file=DUAITERATE_DUE_PATHS.missingness_int,
        missingness_report_file=DUAITERATE_DUE_PATHS.missingness_report,
        cost_links=DUAITERATE_DUE_PATHS.cost_links,
        weights_dir=DUAITERATE_DUE_PATHS.weights_dir,
        shortest_path_dir=DUAITERATE_DUE_PATHS.shortest_paths_dir,
        cost_min_paths=DUAITERATE_DUE_PATHS.cost_min_paths,
    )

    # Computation Rgap
    compute_rgap_and_refined_rgap(
        flow_paths=DUAITERATE_DUE_PATHS.flows_paths,
        cost_paths=DUAITERATE_DUE_PATHS.cost_paths,
        cost_min_paths=DUAITERATE_DUE_PATHS.cost_min_paths,
        rgap_path=DUAITERATE_DUE_PATHS.rgap,
        refined_rgap_path=DUAITERATE_DUE_PATHS.refined_rgap,
        rgap_by_od_path=DUAITERATE_DUE_PATHS.rgap_by_od,
        refined_rgap_by_od_path=DUAITERATE_DUE_PATHS.refined_rgap_by_od,
    )

    # Compute mean tt duaIterate
    compute_avg_tt_duaIterate()

    # Snapshot the last iteration's routes so it survives as an MLflow
    # artifact for the sumo-gui edge-visualization replay (spatial
    # comparison), before its scratch folder is deleted below
    copy2(routes_file, DUAITERATE_DUE_EXTRA.routes)

    ################
    # 15. Delete duaIterate folders
    delete_duaIterate_folders()
    for file in UNDESIRED_duaIterate_FILES:
        file.unlink()
