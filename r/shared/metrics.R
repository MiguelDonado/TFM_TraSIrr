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
