# Question: does the result rise or fall with a parameter (e.g. learning rate)?
#
# - spearman_per_seed():         correlation parameter-result within each seed
# - spearman_permutation_test(): could that trend be just chance? (p-value)

# Spearman correlation, within each seed, between a parameter (e.g. learning
# rate) and a per-run value (e.g. final R-gap, or last episode).
# Within a seed only the parameter changes (same OD matrix).
# That matters because seeds differ from each other: some OD matrices are simply
# harder and give higher R-gaps at every LR. If you pool all runs,
# that seed-to-seed noise can hide the LR effect.
# If you compare LRs within each seed, it cancels out
#
# Example (2 seeds, 2 learning rates):
#   seed  LR   rgap
#   1     0.3     1
#   1     0.6     2
#   6     0.3    20
#   6     0.6    40
# Within each seed: higher LR -> higher R-gap, so rho = 1 in both seeds.
# Pooling the 4 runs: rho = 0.45. Seed 6 with LR 0.3 (20) has a higher R-gap than
# seed 1 with LR 0.6 (2), which looks like "lower LR -> higher R-gap". But that is
# because seed 6 is harder, not because of the LR.
#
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
# p-value: share of shuffles whose statistic is at least as extreme as the
# observed one (as high for "increasing", as low for "decreasing", as far from
# 0 on either side for "two-sided"). The +1 counts the observed
# arrangement itself as one possible shuffle, so p is never exactly 0.
#
# run_df:     one row per run, with columns seed, the parameter and the value
# param:      the parameter column, unquoted, e.g. learning_rate (must be numeric)
# value:      the per-run value column, unquoted, e.g. rgap or episode
# group_vars: columns to run the test by, e.g. "congestion_regime"
#             (at least one is needed, for the join in step 3)
# direction:  "increasing" (claim: value rises with the parameter) or
#             "decreasing" (claim: value falls with the parameter) or
#             "two-sided" (claim: the parameter has an effect, in either
#             direction; the sign of observed_mean_rho tells which one)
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
  # Stop if direction is misspelled
  stopifnot(direction %in% c("increasing", "decreasing", "two-sided"))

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
                          } else if (direction == "decreasing") {
                            sum(shuffled_mean_rho <= observed_mean_rho)
                          } else {
                            # two-sided: ignore the sign, only the strength counts
                            sum(abs(shuffled_mean_rho) >= abs(observed_mean_rho))
                          },
      p_value           = (n_as_extreme + 1) / (n_perm + 1),
      .by = all_of(group_vars)
    )
}
