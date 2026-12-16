# Experiments workflow

How a study goes from an idea to plots: **design → run → review in MLflow → pull data → analyze in R**.

```
experiments/<study>/design.yaml  ──run_batch.py──▶  MLflow runs (tag study=<study>)
                                                        │  review in UI, tag status=active
r/<analysis>/data.yaml  ────────run_analysis.py──────────┘
        │
        ▼
r/<analysis>/data/*.parquet  ──load_rq_data()──▶  r/<analysis>/<analysis>.qmd  ──▶  figures/
```

---

## 0. Concepts

- **Study**: a set of simulations defined by one grid. A research question (e.g. `rational`)
  is one kind of study, but a study can have **any name** (e.g. `threshold_density`).
  Names may only use letters, digits and underscores.
- **Analysis**: a folder under `r/` that pulls the runs of a study from MLflow and makes
  the plots. 

### Thesis RQs and their names in the code

The code (`experiments/`, `r/`, MLflow `study` tag) uses concept names instead of RQ
numbers. `Docs/Research/Analysis/analysis.md` uses the thesis numbers. Some comments in
`src/` still have old code numbers, which are **not** the thesis ones.

| Thesis | Code | Topic |
|--------|------|-------|
| RQ1 | `rational` | Convergence of BM towards DUE |
| RQ2 | `spatial_comparison_qualitative`, `spatial_comparison_quantitative` | BM vs duaIterate. Each has `link.qmd` and `path.qmd`. Qualitative: one run. Quantitative: sweep over seeds and memory levels |
| RQ3 | `memory_level` | Memory level |
| RQ4 | `disruption` | Disruption and recovery |
| RQ5 | `learning_rate` | Learning rate |
| RQ6 | `risk_aversion` | Risk aversion (travel-time variability) |
| RQ7 | `waiting_time_aversion` | Waiting-time aversion |
| RQ8 | `nonlinear_response` | Nonlinear response |
| – | `heterogeneous_memory` | Heterogeneous memory |
| – | `agent_learning_process` | Learning process of one agent |

Thesis RQ2 (BM vs duaIterate) is split in two folders, because `run_analysis.py` fills
each `data/` folder from either one run or a sweep:

```
r/spatial_comparison_qualitative/      ← 1 run
├── link.qmd        sumo-gui replay
├── path.qmd        route map for one OD
└── data.yaml, data/, figures/

r/spatial_comparison_quantitative/     ← sweep
├── link.qmd        GEH
├── path.qmd        effective routes + permutation test
└── data.yaml, data/, figures/
```

---

## 1. Create a study

Copy the example folder and give it any name:

```sh
cp -r experiments/example experiments/<study>
```

Each study folder has up to two design files:

| File | Base config | Use |
|------|-------------|-----|
| `design.yaml` | `experiments/base.yaml` (production scale) | The real, overnight runs |
| `design_dev.yaml` | `experiments/base_dev.yaml` (~10x smaller) | Fast runs during the day, to build/debug the R analysis against real-shaped data. Optional |

A design file sets a base config and a grid. Any parameter of the base config can be
overridden as `<section>: <parameter>: [values]`. One run is launched for **every
combination** of the listed values.

```yaml
base_config: experiments/base.yaml

grid:
  randomness:
    seed: [42, 5, 23, 8, 77]
  demand:
    n_agents: [2000]
```

Always include `seed` as a grid axis: results are summarised as mean ± sd over seeds.

---

## 2. Run the study

```sh
python scripts/run_batch.py <study> [<study> ...]    # production
python scripts/run_batch.py <study> --dev            # dev scale (design_dev.yaml)
python scripts/run_batch.py <study> --shutdown       # power off when done
python scripts/run_batch.py <study> --promote        # runs become active when they finish
python scripts/run_batch.py <study> --promote --archive-previous   # ...and replace the old final sweep
```

| Flag | What it does |
|------|--------------|
| `--dev` | Use `design_dev.yaml` (dev scale) |
| `--promote` | Each run tags itself `status = active` when it finishes (crashed runs stay untagged). Use it when you already know the sweep is final, e.g. a re-run with the final algorithm |
| `--archive-previous` | At the start of each study, archive its current `active` runs. Independent of `--promote`. Not allowed with `--dev` |
| `--shutdown` | Power off the computer when the batch ends |

