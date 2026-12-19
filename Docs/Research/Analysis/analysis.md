# Analysis
- Not only analyzed processed data (R-gap), also look at the raw data. Travel times, counts... Cuz, the R-gap is the result of doing a lot of processing and comupations, and on top of it it is not very intuitive, so we want to look as well at the raw data, to see how routes costs evolve over time, that at equilibrium the routes with more share have similar travel times, how many vehicles in the network over the minutes.
## Qualitative Analysis
### Scenario Validation
- **Considerations**:
  - Because first episodes are random routing, demand has to be able to not generate massive gridlock under that policy, otherwise those runs would crash.
  - The same demand produce very different congestion depending on how drivers choose routes (random routing, one-shot, final episode MARL...)

- **Question**: Evaluate cost-rank flipping: 
- **Approaches**:
  1. **Share vehicles in the shortest-path by departure interval for the last episode**: One line for low demand and one for high demand. Because I'm only considering the share of vehicles in the shortest path, I can compute a plot that covers all OD pairs (if I wanted to evaluate the evolution of all paths, then thats a different plot, that answers a different question, and it would have to be done for each OD pair).
      - **Interpretation**:
        | Low demand | High demand | Reading |
        |---|---|---|
        | High | Low | Congestion pushed drivers off the shortest path: **good sign of flipping** |
        | Low | Low | Mostly near-equal routes or imperfect learning: says little about flipping |
        | High | High | The shortest path stays the best: little flipping |

        So the **drop between the two lines** is the evidence

      - A high share doesnt prove there is no congestion. There could be congestion but even so the congested shortest-path be better than the alternatives.
      - Compare low demand and high demand shares, we should see a difference.

- **Question**: Learning process is not trivial (interesting demand and network scenario)
- **Approaches**:
  1. **Plot with the KDE of routes for one OD pair (and do it for all OD pairs)**:
       - **Conclusions**:
         - If no overlap, then no flipping, then bad scenario.
         - If wide distributions, good sign, non trivial learning process.
         - If overlap, then we cannot extract any conclusion. Because they may be correlated (e.g. positive correlated, one route taking higher values, imply the other ones taking higher values as well, and so despite seeing overlap, in the distributions, if we were to look in a more detailed way for each episode we would see no cost-rank flipping). 
       - **More information**: /home/miguel/6.Projects/Thesis/Docs/miscellaneous/Research/Analysis/helpers/kernel_density_estimation.md
       - **Improvements**:
         - It would be good to check the physical overlap of the routes. So we would end up having insights about overlap of travel times, and overlap of physical routes (by distance, not by common edges). It would be good that the routes dont overlap much. So what I could do, is that if two routes have very high overlap then drop one of the routes and sample another route:
             - high physical overlap -> high travel time distribution overlap (it works on this direction)
             - high physical overlap <- high travel time distribution overlap (it doesnt work on the other direction). Cuz two parallel routes no physical overlap but no tt overlap
         - We can not only draw the distribution, but also color the points that underlie those distributions by episode group. First, we group the episodes (intervals of 20 episodes...), and then we color by which episode group the point belongs to. I think they want to do this, to see if they are correlated.
         - We could also obtain a summary metric per plot. It will be in the quantitative analysis section. 

- **Question**: Gain insights about how congestion evolves over the 1 hour. 
- **Additional info**: Right now, departures are spread evenly over the hour. That does not directly imply the number of vehicles in the network has to stay constant all over the hour, cuz congestion propagates over time. The vehicle count stays constant cuz vehicles are leaving as fast as they enter. Queues do not grow over time and congestion does not propagate over time.
- **Approaches**:
    1. **Heatmap**: Heatmap with episodes on the x-axis, with interval groups on the y-axis and the value for the cells some of the following options:
       - nºvehicles in the network
       - mean speed
       - halting (stopped) vehicles.
    Interpretation: The nº vehicles/mean speed/halting should get worse over time interval, and improve over episodes.  

- **Question**: Gain insights about spatial congestion.
- **Approaches**:
    1. **Speed-ratio map by at a few moments, or averaged over some small intervals** 
       - Speed instead of link flows, cuz the reason why a link may have a low flow is not because not a lot of traffic, but rather the opposite, cuz is jammed. Maybe I could also explore using density instead of speed.
  
