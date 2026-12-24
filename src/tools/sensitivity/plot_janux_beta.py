"""
One-off tool: sweeps a range of janux_beta values and plots how much longer the
alternative routes are than the shortest path.

janux_beta controls how distracted the JanuX drivers are. Close to 0, they choose
almost at random, so the routes are long detours. The more negative, the more
focused they are, and the closer the routes are to the shortest path.

Metric: mean of per-OD mean tt ratios (%), where
ratio_i = ff_tt(route_i) / ff_tt(shortest path) − 1 (without the shortest path).

The number of OD pairs that reach k routes is not plotted, because JanuX always
finds k routes.

Run with: python src/tools/sensitivity/plot_janux_beta.py <config.yaml>
"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt

plt.style.use(Path(__file__).parent / "thesis_style.mplstyle")
import numpy as np
from matplotlib.ticker import PercentFormatter

# Workaround paths when import
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from config.config import config
from config.paths import SENSITIVITY_PLOTS_DIR
from simulation.routes import compute_routes
from utils.generate_agents import demand_from_count
from utils.route_tt_ratio import compute_route_tt_ratios


def main():

    # Set-up
    betas = [-1.5, -5, -10, -15, -20, -30, -50]

    # 1. Calibrate demand (nº agents)
    agents, unique_ods = demand_from_count(config.n_agents)

    # 2. Avg tt ratio of each beta
    all_avg_tt_ratios = []
    for beta in betas:
        od_routes = compute_routes(
            unique_ods, seed=config.seed, method="janux", beta=beta
        ).by_od

        # ratio_i = ff_tt(route_i) / ff_tt(shortest_route_for_that_OD)
        ratios_by_od = compute_route_tt_ratios(od_routes)
        avg_tt_ratio = 100 * (
            np.mean([np.mean(ratios) for ratios in ratios_by_od.values() if ratios]) - 1
        )
        print(f"Beta {beta}: {avg_tt_ratio:.1f}%")
        all_avg_tt_ratios.append(avg_tt_ratio)

    # 3. Plot
    network_name = Path(config.network).stem
    path = SENSITIVITY_PLOTS_DIR / f"janux_beta_{network_name}.png"

    plt.figure()

    # Convert to categorical
    x = range(len(betas))
    plt.plot(x, all_avg_tt_ratios, marker="o", linewidth=2, color="black")

    plt.xlabel("Beta")
    plt.ylabel("Extra travel time vs. shortest path")
    plt.title("Effect of beta on route set quality")
    plt.gca().yaxis.set_major_formatter(PercentFormatter())
    plt.xticks(x, betas)
    plt.grid(axis="y", alpha=0.3)

    # Automatically adjust spacing
    plt.tight_layout()

    plt.savefig(path)


if __name__ == "__main__":
    main()
