# Quantitative metrics shared across research questions.

# R-gap threshold (%) at or below which a run / OD pair is considered converged to DUE.
# Negative values are also considered as converged
convergence_threshold <- 5

# Percentage of runs that converge to DUE.
# A run converges if the R-gap of its own final episode is <= threshold (%).
# Only the last episode is used: if it spikes, the run has not converged,
# even if earlier episodes were fine. Negative values count as converged
# (only being close to, or below, DUE matters).
#
# rgap_df:    columns run_id, episode, rgap
#             (rgap in %, e.g. 17.3 means 17.3%)
# group_vars: columns to report the percentage by, e.g. "congestion_regime". 
# This variable is a character vector of column names
pct_converged_runs <- function(rgap_df, threshold = convergence_threshold, group_vars = character()) {
  rgap_df |>
    group_by(run_id) |>
    slice_max(episode, n = 1, with_ties = FALSE) |>
    ungroup() |>
    summarise(
      n_runs        = n(),
      n_converged   = sum(rgap <= threshold),
      pct_converged = 100 * n_converged / n_runs,
      # Range of the final-episode R-gap across runs (%).
      # max = worst run: shows how far the non-converged runs are from the threshold
      min_rgap      = min(rgap),
      max_rgap      = max(rgap),
      # all_of: Is a selection helper (here we are selecting all columns in the
      # character vector, and if some column doesnt exist it raises an error).
      # .by accepts that selection directly; with no columns, it returns one row.
      .by = all_of(group_vars)
    ) |>
    # .by keeps groups in order of first appearance; sort them (factor levels
    # for factors, e.g. congestion_regime from free-flow to high congestion)
    arrange(pick(all_of(group_vars)))
}

# Average, across runs, of the percentage of OD pairs that converge to DUE.
# An OD pair converges if its R-gap in the run's final episode is <= threshold (%).
# Negative values count as converged. OD pairs are unweighted (each counts the same).
#
# rgap_od_df: columns run_id, episode, origin, destination, rgap
#             (rgap in %, one row per run x episode x OD pair)
# group_vars: columns to report the average by, e.g. "congestion_regime".
# This variable is a character vector of column names
mean_pct_converged_ods <- function(rgap_od_df, threshold = convergence_threshold, group_vars = character()) {
  rgap_od_df |>
    # Keep each run's final episode (all of its OD pairs)
    filter(episode == max(episode), .by = run_id) |>
    # Per run: % of its OD pairs that converged
    summarise(
      pct_converged_ods = 100 * mean(rgap <= threshold),
      .by = all_of(c(group_vars, "run_id"))
    ) |>
    # Per group: average of that % across runs
    summarise(
      n_runs                 = n(),
      mean_pct_converged_ods = mean(pct_converged_ods),
      .by = all_of(group_vars)
    ) |>
    arrange(pick(all_of(group_vars)))
}

# Spearman correlation, within each seed, between a parameter (e.g. learning
# rate) and a per-run value (e.g. final R-gap, or last episode).
# Within a seed only the parameter changes (same OD matrix).
# That matters because seeds differ from each other: some OD matrices are simply
# harder and give higher R-gaps at every LR. If you pool all runs,
# that seed-to-seed noise can hide the LR effect.
# If you compare LRs within each seed, it cancels out
# +1: the value always increases when the parameter increases, 0: no relation,
# -1: the value always decreases.
#
# run_df:     one row per run, with columns seed, the parameter and the value
# param:      the parameter column, unquoted, e.g. learning_rate (must be numeric)
# value:      the per-run value column, unquoted, e.g. rgap or episode
# group_vars: columns to compute the correlation by, besides seed,
#             e.g. "congestion_regime"
#
# Example:
#   spearman_per_seed(final_runs, param = learning_rate, value = rgap, group_vars = "congestion_regime")
spearman_per_seed <- function(run_df, param, value, group_vars = character()) {
  run_df |>
    # Per seed: correlation between the parameter and the value
    summarise(
      n_values = n(),
      ## {{ }}: embracing, tells dplyr to not use the argument as a column name,
      # but instead use the value stored inside the argument as the column name.
      rho      = cor({{ param }}, {{ value }}, method = "spearman"),
      .by = all_of(c(group_vars, "seed"))
    ) |>
    # arrange works with column names, but it doesnt work 
    # if we pass a variable (vector). all_of is a selection helper, and 
    # doesnt work alone by itself.
    # pick allows it to work
    arrange(pick(all_of(c(group_vars, "seed"))))
}

