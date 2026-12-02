Here's the approach from start to finish, kept simple.

## The idea in one sentence

For each time interval, find **the episode at which it improves**, then check that these episodes are **close together** and **don't increase for later intervals**.

## Step 1: describe each interval's curve with three pieces

Each interval's R-gap over the episodes looks roughly like this:

```
R-gap
  │ ‾‾‾‾‾‾‾‾╲
  │          ╲
  │           ╲________
  └──────────────────────── episode
          cp₁    cp₂
```

The model fits three straight pieces:

1. **Flat:** before learning has an effect.
2. **Decline:** the interval improves.
3. **Flat (or a gentle slope):** after convergence. A small slope is allowed, so a slight rebound or continued drift doesn't distort the fit.

The two points where the pieces meet are the **change points**:
- **cp₁:** the episode the improvement starts;
- **cp₂:** the episode it ends.

The **"improvement episode"** of an interval is the middle of its decline: $\tau = (cp_1 + cp_2)/2$. One number says when that interval improves.

If the drop is sudden, cp₁ and cp₂ simply end up next to each other, so the same model works for sudden and gradual drops.

## Step 2: the Bayesian part gives a range, not a single number

The model doesn't return one value for τ. It returns **thousands of plausible values** (draws), consistent with the data:

- Draws packed tightly around 31: the interval clearly improves around episode 31.
- Draws spread widely: the timing is uncertain.

You summarise each one as, for example, "τ = 31 (95% credible interval 29–33)".

## Step 3: do it for every interval and put them side by side

Fit the model for each interval (or each group of intervals). Plot τ against the interval, with its credible interval:

```
τ (episode)                         τ (episode)
  │                                   │                    •
  │  • • • • • • • • • •              │              •  •
  │                                   │        •  •
  │                                   │  •  •
  └──────────────────── interval      └──────────────────── interval
   ✔ flat: all at the same time        ✘ diagonal: later ones take longer
```

## Step 4: turn the picture into two numbers

Take one draw of τ from every interval. You now have one possible τ value per interval. Compute two things:

- **Range:** latest τ minus earliest τ. How far apart the intervals improve.
- **Slope:** τ against interval index. How many episodes later each successive interval improves.

Repeat with the next draw, then the next, and so on for all draws. That gives a distribution for the range and one for the slope, each with its own credible interval.

## Step 5: read off the two claims

| Claim | Number | Supported if |
|---|---|---|
| All intervals improve at roughly the same time | **Range** of τ | Small (e.g. a few episodes) |
| No diagonal: later intervals don't take longer | **Slope** of τ vs interval | Credible interval includes 0 and stays close to it |

Example result:

> "All intervals improve within 2 episodes of each other (95% CI 1–4), and there is no trend over the day: slope 0.05 episodes per interval (95% CI −0.2 to 0.3)."

Do this per seed and regime, and report how consistently it holds across all 10 seeds.