"""
run_final_simulation: replay the last simulated day in sumo-gui (used by
main.py when config.last_episode_gui_alg is true).

Per-day data collection and saving used to live here (prepare_data,
accumulate_results, save_processed_data). Since T1 step 3 they are split
between SumoSimulator.outputs (parsing SUMO files) and Record (filtering
warm-up agents, accumulating and saving the parquet files).
"""

import subprocess

from config.paths import ROUTES, SUMO_CONF


def run_final_simulation():
    """
    Output: None. Opens sumo-gui with the SUMO config and the routes file
            of the last simulated day (ROUTES is overwritten every day).
    """
    cmd = [
        "sumo-gui",
        "-c",
        SUMO_CONF,
        "--route-files",  # Add the route-files through CLI (for simplicity, avoids having modify config file again)
        ROUTES,
    ]
    subprocess.run(cmd)
