- **Question**: Learning process is not trivial (interesting demand and network scenario)
- **Approaches**:
  1. **Plot with the KDE of routes for one OD pair (and do it for all OD pairs)**:
    - Interpretation: If the estimated travel time distributions of the routes have wide distributions, that would be indicative of a good network, and that the learning process is not trivial.
    - A small gotcha, is that distribution of routes overlapping does not guarantee rank-cost flipping. 
    Example:
    

- **Question**: We wanna inspect if the scenario is leading to cost-rank flipping: 
  (We want rank of routes to change, so that for example very low memory does not work, cuz drivers react more strongly, and hence they react more synchronized)
- **Approaches**:
  1. **Share vehicles in the shortest-path by departure interval**: One line for low demand and one for high demand. 
      - Interpretation:
        | Low demand | High demand | Reading |
        |---|---|---|
        | High | Low | Congestion pushed drivers off the shortest path: **good sign of flipping** |
        | Low | Low | Mostly near-equal routes or imperfect learning: says little about flipping |
        | High | High | The shortest path stays the best: little flipping |

        So the **drop between the two lines** is the evidence

      - A high share doesnt prove there is no congestion. There could be congestion but even so the congested shortest-path be better than the alternatives.
      - Compare low demand and high demand shares, we should see a difference.

