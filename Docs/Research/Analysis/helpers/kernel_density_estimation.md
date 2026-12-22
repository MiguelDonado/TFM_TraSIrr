I asked: 
Question it answers:
3. How to know if the network is good and interesting for evaluating the algorithm
The 3 questions are some what related, basically they want to get more insight about how congestion evolves during the simulation, and that would help to address any question.

I also remember that while writing the thesis, i had doubts about i would like to see the variability for this path... Because the network should be such, that the decisions of drivers highly influenced the travel times on the paths, otherwise it is trivial and not interesting for getting the cost-rank flipping. But it was not easy, cuz the travel time of a route depends on the time at which you take that route. 

Claude:
## Question 3 → do drivers' choices actually change travel times?

You put it well: the network is interesting only if **route travel times depend on how many drivers choose each route**. Otherwise the best route is fixed, rankings never flip, and learning is trivial.

**The difficulty you hit** was that travel time depends on departure time. Your data already separates that out: you have cost and flow **per route, per departure interval, per episode**.

**The opportunity:** during learning, route flows vary from episode to episode as agents explore and adapt. That's a natural experiment. For each route and departure interval, plot travel time against flow across episodes and fit the slope:

- **Clear positive slope:** more drivers on the route make it slower. The route is congestion-sensitive, so drivers' decisions matter.
- **Slope ≈ 0:** travel time doesn't react to choices. That part of the network is uninteresting for routing.

Summarise it as **the share of demand on congestion-sensitive routes**, per demand level:

> "At moderate demand, 78% of trips have a route choice whose travel times respond significantly to route flow."

That's a direct, quantitative answer to "is the network interesting?", and it also checks question 1: at too low a demand, almost no route is sensitive.

## Where density estimation fits: will route rankings flip?

For an OD pair and departure interval, take the travel times of each alternative route (across vehicles and episodes) and estimate their **densities** (KDE):

```
       route A    route B                route A          route B
        ╱╲  ╱╲                             ╱╲               ╱╲
       ╱  ╳  ╲                            ╱  ╲             ╱  ╲
  ────╱──╱ ╲──╲────                  ────╱────╲───────────╱────╲───
     overlapping: ranks flip             separated: A always wins
```

- **Overlapping densities:** sometimes A is faster, sometimes B. Ranks flip, and drivers face a real decision.
- **Separated densities:** one route always wins. There's no real choice.

## How they fit together for your advisors

1. **Flow-time slope per route:** whether drivers' decisions shape travel times (question 3).
2. **Travel-time densities and their overlap:** whether drivers face genuine choices with possible rank flips (question 3, and your earlier doubt).

## Where you're right

- **Bad even when empty** → a narrow peak at a high travel time. ✔
- **Good when empty, bad when crowded** → a wide distribution, because early drivers get good times and later ones bad. ✔
- **A good, popular route that stays narrow** → many vehicles, yet travel times stay good. Its travel time isn't sensitive to flow. ✔ This holds as long as its flow really varied, which leads to gap 1.

## Making it quantitative

**Unit of analysis:** OD pair × departure interval. Overlay the travel-time densities of all alternative routes in one panel per OD pair. This keeps the departure-time issue under control.

1. **Variability per route:** the coefficient of variation (standard deviation / mean) or the interquartile range of travel times. "Route travel times vary by 25% around their mean."
