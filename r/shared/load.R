# Data loading shared across research questions.

# It returns a named list, with filenames as keys and as values the file 
# content converted into df.

# Reads the parquet files of a research question into a named list of data
# frames, one element per file, named by the file name without extension
# (e.g. data$bm_rgap for bm_rgap.parquet).
#
# rq:    folder name under r/, e.g. "learning_rate"
# files: optional character vector of file names without extension, e.g.
#        c("bm_rgap", "od_routes"), to read only those (useful to skip large
#        files like bm_results). NULL (default) reads every parquet in the folder.
#
# Examples:
#   # Load every parquet file in r/learning_rate/data
#   data <- load_rq_data("learning_rate")
#
#   # Load only some files (skips large ones like bm_results)
#   data <- load_rq_data("learning_rate", files = c("bm_rgap", "od_routes"))
#   data$bm_rgap   # data frame read from r/learning_rate/data/bm_rgap.parquet
load_rq_data <- function(rq, files = NULL) {
  data_dir <- here("r", rq, "data")

  paths <- if (is.null(files)) {
    list.files(data_dir, pattern = "\\.parquet$", full.names = TRUE)
  } else {
    file.path(data_dir, paste0(files, ".parquet"))
  }

  missing <- paths[!file.exists(paths)]
  if (length(missing) > 0) {
    stop("Parquet file(s) not found: ", paste(basename(missing), collapse = ", "))
  }

  # basename(paths): Returns filename (extension included)
  # file_path_sans_ext(): Remove extension
  # setnames(): Creates a named vector
  # map(read_parquet): To each element of the vector, apply the function to the
  # value of the element. We get a named vector, with df as values.
  paths |>
    set_names(tools::file_path_sans_ext(basename(paths))) |>
    map(read_parquet)
}

# Episode at which learning starts (end of the exploration / warm-up phase).
#
# Not perfectly precise: the true per-agent start is episode > warm_up AND all
# routes visited, so some agents start a few episodes later. But it's the honest
# guaranteed floor ("no agent has started learning before this point"), it's
# already computed for every run via config.warm_up, and since plots treat each
# seed's trajectory independently, a single shared floor line is consistent
# with that treatment.
#
# df: any loaded data frame with a warm_up column (e.g. data$bm_rgap).
#     All runs in it must share the same warm_up.
#
# Example:
#   exploration_phase_floor <- get_exploration_phase_floor(data$bm_rgap)
get_exploration_phase_floor <- function(df) {
  warm_up <- unique(as.numeric(df$warm_up))

  if (length(warm_up) != 1) {
    stop("Expected a single warm_up value across runs, found: ",
         paste(warm_up, collapse = ", "))
  }

  warm_up
}

# Randomly picks n representative seeds from a loaded data frame, for plots
# that show individual seed trajectories (e.g. spaghetti plots).
# The RNG seed is set inside, so the same seeds (and their colors/labels)
# are picked every time the qmd re-renders, regardless of what ran before.
#
# df:       any loaded data frame with a seed column (e.g. data$bm_rgap)
# n:        number of seeds to pick
# rng_seed: seed for the random selection
#
# Example:
#   representative_seeds <- pick_representative_seeds(data$bm_rgap, n = 3)
#   labels_seeds <- paste0("S", seq_along(representative_seeds))  # "S1" "S2" "S3"
pick_representative_seeds <- function(df, n = 3, rng_seed = 123) {
  set.seed(rng_seed)
  sample(unique(df$seed), size = n)
}
