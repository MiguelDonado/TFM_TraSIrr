## RQ1
1. FIRST PLOT
   1. **Claim**: Rational drivers converge towards DUE. 
   2. **Quantitative metric**: 
      1. Percentage of converged seed (R-gap threshold 5%). 
         It means that the mean over the window is below epsilon.
        - Specifics: 
          - Only look at the last episode.
          - Use a high number of seeds.
          - We do not care about negative values. Cuz with high congestion we get all positive values, or very close
2. SECOND PLOT
   1. **Claim**: All time intervals improve at roughly the same time || No diagonal pattern by which later intervals take longer
   2. **Quantitative metric**:
      1. Bayesian change-point model: For more details see /home/miguel/6.Projects/Thesis/Docs/research/bayesian_change_point_model.md (no muy relevante)
        - General idea:
          - Find the episode at which it improves. Then check these episodes are close together, and dont increase for later intervals.
          - I can answer both claims.
          - I got 
        - Specifics:
          - Use 3 segments. That leads to two change-points.
          - I will use the **time interval groups**. Remember I made groups containing 10 time intervals each. 
            Benefits: 
            - The median smooths the data for you. (spikes are filtered out)
            - The analysis matches the figure.
            - More computationally cheap.
      2. Linear regression (slope is how much increases the episode to converge as variable I (interval) increases.). $E = \beta_0 + \beta_1I + \epsilon$ 
3. THIRD PLOT
   1. **Claim**: All OD pairs achieve good R-gap values. Main worry was that negative and positive OD pairs R-gap values were compensating, and that was the reason why a good aggregate R-gap value was achieved.
   2. **Quantitative metric**: 
      1. Average of the percentage of converged OD pairs per seed (R-gap threshold 5%). 
        - Specifics: 
          - Only look at the last episode.
          - Use a high number of seeds.
          - We do not care about negative values. Same reasoning we applied for the first plot. 
          - Negative values should not be very negative, relatively close to 0.
## RQ2
1. FIRST PLOT
   1. **Claim**: Link-flows between both algorithms are similar.
   2. **Quantitative metric**: For more details see written notes.
      1. Permutation tests over relative L2 Errors (E). It answers directly if the difference is real or not. **Allows me to answer if the difference is real**
      2. I could show a boxplot of relative L2 errors. One box for different seeds of RL VS DUE, and another box for different seeds of DUE vs DUE. I should sistematically see that box RL vs DUE takes higher E values than box DUE vs DUE. **Allows me to answer how large is the difference**.
2. SECOND PLOT
   1. **Claim**: duaIterate concentrates more the traffic on fewer routes than BM. So BM generates more dispersed traffic distributions, and hence seems to be more realistic.
   2. **Quantitative metric**: 
      1. Average of differences of Nº effective routes per OD pair per algorithm.
         - Specifics:
           - Even though OD pairs may have different possible routes, within same OD pair the BM and duaIterate face the same OD pair, so that variation cancels.
           - duaIterate only knows routes that were the shortest at some iteration.
           - The fact that both may contain different route sets, possibly with different routes and also with a different number of routes, I do not consider it to be a problem, cuz duaIterate is also allowed to use as many routes as Bush Mosteller, but it ended up using less routes cuz the inner workings of the algorithm.
         - Steps:
           1. Compute differences per OD pair: $\Delta_{od} = N_{\text{eff}}^{BM}(od) - N_{\text{eff}}^{DUE}(od)$
           2. Compute average across differences
      2. Paired permutation test (permutation test of those differences)
## RQ3
1. FIRST PLOT
   1. **Claim**: Regardless the memory level it converges towards DUE.
   2. **Quantitative metric**: 
      1. Percentage of converged seed (R-gap threshold 5%). 
2. SECOND PLOT
   1. **Claim**: New observations may have a stronger effect on the perceptions about routes when memory is lower than with high memory. Because for example with perfect memory each new observation contributes only 1/N to the average.
   2. **Quantitative metric**:
        - I will not use any quantitative metric for this case, cuz it is strongly related with the next plot, in which I talk about the route flow stability, and how lower memory leads to more instability. 
