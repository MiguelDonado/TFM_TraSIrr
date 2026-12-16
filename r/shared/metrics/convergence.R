# Question: did it converge to DUE (Dynamic User Equilibrium)?
#
# - pct_converged_runs():     % of runs that converge
# - mean_pct_converged_ods(): % of OD pairs that converge, averaged over runs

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