# Within-seed permutation test for a trend between a parameter (e.g. learning
# rate) and a per-run value (e.g. final R-gap, or last episode).
#
# Statistic: mean over seeds of the within-seed Spearman correlation
# (spearman_per_seed). If the parameter had no effect, which run got which
# parameter value within a seed would be arbitrary. So we shuffle the values
# among the runs of the same seed (never across seeds, so each seed keeps its
# own difficulty), recompute the statistic, and repeat n_perm times. This gives
# the statistics we would see by chance alone.
#
# p-value (one-sided, in the direction of the claim): share of shuffles whose
# statistic is at least as extreme as the observed one (as high for
# "increasing", as low for "decreasing"). The +1 counts the observed
# arrangement itself as one possible shuffle, so p is never exactly 0.
#
# run_df:     one row per run, with columns seed, the parameter and the value
# param:      the parameter column, unquoted, e.g. learning_rate (must be numeric)
# value:      the per-run value column, unquoted, e.g. rgap or episode
# group_vars: columns to run the test by, e.g. "congestion_regime"
#             (at least one is needed, for the join in step 3)
# direction:  "increasing" (claim: value rises with the parameter) or
#             "decreasing" (claim: value falls with the parameter)
# n_perm:     number of shuffles (1000 takes around 10s per group). The smallest
#             possible p-value is 1 / (n_perm + 1), ~0.001 with 1000. If a
#             p-value lands near 0.05, re-run it with 10000 for more precision.
# rng_seed:   seed for the shuffles, so the p-value is the same on every render
#
# Example:
#   spearman_permutation_test(final_runs, param = learning_rate, value = rgap,
#                             group_vars = "congestion_regime", direction = "increasing")
spearman_permutation_test <- function(run_df, param, value, group_vars,
                                      direction = "increasing",
                                      n_perm = 1000, rng_seed = 123) {
  # 1. Observed statistic: mean over seeds of the within-seed Spearman
  observed <- run_df |>
    spearman_per_seed(param = {{ param }}, value = {{ value }}, group_vars = group_vars) |>
    summarise(observed_mean_rho = mean(rho), .by = all_of(group_vars))

  # 2. Statistics under "no effect": shuffle within each seed, recompute, repeat
  set.seed(rng_seed)
  shuffled <- map(1:n_perm, \(i) {
    run_df |>
      # sample(): shuffles the values among the runs of that seed.
      # The parameter column stays in place, so each parameter value now has
      # a random value from the same seed
      mutate(shuffled_value = sample({{ value }}), .by = all_of(c(group_vars, "seed"))) |>
      spearman_per_seed(param = {{ param }}, value = shuffled_value, group_vars = group_vars) |>
      summarise(shuffled_mean_rho = mean(rho), .by = all_of(group_vars))
  }) |>
    # One row per shuffle (and group)
    list_rbind()

  # 3. p-value: share of shuffles at least as extreme as the observed statistic,
  #    in the direction of the claim
  shuffled |>
    left_join(observed, by = group_vars) |>
    summarise(
      observed_mean_rho = first(observed_mean_rho),
      n_perm            = n(),
      n_as_extreme      = if (direction == "increasing") {
                            sum(shuffled_mean_rho >= observed_mean_rho)
                          } else {
                            sum(shuffled_mean_rho <= observed_mean_rho)
                          },
      p_value           = (n_as_extreme + 1) / (n_perm + 1),
      .by = all_of(group_vars)
    )
}

# Effective number of routes: exp(entropy) of a set of route probabilities or
# shares (summing to 1).
# E.g. shares (1, 0, 0) -> 1 route, (0.5, 0.5) -> 2, (0.7, 0.2, 0.1) -> ~2.2
#
# shares: numeric vector of probabilities/shares of one agent (or one OD pair)
#
# Example (per agent):
#   bm_results |> summarise(n_eff = n_eff_routes(p), .by = c(run_id, agent_id))
n_eff_routes <- function(shares) {
  # 0 * log(0) is NaN in R, but its limit is 0: routes with share 0 contribute nothing
  terms <- ifelse(shares > 0, shares * log(shares), 0)
  entropy <- -sum(terms)
  exp(entropy)
}

# Normalized effective number of routes, from 0 (all on one route) to
# 1 (spread evenly over all available routes), so agents/ODs with different
# numbers of routes are comparable.
# Undefined (NaN) when there is only 1 route: exclude those before averaging.
#
# n_eff:          effective number of routes (from n_eff_routes)
# n_alternatives: number of available routes
#
# Example (per agent):
#   bm_results |>
#     summarise(
#       n_eff          = n_eff_routes(p),
#       n_alternatives = n(),
#       .by = c(run_id, agent_id)
#     ) |>
#     filter(n_alternatives > 1) |>
#     mutate(norm_n_eff = normalize_n_eff(n_eff, n_alternatives))
normalize_n_eff <- function(n_eff, n_alternatives) {
  (n_eff - 1) / (n_alternatives - 1)
}

