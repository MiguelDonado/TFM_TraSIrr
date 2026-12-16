Metrics: 
1. Permutation test: Cover that BM consistently disperse more traffic across OD pairs than duaIterate. (here we are losing the magnitude, we are just looking that in general BM disperses more traffic than duaIterate for the majority of OD pairs, even if only by 0.001).
Labels: Algorithm
Output variable: Winning margin (one per run), computed from the nº effective routes per OD pair (The permutation test flips the sign of each seed's winning margin, so that is the value it works on)
Controlled variables: Seed (where to shuffle)
2. Descriptive result: % deltas > 0 averaged across seeds 
3. Descriptive result: Median delta per run, averaged over seeds (magnitude). In order to check and make sure that BM is winning duaIterate by a substantial ammount.

## 3. Ties
Some ODs will probably have delta = 0, for example when both algorithms use one route. "% with delta > 0" then isn't centred on 50% under the null. I'd use this for each seed *s*:

$$D_s = \%(\Delta_{od} > 0) - \%(\Delta_{od} < 0), \qquad T = \frac{1}{S}\sum_s D_s$$

It is centred on 0 under the null, and flipping a seed simply turns $D_s$ into $-D_s$. For example, 70% positive, 20% negative and 10% ties gives $D_s = +50$. You can still report the plain "% of ODs where BM is more dispersed" in the text.

## Hypotheses
- **H₀:** Within a seed, the algorithm has no effect on route dispersion. The BM and duaIterate labels are exchangeable, so $D_s$ is equally likely to be positive or negative (symmetric around 0).
- **H₁ (one-sided):** BM spreads traffic over more effective routes than duaIterate, so $D_s$ tends to be positive.

**For the thesis:** "H₀: for a given demand scenario (seed), the effective number of routes per OD pair does not depend on whether the assignment was produced by BM or duaIterate, so the two algorithm labels are interchangeable.

# My_Analysis 
Problem with my statistic $\%(\Delta_{od} > 0)$ is the flipping procedure would be a bit more complex to write and explain, but still valid:
Because not centered around 0, we could not just flip the sign of the metric per run. We would have to do 100 - X. 
Because it may contain ties, we cannot just say, ok my statistic was 80% now its gonna become 20%, and the reason why its wrong is because it may have ties, and the final result should be 10%. So instead, we would have to go deeper into the metric per od, and flip all the od pairs together, and then compute again the metric per run. The flip is one decision per seed, but it has to be applied to the deltas before computing the percentage.

**Yes, use mine for the test.** The p-value is the same, but you collapse to one value per seed and the flip is just a minus sign, as you first described it. It's also centred on 0, so ties need no special handling.

1. **Per OD pair:** $\Delta_{od} = N_{\text{eff}}^{BM} - N_{\text{eff}}^{DUE}$
2. **Per seed:** $D_s = \%(\Delta_{od} > 0) - \%(\Delta_{od} < 0)$
3. **Statistic:** $T$ = mean of $D_s$ over seeds
4. **Permutation:** compute $T$ for all $2^S$ combinations of signs (+/−) on the $D_s$ values
5. **p-value (one-sided):** share of combinations with $T$ ≥ the observed one

With your dev data at memory = 1.0, seed 42 gives 70 − 0 = **+70** and seed 5 gives 80 − 10 = **+70**, so $T$ = +70. That only illustrates the calculation: with 2 seeds the smallest possible p is 1/4.

**H₀:** within a seed, the BM and duaIterate labels are interchangeable, so $D_s$ is symmetric around 0.
**H₁:** BM is more dispersed, so $D_s$ tends to be positive.

**How to read T:** +70 means the share of OD pairs where BM is more dispersed is 70 percentage points larger than the share where duaIterate is. In the thesis text, I'd also give the plain percentages (BM more dispersed / tied / duaIterate more dispersed) and the median $\Delta_{od}$, since they are easier to read.

Next would be the R function for [route_dispersion.R](r/shared/metrics/route_dispersion.R), which I'd show you before editing anything. Want me to draft it?



# Reasons to choose the claude recommended statistic
**Yes, exactly.** It's a convenience, not a statistical advantage: the validity and the p-value are the same.

- **With $D_s$:** swapping the labels turns $D_s$ into $-D_s$, so one number per seed is enough. You never go back to the OD pairs.
- **With your percentage:** the one number (80%) doesn't tell you what it becomes after the swap (10%), because that depends on the ties. You have to go back to the OD deltas, or store both percentages per seed.

There is also a second, smaller benefit: **0 always means "no difference"**, so $T$ can be read directly. With your percentage, the no-effect value is 50% only if there are no ties.

Strictly speaking, two things are involved:
1. **Swapping the labels just changes the sign of $D_s$.** This is true by construction, because it is a difference (BM − duaIterate), and it's what makes the flip easy.
2. **$D_s$ is symmetric around 0.** This is true only *under H₀*: if the labels are interchangeable, $+D_s$ and $-D_s$ are equally likely. It's what makes the flip valid as a test.

So in the thesis you don't need to present symmetry as a reason for choosing the statistic. One sentence is enough: "We use the difference between the two percentages so that swapping the algorithm labels within a seed simply reverses the sign of the statistic."