3. THIRD PLOT
   1. **Claim**: Lower memory leads to agents that are more responsive to surprising observations. For example, a poor travel-time observation on the most likely route can substantially reduce its choice probability and shift probability towards other routes. The greater responsiveness to recent observations at lower memory levels therefore results in more frequent changes in route choice and greater variability in route flows. In contrast, with higher memory levels, agents tend to stabilise their route choices earlier.
   2. **Quantitative metric**:
      The final window may have whatever size I want. Lets say the final 20 episodes.
      $$\text{share}_r(t) = \frac{f_r(t)}{d_{od}}, \qquad \sigma_r = \text{SD}\big(\text{share}_r(t)\big) \text{ over the final window}$$
      - $\sigma_r$ = 0.05 means the route's share of its OD pair's traffic fluctuates by about **5 percentage points** from episode to episode.
      - $$\sigma_{od} = \text{mean of } \sigma_r \text{ over routes with mean share} > 1\%$$
      - $\frac{1}{OD}\sum_{od \in OD}\sigma_{od} \cdot f_{od}$ (weighted average of OD standard deviations)
      Explanation of some details about this metric:
      1. Standard deviation of shares, instead of flows. To avoid following problem: 
      The standard deviation of a route's flow depends on how much traffic the route carries. A route with 300 vehicles fluctuating by 10% has a standard deviation of 30. A route with 20 vehicles fluctuating by 50% has a standard deviation of 10. The busy route looks less stable even though it's far more stable relative to its size. 
      2. **Look only at the stability among the routes that are used:** An average the more terms it has the less weight each observation has into the average. So we only want to check how the stability evolved for the routes that carry some flow, the routes that are horrendous they will never carry flow, they would get std deviation of 0, and they would dilute the average. Example of that problem:
         - **OD A:** 2 routes, both fluctuating. Standard deviations 0.10 and 0.10, so the average is **0.10**.
         - **OD B:** the same 2 fluctuating routes plus 4 routes nobody uses (standard deviation ≈ 0). Average (0.10 + 0.10 + 0 + 0 + 0 + 0) / 6 = **0.03**.
      3. A similar thing happens with the OD pairs. Cuz we are averaging over OD pairs, each contributes the same. So we wanna do a weighted average, using as weights the demand of each OD pair. If an OD pair has small demand, it is easy for it to get large standard deviation values, and they would distort the final average over OD pairs. Example:
      All OD pairs demand 200, but one OD pair has 20 vehicles only. We get a standard deviation for that OD pair of 50%. That would distort the other standard deviations that might be smaller. So we weight each OD pair by its demand.

## RQ4 (DISRUPTION RECOVERY SCENARIO)
FIRST PLOT
   1. **Claim**: Lower memory drivers adapt faster and recover partially, whereas perfect memory does not recover, and adapt slower.
   2. **Quantitative metric**:
      - Recovery ratio: window of flow on disrupted edges before restoration / window of flow on disruption edges after restoration. I can show a boxplot. I could also take an average over seeds and that way I would get only one number.
      - Adaptation time: nº episodes it takes to go below 10% of pre-disruption window levels. I can show a boxplot. I could also take an average over seeds and that way I would get only one number.
      SECOND PLOT
   1. **Claim**: Paths that were disrupted its flow reduces during disruption period (this reduction/adaptation is faster for lower memory agents). They recover in the case of lower memory agents and they do not recover for perfect memory agents.
   2. **Quantitative metric**:
      The flow on the disrupted edges (plot 1) is essentially the sum of the flows on all paths that use those edges, so the two sets of numbers will tell the same story. The path-level version is the more precise one: it measures agents' route choices directly and excludes paths that were never used.
      -  (Optional cuz its very similar to the previous metric) We distinguish 3 groups of paths per OD pair:
         1. **Disrupted paths that carried flow before the disruption** (for example a mean share > 1% in the pre-disruption window). These are the only paths where "reduce" and "recover" mean anything.
         2. **Disrupted paths that carried no flow before.** They can't reduce, and "recovering" to zero is meaningless. **Exclude them.** If they were included, they'd dilute the averages and make every memory level look like it "recovered" (from 0 to 0).
         3. **Non-disrupted paths.** These absorb the traffic during the disruption. They're useful as context, but not needed for your claim.

         For each **affected OD pair** (one with at least one group-1 path), follow the **total share of the OD pair's demand on its group-1 paths** over the episodes. Take the total for the group, not path by path: if traffic moves from one used disrupted path to another, it's still "on disrupted paths", and the total handles that correctly.

         From that curve, compute the same two numbers as for plot 1:

         - **Recovery ratio:** group-1 share after restoration ÷ group-1 share before the disruption. For example, 0.5 means half of the previous use has returned; 0 means none.
         - **Adaptation time:** episodes after the disruption starts until the group-1 share falls below 10% of its pre-disruption level.
