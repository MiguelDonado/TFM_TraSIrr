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
# lazy:  optional character vector of file names without extension. These files are
#        opened with arrow, but not loaded into memory. Use it for big tables.
#        Filter and select them with dplyr, and call collect() at the end to get
#        a data frame. NULL (default) loads every file into memory.
#
# Examples:
#   # Load every parquet file in r/learning_rate/data
#   data <- load_rq_data("learning_rate")
#
#   # Load only some files (skips large ones like bm_results)
#   data <- load_rq_data("learning_rate", files = c("bm_rgap", "od_routes"))
#   data$bm_rgap   # data frame read from r/learning_rate/data/bm_rgap.parquet
#
#   # Open bm_results without loading it: only the filtered rows enter memory
#   data <- load_rq_data("learning_rate", lazy = "bm_results")
#   data$bm_results |> filter(seed == "42") |> select(episode, p) |> collect()
load_rq_data <- function(rq, files = NULL, lazy = NULL) {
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
  # set_names(): Creates a named vector: the values are the paths, and the names
  # are the file names without extension, e.g. c(bm_rgap = ".../bm_rgap.parquet")
  paths <- set_names(paths, tools::file_path_sans_ext(basename(paths)))

  # Check that every file in lazy is one of the files to load. Without this check,
  # a typo in lazy would be ignored, and the big table would be loaded into memory.
  # setdiff(): Returns the elements of lazy that are not in names(paths)
  not_found <- setdiff(lazy, names(paths))
  if (length(not_found) > 0) {
    stop("File(s) in lazy not found: ", paste(not_found, collapse = ", "))
  }

  # imap(): Like map(), but the function receives two things from each element of
  # the vector: its value (path) and its name (name). We need the name to know if
  # the file is in lazy.
  # - In lazy:     open_dataset() 
  # - Not in lazy: read_parquet()
  # We get a named list, with one element per file (e.g. data$bm_rgap).
  imap(paths, \(path, name) {
    if (name %in% lazy) {
      open_dataset(path)
    } else {
      read_parquet(path)
    }
  })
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
