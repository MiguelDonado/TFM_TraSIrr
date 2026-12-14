Here it is for your RQ3 data, within one congestion regime.

**Observations:** 30 runs, each one final R-gap value: 10 seeds × 3 learning rates.

**How they're organised:**
- **Groups (the thing being tested):** the 3 learning rates, 0.3, 0.6 and 0.9, with 10 observations each.
- **Blocks (what you shuffle within):** the 10 seeds, with 3 observations each, one per LR.

```
            LR 0.3   LR 0.6   LR 0.9
seed 10      2.1      2.8      3.9      ← one block: 3 values, same OD matrix
seed 23      1.7      2.0      3.1
...          ...      ...      ...
seed 94      2.4      3.0      4.6
```

**What one shuffle does:** inside each seed, randomly reassign the 3 LR labels to that seed's 3 R-gap values. For seed 10, for example, 2.1 might now be labelled "0.9" and 3.9 "0.3". Values never move between seeds, so each seed keeps its own difficulty level. Only the link between LR and R-gap within the seed is broken, and that's exactly what "LR has no effect" means.

After each shuffle you recompute the same statistic: the per-seed Spearman ρ, then the mean over the 10 seeds. Repeat thousands of times, then compare with your real mean ρ of 0.95.

**What chance looks like in your case:** each seed has 3 values, so there are only 3! = 6 possible orderings, and each seed's ρ can only be:

| ρ | Orderings out of 6 |
|---|---|
| 1 (perfectly increasing) | 1 |
| 0.5 | 2 |
| −0.5 | 2 |
| −1 | 1 |

If LR had no effect, each seed would have a 1-in-6 chance of ρ = 1. To get a mean of 0.95 or higher, you need at least 9 seeds at 1 and the remaining one at 0.5 or 1. The probability is

(1/6)¹⁰ + 10 · (1/6)⁹ · (2/6) ≈ **0.00000035**

With 10 seeds × 6 orderings there are 6¹⁰ ≈ 60 million possible shuffles, so in practice you'd draw something like 10,000 at random. None of them will reach 0.95, so you'd report **p < 0.0001**, i.e. less than 1 in 10,000 shuffles.

**Two consequences:**
- **Run it per congestion regime.** The shuffling and the test are done separately for each regime, the same as the correlation.
- **The number of LR levels drives what the test can detect.** With only 3 LRs per seed, each seed contributes very little information, since ρ has only 4 possible values. Here the effect is so consistent that it doesn't matter. With more LR levels in the production run, each seed's ρ becomes finer-grained and the test can also detect weaker trends.


- "Extreme" here means in one direction: high. Your claim is that higher LR gives higher R-gap, so the p-value is the share of shuffles whose mean ρ is at least as high as the observed 0.95. That's a one-sided test. A strongly negative mean ρ wouldn't support your claim, so it shouldn't count as evidence for it.

- What a small p-value lets you say: "a trend this consistent is very unlikely if LR had no effect, so LR does affect the final R-gap, in the increasing direction."


The `left_join()` attaches the observed value to every shuffle row, so each shuffle can be compared with it. Here's what the two tables look like just before the join, with 3 congestion regimes and 1,000 shuffles:

**`shuffled`**: one row per shuffle and regime, so 3,000 rows:

| congestion_regime | shuffled_mean_rho |
|---|---|
| Near free-flow (1300) | 0.10 |
| Moderate (1550) | −0.25 |
| High (2000) | 0.05 |
| Near free-flow (1300) | 0.40 |
| … | … |

**`observed`**: one row per regime, so 3 rows:

| congestion_regime | observed_mean_rho |
|---|---|
| Near free-flow (1300) | 0.30 |
| Moderate (1550) | 0.60 |
| High (2000) | 0.95 |

**The join:**
```r
shuffled |> left_join(observed, by = group_vars)
```
`by = group_vars` is `"congestion_regime"` here. For each row of `shuffled`, dplyr looks up the row in `observed` with the same `congestion_regime` and copies its `observed_mean_rho` into a new column. The result still has 3,000 rows:

| congestion_regime | shuffled_mean_rho | observed_mean_rho |
|---|---|---|
| Near free-flow (1300) | 0.10 | 0.30 |
| Moderate (1550) | −0.25 | 0.60 |
| High (2000) | 0.05 | 0.95 |
| Near free-flow (1300) | 0.40 | 0.30 |
| … | … | … |

Every High shuffle now sits next to High's observed 0.95, and every Moderate shuffle next to Moderate's 0.60, and so on.

**Why the join is needed:** the next step, the `summarise(..., .by = congestion_regime)`, works row by row inside each regime:
- `sum(shuffled_mean_rho >= observed_mean_rho)` compares the two columns on the same row. That only works once both values are in the same table.
- `first(observed_mean_rho)` takes the observed value back out for the output. It's the same on every row of a regime, so the first one is enough.

"Left" join means "keep all rows of the left table (`shuffled`)". Here every regime appears in both tables, so a plain inner join would give the same result. This is also why the function needs at least one `group_vars` column: without one there's nothing to match rows on, and the join fails.