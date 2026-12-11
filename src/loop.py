"""
run_days: the day-to-day loop, independent of who decides and who simulates.

It only knows three interfaces: Population (population/base.py),
Simulator (simulation/base.py) and Record (record.py). Swapping
Bush-Mosteller for the RNN, or SUMO for a fast synthetic simulator, does
not touch this file.

One day:
    1. decide    population.decide(day)            -> {agent_id: Decision}
    2. simulate  simulator.simulate_day(day, ...)  -> {agent_id: TripResult}
    3. learn     population.learn(day, trips)
    4. record    record.add_day(day, decisions, trips,
                                population.state(day), simulator.outputs(day))
    5. stop?     population.converged()

Order matters: state and outputs are read after learning (same as the old
loop) and before the next day overwrites the simulator's files.

Does not import config or pandas: the golden test (CI) runs it with numpy
only, passing its own small recorder instead of Record.
"""


def run_days(population, simulator, record, max_days):
    """
    Input:
        population: a Population
        simulator:  a Simulator
        record:     a Record, or None to skip recording (tests)
        max_days:   upper bound on days (config.max_episodes)
    Output:
        last day simulated (max_days, or the day the population converged)
    """
    for day in range(1, max_days + 1):
        print(f"\n--- Episode {day} ---")

        decisions = population.decide(day)
        trips = simulator.simulate_day(day, decisions)
        population.learn(day, trips)

        if record is not None:
            record.add_day(
                day,
                decisions,
                trips,
                population.state(day),
                simulator.outputs(day),
            )

        if population.converged():
            break

    return day
