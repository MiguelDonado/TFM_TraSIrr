# Question: do route flows settle down by the end of the run?
#
# - route_share_sd_runs(): how much route shares fluctuate in the final episodes

# Route flow stability of each run: how much route shares fluctuate around
# their own mean over the final episodes (0 = flows do not change at all).
# E.g. 0.02 -> a used route's share of its OD demand typically deviates from
# its mean share by about 2 percentage points.
#
# flow_paths: columns run_id, origin, destination, path, episode, count
# n_episodes: size of the final window (last episodes of each run)
# min_share:  only routes with a mean share above this count as used. Unused
#             routes have SD ~0 and would dilute the average
#
# Returns one row per run: run_id, route_share_sd
route_share_sd_runs <- function(flow_paths, n_episodes = 20, min_share = 0.01) {
  flow_paths |>
    # Keep the final window of each run
    filter(episode > max(episode) - n_episodes, .by = run_id) |>
    # Flow per route and episode (summed over departure time intervals)
    summarise(
      flow = sum(count),
      .by = c(run_id, origin, destination, path, episode)
    ) |>
    # 1. Share of each route in its OD demand
    mutate(demand = sum(flow), .by = c(run_id, origin, destination, episode)) |>
    mutate(share = flow / demand) |>
    # Episodes where a route carries no flow have no row: add them with share 0,
    # otherwise the SD would ignore them
    group_by(run_id, origin, destination, demand) |>
    complete(path, episode, fill = list(share = 0)) |>
    ungroup() |>
    # 2. Per route: mean and SD of its share over the window
    summarise(
      mean_share = mean(share),
      sd_share   = sd(share),
      .by = c(run_id, origin, destination, demand, path)
    ) |>
    # 3. Keep only the used routes
    filter(mean_share > min_share) |>
    # 4. Per OD: mean SD over its used routes
    summarise(sd_od = mean(sd_share), .by = c(run_id, origin, destination, demand)) |>
    # 5. Per run: mean over ODs, weighted by demand
    summarise(route_share_sd = weighted.mean(sd_od, w = demand), .by = run_id)
}
