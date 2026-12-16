# Path flows in the final episode of each run
#
# Grouping (steps):
#   1. by run_id:                keep the final episode
#   2. by run_id, OD pair, path: sum over time intervals -> 1 row per path
#
# flows:     columns run_id, origin, destination, time_interval, path, episode, count
# keep_cols: other columns to keep. They must have a single value per run
#            (e.g. seed, memory_level), so they don't change the grouping
#
# Example:
#   final_path_flows(data$flows_bm, keep_cols = c("seed", "memory_level"))
final_path_flows <- function(flows, keep_cols = character()) {
  flows |>
    filter(episode == max(episode), .by = run_id) |>
    summarise(
      flow = sum(count),
      .by = all_of(c("run_id", keep_cols, "origin", "destination", "path"))
    )
}
