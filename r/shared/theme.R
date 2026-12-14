# ggplot2 theme shared across all thesis plots.
# Scales font sizes so figures remain legible when embedded in a LaTeX document

theme_thesis <- function() {
  theme_bw(base_size = 16) +
    theme(
      plot.title = element_text(size = 18, face = "bold"),
      plot.subtitle = element_text(size = rel(0.9)),
      axis.title = element_text(size = 16, face="bold"),
      axis.text = element_text(size = 14),
      legend.title = element_text(size = 15, face = "bold"),
      legend.text = element_text(size = 13),
      panel.grid.minor = element_blank(),
      panel.grid.major.x = element_blank(),
      strip.text = element_text(size = 15, face = "bold"),
      strip.background = element_rect(fill = "grey95")
    )
}

# X-axis for episode plots: regular ticks plus a "Learning starts (n)" tick
# at the end of the exploration phase. Ticks closer than min_gap to the
# learning start are dropped so labels don't overlap.
#
# max_episode:    last episode shown (e.g. max(data$bm_rgap$episode))
# learning_start: episode where learning starts (exploration_phase_floor)
# step:           distance between ticks. Default: about max_episode / 3
#                 (rounded down to a multiple of 10), so the axis gets
#                 ~3-4 regular ticks however many episodes there are.
#                 E.g. max_episode = 150 -> step = 50 -> ticks 0, 50, 100, 150
#                      max_episode = 275 -> step = 90 -> ticks 0, 90, 180, 270
# min_gap:        min distance between a tick and the learning start.
#                 Default: step / 2.25
# ...:            passed on to scale_x_continuous() (e.g. expand)
#
# Examples:
#   ggplot(...) + scale_x_episode(max_episode, exploration_phase_floor)
#   ggplot(...) + scale_x_episode(max_episode, exploration_phase_floor, step = 75, min_gap = 50)
scale_x_episode <- function(max_episode, learning_start, step = NULL, min_gap = NULL, ...) {
  if (is.null(step))    step    <- floor(max_episode / 30) * 10
  if (is.null(min_gap)) min_gap <- step / 2.25

  breaks <- seq(0, max_episode, by = step)
  breaks <- breaks[abs(breaks - learning_start) >= min_gap]
  breaks <- sort(c(breaks, learning_start))

  labels <- as.character(breaks)
  labels[breaks == learning_start] <- paste0("Learning\nstarts (", learning_start, ")")

  scale_x_continuous(breaks = breaks, labels = labels, ...)
}

# Warm-up (exploration) phase in episode plots: shaded region from the start
# up to the learning start, plus a dashed vertical line where learning starts.
# Returns a list of layers, so it is added like any other layer: ggplot(...) + warm_up_region(...)
#
# learning_start: episode where learning starts (exploration_phase_floor)
# label:          TRUE adds a "warm-up phase" text inside the shaded region
# label_size:     text size of that label
# fill, alpha:    fill colour and transparency of the shaded region
# color:          colour of the dashed line (and of the label)
#
# Examples:
#   ggplot(...) + warm_up_region(exploration_phase_floor)
#   ggplot(...) + warm_up_region(exploration_phase_floor, label = TRUE, label_size = 4)
#   ggplot(...) + warm_up_region(exploration_phase_floor, fill = "red", alpha = 0.08, color = "red")
warm_up_region <- function(learning_start, label = FALSE, label_size = 3.5,
                           fill = "#E8E5DE", alpha = 0.8, color = "#6F6C67") {
  layers <- list(
    annotate(
      "rect",
      xmin = -Inf, xmax = learning_start,
      ymin = -Inf, ymax = Inf,
      fill = fill, alpha = alpha
    ),
    geom_vline(
      xintercept = learning_start,
      linetype = 2, alpha = 0.4, color = color, linewidth = 0.5
    )
  )

  if (label) {
    layers <- c(layers, list(annotate(
      "text",
      x = (learning_start - 2) / 2, y = Inf,
      label = "warm-up \nphase",
      fontface = "bold", colour = color,
      vjust = 2.5, size = label_size
    )))
  }

  layers
}
