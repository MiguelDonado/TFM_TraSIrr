## Spearman Correlation
There's a detail in your setup: **your runs are paired by seed.** Your RQ3 code notes that the OD matrix differs between seeds but is the same across learning rates for a given seed. So seed 10 at LR 0.3, 0.6 and 0.9 is the same scenario with only the LR changed. That matters because seeds differ from each other: some OD matrices are simply harder and give higher R-gaps at every LR. If you pool all runs, that seed-to-seed noise can hide the LR effect. If you compare LRs within each seed, it cancels out.

**What I'd use, from simplest to most formal:**

**1. Effect size: Spearman correlation between LR and final R-gap within each seed, averaged over seeds.** Spearman measures how consistently R-gap goes up when LR goes up. It looks only at the order, not at a straight-line relation. It's +1 if R-gap always rises with LR, 0 if there's no relation, and −1 if it always falls. A value like 0.7 means "mostly increasing". This is the number that measures the trend.

## Spearman Correlation vs Pearson Correlation
Both measure "does Y go up when X goes up", but they answer slightly different questions:
- **Pearson**: Uses the actual values and measures how well the points fit a straight line. It's 1 only if R-gap rises by the same amount for each step in LR.
- **Spearman**: First replaces the values with their ranks (1st, 2nd, 3rd) and then does the same calculation. So it measures only whether the order matches: does R-gap always rise when LR rises, by any amount?
  
## Why Spearman fits your case better:

1. Your claim is about direction, not a straight line. 
2. Outliers. Spearman is less sensitive.
3. With few points per seed, a single value can dominate Pearson, ranks are more stable.

When Pearson (or rather a regression slope) is the right tool: if you wanted to claim a rate, e.g. "each +0.1 in LR adds about 0.5 points of R-gap". That's a claim about the size of each step, and it only makes sense if the relation really is roughly linear.