# GEH statistic, per link: compares a model flow with a reference flow, both
# in vehicles per hour. Standard criterion in traffic modelling: GEH < 5 is a
# good match on that link, and a model fits well if at least 85% of links have
# GEH < 5. It is scale-aware: it allows larger relative differences on
# low-flow links than on busy ones.
# GEH = sqrt(2 * (model - reference)^2 / (model + reference))
#
# model, reference: flows per link (vectors, aligned link by link).
#                   A link with both flows 0 gives NaN (0/0): drop those links
#                   before (they are unused by both, so they say nothing about the fit).
#
# Example (per link, BM vs duaIterate as reference):
#   edge_flows_table |>
#     filter(flow_BM > 0 | flow_DUE > 0) |>
#     mutate(geh = geh(flow_BM, flow_DUE))
geh <- function(model, reference) {
  sqrt(2 * (model - reference)^2 / (model + reference))
}

# GEH thresholds: a link matches well if GEH < geh_threshold; a run fits well
# if at least geh_pct_links_threshold % of its links match well.
geh_threshold           <- 5
geh_pct_links_threshold <- 85

# Winning margin of one run: % of OD pairs where BM is more dispersed minus
# % where duaIterate is. Swapping the algorithms only flips its sign.
#
# delta: one value per OD pair, n_eff_BM - n_eff_DUE
#
# Example (per run):
#   dispersion_ods |> summarise(winning_margin = winning_margin_statistic(delta), .by = run_id)
winning_margin_statistic <- function(delta) {
  pct_bm_wins <- 100 * mean(delta > 0)
  pct_duaIterate_wins <- 100 * mean(delta < 0)
  margins <- pct_bm_wins - pct_duaIterate_wins
}

# Descriptive results, averaged over the runs of each group:
# - mean_pct_bm_wins:  % of OD pairs where BM is more dispersed (delta > 0)
# - mean_median_delta: how much more dispersed BM is in a typical OD pair, in
#   effective routes (the median, so a few ODs with big differences don't dominate)
#
# deltas:     columns run_id, delta (one row per run and OD pair)
# group_vars: columns to report the averages by, e.g. "memory_level_BM".
#             This variable is a character vector of column names
#
# Example:
#   mean_pct_bm_wins(deltas, group_vars = "memory_level_BM")
mean_pct_bm_wins <- function(deltas, group_vars = character()) {
  deltas |>
    # Per run: % of its OD pairs where BM is more dispersed, and median delta
    summarise(
      pct_bm_wins  = 100 * mean(delta > 0),
      median_delta = median(delta),
      .by = all_of(c(group_vars, "run_id"))
    ) |>
    # Per group: mean over runs
    summarise(
      mean_pct_bm_wins  = mean(pct_bm_wins),
      mean_median_delta = mean(median_delta),
      .by = all_of(group_vars)
    ) |>
    # Sorts the results by the grouping columns
    arrange(pick(all_of(group_vars)))
}

# Paired permutation test on the winning margins (one value per seed).
#
# Statistic for the permutation distribution: mean of the margins over seeds. 
# If the algorithm had no effect (H0),
# the BM and duaIterate labels could be swapped within any seed, and swapping them
# flips the sign of that seed's margin. So we randomly flip the signs, recompute
# the mean, and repeat n_perm times. This gives the means we would see by chance.
#
# p-value (one-sided, BM is more dispersed): share of permuted means at least as
# high as the observed one. The +1 counts the observed arrangement itself, so p
# is never exactly 0.
#
# margins:  one winning margin per seed
# n_perm:   number of random flips
# rng_seed: seed for the flips, so the p-value is the same on every render
margin_permutation_test <- function(margins, n_perm = 10000, rng_seed = 123) {
  # 1. Observed statistic
  observed <- mean(margins)

  # 2. Statistics under "no effect": flip signs at random, recompute, repeat
  set.seed(rng_seed)
  permuted <- numeric(n_perm)   # empty vector to store the permuted means
  for (i in 1:n_perm) {
    # One random sign per seed: +1 keeps the labels, -1 swaps them
    signs <- sample(c(1, -1), size = length(margins), replace = TRUE)
    permuted[i] <- mean(margins * signs)
  }

  # 3. p-value: share of permuted means at least as high as the observed one
  #    (1e-9: so equal means are not missed because of decimal rounding)
  n_as_extreme <- sum(permuted >= observed - 1e-9)
  (n_as_extreme + 1) / (n_perm + 1)
}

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
