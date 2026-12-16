# Question: do the link flows of the model match the reference flows?
#
# - geh():          GEH statistic per link (GEH < 5 is a good match)
# - geh_fit_runs(): per run, % of links with GEH < 5 and whether it fits well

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

# Link fit of each run: % of links whose model flow matches the reference
# (GEH < 5), and whether the run is a good fit (at least 85% of its links).
#
# edge_flows: columns run_id, seed, memory_level, edge, flow_BM, flow_DUE
#             (one row per run and link)
#
# Returns one row per run
geh_fit_runs <- function(edge_flows) {
  edge_flows |>
    # Links used by neither algorithm: GEH is 0/0, and they say nothing about the fit
    filter(flow_BM > 0 | flow_DUE > 0) |>
    # GEH of each link
    mutate(geh = geh(flow_BM, flow_DUE)) |>
    # Per run: summary over its links
    # (seed and memory_level are in .by only to keep the columns)
    summarise(
      n_links               = n(),
      pct_links_geh_below_5 = 100 * mean(geh < geh_threshold),
      good_fit              = pct_links_geh_below_5 >= geh_pct_links_threshold,
      .by = c(run_id, seed, memory_level)
    )
}
