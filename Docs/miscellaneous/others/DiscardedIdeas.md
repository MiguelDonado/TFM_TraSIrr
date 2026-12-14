**Purpose**: Track ideas that were considered (or even implemented) and discarded at the end, and why.
**Structure of the document**: one section per idea (what it was + why it was discarded + when to reconsider it)

# Discarded Ideas

## 1. Migrate from pip to uv

**Why it was discarded**
- The current setup works and already pins exact versions.
- It requires changing the Dockerfile and `.dockerignore`, and rebuilding and pushing the image to Docker Hub.

## 2. FCD output (vehicle XY positions over time)

**What it was**
- SUMO's floating car data output: the XY position of a sample of vehicles (20%, `device.fcd.probability = 0.2`) at every timestep.
- Every episode it was parsed, filtered to post-warm-up agents, accumulated, and saved at the end of the run as `data/processed/fcd.parquet` (zstd level 9, `vehicle_id` as category to make it smaller), then logged to MLflow under `processed/`.

**Why it was discarded**
- Nothing ever read it back: no `data.yaml`, R script, script or test used it.
- It was the second-largest artifact: ~15 MB per run, 15.5 GB across 1,063 runs (`mlruns` went from 43 GB to 29 GB after deleting the old copies, with the disk at 86%).
- It also cost time every run: SUMO writing the XML plus parsing it every episode.
- Removing it changed no results (`check_simulation.py small` gave the same values as before).

**How to bring it back**
The last version of the code with FCD is commit `ac906a1` (main, 2026-12-14). It was spread over several files, so check them all out at that commit, e.g. `git show ac906a1:src/experiment.py`:

| File | What it did |
|------|-------------|
| `src/simulation/scenario.py` | Enabled the output in the `.sumocfg`: `"fcd-output": FCD_XML`, `"fcd-output.attributes": "x,y"` in `report_outputs`, and `device_outputs={"device.fcd.probability": "0.2"}` |
| `src/config/paths.py` | `FCD_XML` (`data/raw/fcd-export.xml`) and `FCD_PARQUET` (`data/processed/fcd.parquet`) |
| `src/parsing/parser.py` | `Parser.extract_fcd_flat(episode)`: flattens the nested `timestep > vehicle` structure into rows `episode, timestep, vehicle_id, x, y` |
| `src/parsing/sumo_outputs.py` | `parse_fcd(episode)`: wraps `extract_fcd_flat` on `FCD_XML` |
| `src/experiment.py` | `prepare_data()`: parse + `_filter_post_warm_up`; `accumulate_results()`: `"fcd": ("fcd_result", "extend")`; `save_processed_data()`: the special zstd/category save |
| `src/utils/helper_run_training.py` | `"fcd": []` in `results_dict` |
| `src/config/config.yaml` | `fcd` XPath section (`timesteps`, `vehicle`); it wasn't actually used by the parser |

No change was needed in `mlflow_tracking/simulation.py`: it logs the whole `processed/` folder, so the file was uploaded automatically.

**When to reconsider it**
- If an analysis needs actual vehicle positions/trajectories (e.g. animations or spatial plots of where vehicles are at a given time) that `vehroute` (per-edge exit times) or `edgedata` (per-edge density/flow) can't provide.
- If so, consider logging it only for the runs that need it, given its size.