## RQ5 (LEARNING RATE)
FIRST PLOT
   1. **Claim**: Higher learning rate -> Higher final R-gap and faster convergence
   2. **Quantitative metric**: 
      1. Boxplot of final R-gap: The learning rates are the categories
      2. Convergence episode: Boxplot of last episode number
      SECOND PLOT
   1. **Claim**: Higher learning rate -> More spread over routes (lower learning rates have more time to discover the optimal route and concentrate there)
   2. **Quantitative metric**: 
      1. Nº effective routes. 
      MECHANISM
   1. **Claim**: Higher learning rates lead to an earlier commitment with one route, whereas lower learning rates updates are smaller and takes longer
   2. **Quantitative metric**:
      1. Commitment time: First episode at which an agent's highest route probability exceeds 0.9. Report median over agents per run. For all runs you can aggregate again, and take the median or mean... Agents that never reach 0.9 have no commitment time, so report their share separately 

## RQ6 (RISK AVERSION)
FIRST PLOT 
   1. It is an explanatory plot, that illustrates how the mechanism works, and it doesnt need a quantitative metric.
SECOND PLOT
   1. **Claim**: Risk-sensitive populations generally do not converge towards DUE.
   2. **Quantitative metric**:
      1. Percentage of runs that reached DUE for each type of population. But first I have to define what it means "reached DUE". It means that the mean over the window is below epsilon. Use the same criteria for RQ1, and other definitions of reached DUE.
      THIRD PLOT
   1. **Claim**: Drivers start taking paths with higher travel time, but with less travel time variability.
   2. **Quantitative metric**:
      1. Compute the KDE for routes and departure times (intervals of 15 min). Because the travel time distribution of a route may vary depending if we consider risk-sensitive or risk-insensitive drivers, compute the KDE independently for both scenarios (one KDE using only travel times from risk-averse and another from risk-insensitive), and check if it agrees. (optional) instead of considering times from the whole simulation run, consider times only from some window (e.g. last 50 episodes or so...)
      2. From KDE I compute the mean and std. deviation in order to describe each route for each interval group.
      3. Score each population by the routes they took. Make the average of $\mu$ and $\sigma$.
      4. Compute the metric with **both single-world descriptions**. If they agree, report one of them in the text and mention the other as a robustness check:

      > "Risk-averse drivers choose routes that are 7% slower and 35% less variable (route travel times characterised under risk-neutral conditions); the same direction holds when routes are characterised under risk-averse conditions (+5%, −31%)."

      Only if they **disagree** would you need the averaged version, and then the disagreement is itself worth discussing.

## RQ7 (WAITING-TIME AVERSION)
Exactly the same as RQ6, but instead of travel-time variability here they are taking into account time being stopped.

## RQ8 (NONLINEAR RESPONSE)
FIRST PLOT 
   1. It is an explanatory plot, that illustrates how the mechanism works, and it doesnt need a quantitative metric.

SECOND PLOT
   1. **Claim**: R-gaps are higher, for higher memory and tau threshold.
   2. **Quantitative metric**: Percentage of runs that reach DUE.

THIRD PLOT
   1. **Claim**: The higher the memory and the tau threshold, the less concentrated it is the probability distribution of the agents.
   2. **Quantitative metric**: Agent-level entropy-based measure (nº effective routes).

   3. **Claim**: Higher memory and higher tau threshold lead to less route-choice updates. The underlying mechanisms are that higher memory leads to smaller relative margins and that smaller updates, and that higher threshold leads to bigger tau threshold, and hence smaller updates.
      - **Higher τ:** the bar is higher, so the update rate drops (mechanism 1).
      - **Higher memory:** margins are smaller, so fewer exceed τ and the update rate drops (mechanism 2).
   4. **Quantitative metric**: Update rate metric averaged over all agents, and so we get one value per run.
   $$\text{update rate} = \frac{\text{agent-episodes where } |\text{relative margin}| > \tau}{\text{all agent-episodes}}$$


   Show it as a small **τ × memory grid** (a heatmap or a table, one cell per combination, median over seeds). If the update rate falls towards the corner of high τ and high memory, and the R-gap rises in the same corner, the chain is visible in two side-by-side panels.

   5. **Claim**: Higher memory leads to smaller relative margins
   6. **Quantitative metric**: Distribution of margins using KDE. Plot the KDE of the relative margins for each memory level, with vertical lines at the tau values. 
   With higher memory, the density is more concentrated near 0 (perceptions are smoothed so margins are smaller).
      The area of the density to the right of the tau line is exactly the update rate for that combination. 
      This single figure explains both mechanisms at once. Memory moves curve left, and tau moves the line right