- Several studies run back to back, so a full sweep can be launched before going to bed.
- A crashed combination or study is logged and the batch moves on to the next one.
- Log (console + file): `experiments/logs/<timestamp>.log`, with a summary at the end
  (`OK`, `FAILED`, `SKIPPED` if the design file doesn't exist).
- Each run is tagged in MLflow with `study = <study>` (exactly as typed on
  the command line, e.g. `rational`).

---

## 3. Review the runs in MLflow

Only runs tagged `status = active` are analyzed. A run's `status` tag goes through:

| Status | Meaning | How it gets there |
|--------|---------|-------------------|
| (no tag) | Just produced, not checked yet | `run_batch.py` |
| `active` | Final, goes into the analysis | By hand in the UI, or `run_batch.py --promote` |
| `archived` | Kept, but not analyzed (replaced by a newer sweep, or rejected) | By hand in the UI, in bulk with `manage_runs.py`, or `run_batch.py --archive-previous` |

If the sweep was run with `--promote`, there's nothing to do in this step.

Bulk operations over a whole study:

```sh
python scripts/manage_runs.py <study> --archive            # dry run: lists active runs that would be archived
python scripts/manage_runs.py <study> --archive --apply    # archive them
python scripts/manage_runs.py <study> --restore --apply    # remove the status tag from archived runs
```

Dev-scale runs (`config_name = development`) are never pulled into an analysis.

Runs logged before 2026-12-14 got their `study` tag from `scripts/one_off/migrate_study_tag.py`;
they also keep the old `research_question` tag and param.

---

## 4. Pull the data: `run_analysis.py` + `data.yaml`

Before, every RQ had its own copy of the MLflow-download code. Now there is **one generic
script**, and each analysis only *declares* what it needs in `r/<analysis>/data.yaml`:

```sh
python scripts/run_analysis.py <analysis>     # e.g. learning_rate
```

It reads `r/<analysis>/data.yaml`, finds the matching runs, and writes the files to
`r/<analysis>/data/`.

To run it with a memory limit (so a large pull can't freeze the computer), see Usage in
the `scripts/run_analysis.py` docstring.

Runs selected: `study = <source>`, `run_type = simulation`,
`status = active`, `config_name = production`.

### 4.1 Multi-run analysis (the usual case)

Each artifact is downloaded from **every** matching run and concatenated into one
parquet file, `r/<analysis>/data/<name>.parquet`.

```yaml
source: nonlinear_response                     # study tag of the runs to read
params: [seed, warm_up, stimulus_tau, memory_level]   # MLflow params added as columns
artifacts:                                     # local name -> artifact path inside each run
  bm_rgap:    DUE/BM/R-gap/rgap.parquet
  agents_od:  environment/agents_od.parquet
  bm_results:                                  # long form, to pass per-artifact options
    path: agent_state/BM_results.parquet
    last_episode_only: true
```

| Key | Required | What it does |
|-----|----------|--------------|
| `source` | yes | Study tag of the runs to read |
| `artifacts` | yes | `name: path` (short form) or `name: {path: ..., <options>}` (long form) |
| `params` | no | MLflow params attached as columns, so every row can be traced back to its run (e.g. its seed). `run_id` is always added |

Per-artifact options (long form):

| Option | What it does |
|--------|--------------|
| `last_episode_only: true` | Keep only each run's last episode before concatenating. For large episode-indexed files (e.g. `bm_results`) when only the final state is needed; keeps memory low |

### 4.2 Single-run analysis (e.g. spatial_comparison_qualitative)

For an analysis built on exactly **one** run. It copies the files exactly as they are. It fails if more than one active run matches: archive the extra ones first.

```yaml
source: spatial_comparison_qualitative
single_run: true
param_files:                    # write run params to text files
  network_stem.txt: network     # data/network_stem.txt contains params.network
artifacts:
  bm_edgedata.parquet: processed/edgedata.parquet
  routes_bm.rou.xml:   DUE/BM/routes_last_episode.rou.xml
```

| Key | What it does |
|-----|--------------|
| `single_run: true` | Switches to single-run mode |
| `param_files` | `filename: param` — writes the value of an MLflow param to a text file |

Unknown keys in `data.yaml` are rejected, so a typo fails loudly instead of being ignored.

---

## 5. Analyze in R

Each analysis folder looks like:

```
r/<analysis>/
├── data.yaml          # what to pull (section 4)
├── data/              # filled by run_analysis.py
├── figures/           # saved plots
└── <analysis>.qmd
```

Shared helpers live in `r/shared/` and are `source()`d from the qmd:

## Checklist for a new study

1. `cp -r experiments/example experiments/<study>` and edit the grid (+ `design_dev.yaml` if wanted).
2. `python scripts/run_batch.py <study> --dev` → build the analysis against dev data.
3. `python scripts/run_batch.py <study>` (overnight, optionally `--shutdown`).
   - Already final? Add `--promote` (and `--archive-previous` to replace the old sweep) and skip step 4.
4. Review the runs in MLflow, tag the good ones `status = active`
   (archive old sweeps with `manage_runs.py`).
5. Create `r/<analysis>/data.yaml` (copy an existing one).
6. `python scripts/run_analysis.py <analysis>`.
7. Render `r/<analysis>/<analysis>.qmd`.
