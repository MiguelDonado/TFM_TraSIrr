# Question: how spread out are drivers over the available routes?
#
# Measure the dispersion:
# - n_eff_routes():    effective number of routes
# - normalize_n_eff(): same, from 0 (one route) to 1 (spread evenly)
#
# Compare it between algorithms (is BM more dispersed than duaIterate?):
# - winning_margin_statistic(): % of OD pairs BM wins minus % duaIterate wins
# - mean_pct_bm_wins():         descriptive results, averaged over runs
# - margin_permutation_test():  could that margin be just chance? (p-value)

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
  margin <- pct_bm_wins - pct_duaIterate_wins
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
