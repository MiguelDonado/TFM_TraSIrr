# Congestion regime labels shared across research questions.

# Fixed mapping from number of agents to congestion regime, so each n_agents
# value always gets the same label regardless of which subset is present
# in the data (e.g. a run with only 2000 agents -> "High (2000)").
congestion_regime_tiers <- c(
  "1300" = "Near free-flow",
  "1550" = "Moderate",
  "2000" = "High"
)

# Builds the congestion_regime factor from n_agents.
# Levels are ordered free-flow -> high and only include the regimes present
# in the data, so plots don't show empty facets for regimes that weren't run.
# Stops if an n_agents value has no regime defined in congestion_regime_tiers.
make_congestion_regime <- function(n_agents) {
  n_agents <- as.character(n_agents)

  unknown <- setdiff(unique(n_agents), names(congestion_regime_tiers))
  if (length(unknown) > 0) {
    stop("No congestion regime defined for n_agents = ", paste(unknown, collapse = ", "),
         ". Add it to congestion_regime_tiers in r/shared/congestion_regime.R.")
  }

  present <- names(congestion_regime_tiers)[names(congestion_regime_tiers) %in% n_agents]

  factor(
    n_agents,
    levels = present,
    labels = paste0(congestion_regime_tiers[present], " (", present, ")")
  )
}