- **Question**: Gain insights about the path travel times, and basically show that at convergence they end up having the same cost.
- **Approaches**:
    1. **MariPaz paths plot per OD pair, per time interval group (15 min)**: 
       - Show how the cost of the paths evolve.
       - **Improvements**: 
         - A negative point of the Mari Paz plot, is that it is not saying anything about the flow/share. So, we will use the cost plot and a share plot. So, what should happen is that if the cost of a route increases, right after its share should decrease. I mean it is not extremely relevant cuz she only wants to show that equilibrium all used routes have equal cost, but I believe adding the share could also be relevant, cuz the other way we are losing some information, for example if one route only 2 drivers, and another 100 drivers, I could also gain the intuition, that the route with 100 drivers allows to allocate more drivers and still being attractive.
     - Use experienced travel times for the plot. Computing it from the avg link travel time maybe could work, but im not sure, and just for simplicity I do it the other way. Unused paths at a given moment should not appear in the cost panel.
### Thesis Miguel Angel RQs
- **Improvements**: 
  - The heatmap in RQ1 PLOT 2 it is not very interesting. They prefer to look at the **nºvehicles in the network, or the mean speed, or the halting (stopped) vehicles**. Intuition is that because all intervals improve its R-gap at the same time, the nº of vehicles is the same across the intervals. This heatmaps could be useful, to evaluate some intuitive that may happen, and it is that the number of vehicles in the network could decrease over the episodes, cuz the agents have learned and they behave better.
### Algorithm is working
- **Question**: Check learning algorithm is working
- **Approach**: 
  1. Mean travel time per episode: How much drivers actually gained in seconds.


## Quantitative Analysis
### Scenario Validation
- **Question**: Study if it is enough the introduced demand, and help calibrate how much demand to introduce.
- **Approaches**: 
  - Evaluate the congestion metric but using the final equilibria solution. Compare average travel time per OD and compute ratio with free flow. 

- **Question**: Learning process is not trivial (interesting demand and network scenario)
- **Approach**:
  - Summary metric that checks the overlap of the distributions in the KDE plot. And so then we can aggregate over OD pairs, and we would have a single summary for the simulation/seed, and then we could even aggregate for seeds. And we could understand if a good scenario or not. A good scenario would be one with wide distributions, and overlap. In order to check the overlap, we would care about the overlap of the fastest route with the other routes, we wanna confirm the fastest route it is not isolated. Several things:
      1. Fastest route: Route with the lowest median travel time. 
      2. Use hellinger distance. It works for continous probability distributions, the range of values is 0-1, and when its close to 0 (small distance) so it means the other route is competitive cuz is close to the fastest.
      3. We take the minimum over all pairwise distances. 
      4. We take the median over all OD pairs.
      5. Then we can show a boxplot in order to show over all seeds, and also the mean.

### Thesis Miguel Angel RQs
#### Rational agents
1. SECOND PLOT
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
      3. They prefer to visualize a heatmap with the nº vehicles in the network. The value instead of being the R-gap, it should be the nºvehicles in the network, or the mean speed, or the halting (stopped) vehicles.
## RQ3 - Memory level
1. THIRD PLOT
   1. **Claim**: Lower memory leads to agents that are more responsive to surprising observations. For example, a poor travel-time observation on the most likely route can substantially reduce its choice probability and shift probability towards other routes. The greater responsiveness to recent observations at lower memory levels therefore results in more frequent changes in route choice and greater variability in route flows. In contrast, with higher memory levels, agents tend to stabilise their route choices earlier.
   2. **Quantitative metric**:
      See https://chatgpt.com/c/6b21605d-531c-83ed-a916-08401215af82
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

## RQ6 and RQ7(RISK AVERSION and WAITING-TIME AVERSION)
SECOND PLOT
   1. **Claim**: Risk-sensitive populations generally do not converge towards DUE.
   2. **Quantitative metric**:
      1. Percentage of runs that reached DUE for each type of population. But first I have to define what it means "reached DUE". It means that the mean over the window is below epsilon. Use the same criteria for RQ1, and other definitions of reached DUE.
      THIRD PLOT
   3. **Claim**: Drivers start taking paths with higher travel time, but with less travel time variability.
   4. **Quantitative metric**:
      1. Compute the KDE for routes and departure times (intervals of 15 min). Because the travel time distribution of a route may vary depending if we consider risk-sensitive or risk-insensitive drivers, compute the KDE independently for both scenarios (one KDE using only travel times from risk-averse and another from risk-insensitive), and check if it agrees. (optional) instead of considering times from the whole simulation run, consider times only from some window (e.g. last 50 episodes or so...)
      2. From KDE I compute the mean and std. deviation in order to describe each route for each interval group.
      3. Score each population by the routes they took. Make the average of $\mu$ and $\sigma$.
      4. Compute the metric with **both single-world descriptions**. If they agree, report one of them in the text and mention the other as a robustness check:

      > "Risk-averse drivers choose routes that are 7% slower and 35% less variable (route travel times characterised under risk-neutral conditions); the same direction holds when routes are characterised under risk-averse conditions (+5%, −31%)."

      Only if they **disagree** would you need the averaged version, and then the disagreement is itself worth discussing.

