# Saves a figure with fixed dimensions, so the output never depends on the
# size of the RStudio Plot pane (ggsave's default when width/height are omitted).
fig_units <- "in"
fig_dpi   <- 300

save_plot <- function(spec, plot = last_plot()) {
  ggsave(
    filename = spec$path,
    plot     = plot,
    width    = spec$width,
    height   = spec$height,
    units    = fig_units,
    dpi      = fig_dpi
  )
}
