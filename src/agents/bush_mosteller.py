"""
Bush-Mosteller reinforcement learning agent for day-to-day route choice.

Reference
---------
Wei, F., Ma, S., & Jia, N. (2014).
A Day-to-Day Route Choice Model Based on Reinforcement Learning.
Mathematical Problems in Engineering, 2014, 646548.
https://doi.org/10.1155/2014/646548

Notation
--------
β  (beta)   — learning rate: controls how fast the agent updates
               its route probabilities after each experience
γ  (gamma)  — memory level: exponential decay applied to past travel
               times (recent experiences matter more than older ones).
               Normally the same for every agent (config.memory_level);
               under config.heterogeneous_memory, BMPopulation
               samples a different γ per agent from a Beta distribution
               before construction
ET          — Expected Travel Time: what the agent expects the trip to
               take, computed as a γ-weighted average over all past
               travel times across all routes
PT_r        — Perceived Travel Time for route r: γ-weighted average
               of past travel times on route r specifically
σ_ET        — γ-weighted standard deviation of ALL past travel times
               (same population as ET, excludes today). Represents how
               variable the trip from A to B has been in general,
               regardless of route.
σ_r         — γ-weighted standard deviation of route r's travel times
               (same population/weights as PT_r, includes today).
               Reduces to 0 when a route has only 1 observation.
AC          — Aspiration Cost: ET risk-loaded by σ_ET and
               waiting-time-loaded by AWT. Equals ET exactly when
               reliability_sensitivity = waiting_time_sensitivity = 0.
PC_r        — Perceived Cost of route r: PT_r risk-loaded by
               σ_r and waiting-time-loaded by WT_r. Equals PT_r exactly
               when reliability_sensitivity = waiting_time_sensitivity = 0.
WT_r        — γ-weighted average of route r's waitingTime (SUMO's
               per-trip seconds spent stopped/crawling below 0.1 m/s),
               same population/weights as PT_r (includes today).
AWT         — γ-weighted average of ALL past waitingTime, all routes
               (same weights as ET, excludes today).
stimulus    — normalised signal in [-1, 1] measuring how much better
               or worse the chosen route was relative to AC.

Formulas
--------
ET  =  Σ_{j=1}^{T-1} γ^(T-1-j) · tt_j  /  Σ γ^(T-1-j)

         (excludes episode T — ET represents the expectation formed
          before departing, based only on past experience)

PT_r =  Σ_{j: route_j=r} γ^(T-j) · tt_j  /  Σ_{j: route_j=r} γ^(T-j)

         (includes episode T — PT is updated with today's observation
          before computing the stimulus)

Risk aversion (reliability_sensitivity, θ ≥ 0, per agent)
--------------------------------------------------------------------------
σ_ET² = Σ_{j=1}^{T-1} γ^(T-1-j) · (tt_j - ET)²  /  Σ γ^(T-1-j)
σ_r²  = Σ_{j: route_j=r} γ^(T-j) · (tt_j - PT_r)²  /  Σ_{j: route_j=r} γ^(T-j)

AC    = ET   + θ · σ_ET
PC_r  = PT_r + θ · σ_r

θ must load both AC and PC_r (not just PC_r). Loading both keeps the
comparison symmetric:
A route only looks risky relative to what the agent is used to overall.
θ=0 recovers the original ET/PT_r model exactly (PC_r=PT_r, AC=ET).

Waiting-time aversion (waiting_time_sensitivity, φ ≥ 0, per agent)
--------------------------------------------------------------------------
WT_r = Σ_{j: route_j=r} γ^(T-j) · wt_j  /  Σ_{j: route_j=r} γ^(T-j)
AWT  = Σ_{j=1}^{T-1} γ^(T-1-j) · wt_j  /  Σ γ^(T-1-j)

AC    = ET   + θ · σ_ET + φ · AWT
PC_r  = PT_r + θ · σ_r  + φ · WT_r

Same reasoning as θ: φ must load both AC and PC_r symmetrically.
φ is dimensionless — "extra perceived seconds of
cost per second the driver expects to spend waiting" on top of what
waiting already contributes to PT_r/ET (waitingTime is part of duration).
φ=0 recovers the θ-only model exactly

Nonlinear response (nonlinear_stimulus, bool; stimulus_tau, τ ∈ [0,1))
--------------------------------------------------------------------------
Humans don't react linearly to deviations from expectation: a route a few
seconds worse than expected goes unnoticed, one several minutes worse
triggers a strong reaction. The linear model above has no such dead zone
— every deviation, however tiny, drives a proportional probability
update. The nonlinear response fixes this by applying a dead-zone + quadratic-ramp
transform to each route's raw relative margin, BEFORE max/min
normalisation:

x_r = (AC - PC_r) / AC                    (relative margin, dimensionless)
g_r = sign(x_r) · ( max(0, |x_r| - τ) / (1 - τ + ε) )²

|x_r| <= τ  →  g_r = 0          margins within τ of AC are ignored entirely
|x_r| = 1   →  g_r = sign(x_r)  renormalised back to the full [-1, 1] range

stimulus = g_chosen / normalisation, where normalisation is max(g_r) (if
g_chosen >= 0) or |min(g_r)| (if g_chosen < 0) — i.e. the same max/min
normalisation as the linear model, just applied to the g-transformed
margins instead of the raw ones. τ is expressed as a fraction of AC (not
a fixed number of seconds) so the same threshold generalises across
networks with different typical trip lengths.

x_r uses AC/PC_r (not raw ET/PT_r) so the nonlinear response composes with
θ (risk aversion) and φ (waiting-time aversion), instead of silently
ignoring their contribution whenever either is nonzero.

nonlinear_stimulus=False (the default) recovers the linear model
exactly — note this is NOT the same as stimulus_tau=0, since g(x)=x² at
τ=0 is still not the identity function.

stimulus = (AC - PC_chosen) / normalisation
           > 0  →  chosen route was cheaper than expected  →  reinforce
           < 0  →  chosen route was more expensive         →  penalise

Warm-up conditions (both must be satisfied before learning begins)
------------------------------------------------------------------
1. episode > warm_up  (minimum number of episodes elapsed; self.warm_up,
   set at construction from config.warm_up = n_routes_per_OD × 3)
2. all routes visited at least once
   (prevents division by zero in the stimulus normalisation when
    some PT values are undefined)

Note: this is unrelated to the agent's post_warm_up flag (set by
Learner.__init__, see agents.base), which is about simulation time
(departure_time vs config.warm_up_time), not episode count — it marks
whether the agent departs after the SUMO network's initial traffic-loading
window, and is used by the stopping rule and logging to exclude warm-up
agents.

Agent lifecycle
---------------
BMAgent implements the Learner contract (agents.base). Common fields (id,
routes, n_routes, rng, departure_time, post_warm_up) are set by
Learner.__init__ via super(); everything else here is BM-specific.

  __init__        uniform probability vector p, empty history
  select_action   sample route index from p
  update          append (route, tt, wt) to history, then (if past warm-up)
                  recompute ET → PT → stimulus → update p
  internal_state  one row per route (ET, PT, σ, WT, PC, AC, stimulus, p) for
                  BM_results.parquet
  snapshot        full state for the single-agent debug trace
"""



import numpy as np

from .base import Learner


class BMAgent(Learner):     # "BMAgent is a learner: it inherits from it"
    """
    Bush-Mosteller reinforcement learning agent for route choice
    """
    def __init__(self, agent_id, routes, seed, warm_up, beta, gamma, epsilon, departure_time, post_warm_up, reliability_sensitivity, waiting_time_sensitivity, nonlinear_stimulus, stimulus_tau):

        ####################################
        # Common parameters to all learners
        ####################################
        # super() does NOT create a separate Learner object: there is only one
        # object, this BMAgent. It runs Learner.__init__ on this same self,
        # which writes self.id, self.routes, self.n_routes, self.rng... onto it.
        # That's why BM code (and inherited methods) can use self.id later.
        super().__init__(agent_id, routes, seed, departure_time, post_warm_up)

        ####################################
        # Specific BM parameters
        ####################################
        self.warm_up = warm_up
        self.beta = beta  # Learning rate
        self.gamma = gamma  # Memory decay
        self.epsilon = epsilon
        self.reliability_sensitivity = reliability_sensitivity  # theta (risk aversion)
        self.waiting_time_sensitivity = waiting_time_sensitivity  # phi (waiting-time aversion)
        self.nonlinear_stimulus = nonlinear_stimulus  # nonlinear response
        self.stimulus_tau = stimulus_tau  # tau (nonlinear response)

        # initial probabilities (uniform over routes, no preference in the beginning)
        self.p = np.ones(self.n_routes) / self.n_routes

        # Memory
        # List of tuples (route, reward, waiting_time). Ex: [(0, 12, 3), (2, 15, 0)]
        self.history = []

        # (vector) Stores perceived travel times of all routes at time t
        self.perceived_travel_times = np.zeros(self.n_routes)  # PT in BM paper notation

        # (scalar) Expected travel time
        self.expected_travel_time = 0  # ET in BM paper notation

        # Risk aversion: reliability-sensitive perceived cost / aspiration
        self.route_travel_time_std = np.zeros(self.n_routes)  # sigma_r
        self.travel_time_std = 0.0  # sigma_ET

        # Waiting-time aversion: waiting-time-sensitive perceived cost / aspiration
        self.perceived_waiting_times = np.zeros(self.n_routes)  # WT_r
        self.expected_waiting_time = 0.0  # AWT

        self.perceived_costs = np.zeros(self.n_routes)  # PC_r
        self.aspiration_cost = 0.0  # AC

        # Nonlinear response: relative margin x_r = (AC-PC_r)/AC, always computed; its
        # dead-zone transform g_r, only meaningful when nonlinear_stimulus=True
        # (stays zero-initialized otherwise). Both stored on self purely for
        # debug_trace visibility (see snapshot()) — _compute_stimulus doesn't
        # need to read them back.
        self.relative_margins = np.zeros(self.n_routes)  # x_r
        self.transformed_margins = np.zeros(self.n_routes)  # g_r

        # (scalar) Stimulus
        self.stimulus = 0     

    def select_action(self):
        """
        Action selection
        Example:
            self.n_routes = 2
            Then self.rng.choice returns 0 or 1, not 1 or 2.

            It means:
            “Select from the array [0, 1] with probabilities p = [0.5, 0.5]”
        """
        return self.rng.choice(self.n_routes, p=self.p)

    def _compute_expected_travel_time(self):
        """
        Does not take into account travel time on day t,
        because it represents the travel time we expected our trip to take
        during day t
        """
        # Old to new
        times = [tt for _, tt, _ in self.history[:-1]]

        # New to old
        weights = [self.gamma**i for i in range(len(times))]
        # Reverse list
        # Old to new (to make them match with times)
        weights = weights[::-1]

        self.expected_travel_time = float(np.average(times, weights=weights))

    def _compute_expected_waiting_time(self):
        """
        AWT: gamma-weighted average of all past waitingTime (same
        population/weights as ET, excludes today). Structural copy of
        _compute_expected_travel_time, averaging waiting_time instead of tt.
        """
        times = [wt for _, _, wt in self.history[:-1]]

        weights = [self.gamma**i for i in range(len(times))]
        weights = weights[::-1]

        self.expected_waiting_time = float(np.average(times, weights=weights))

    def _compute_travel_time_std(self):
        """
        sigma_ET: gamma-weighted standard deviation of all past travel
        times (same population/weights as ET, excludes today). Deviations
        are measured against self.expected_travel_time, which must already
        be computed (data dependency: the mean has to exist before spread
        around it can be measured).
        """
        times = [tt for _, tt, _ in self.history[:-1]]

        weights = [self.gamma**i for i in range(len(times))]
        weights = weights[::-1]

        mean = self.expected_travel_time
        variance = np.average([(tt - mean) ** 2 for tt in times], weights=weights)

        self.travel_time_std = float(np.sqrt(variance))

    def _compute_perceived_travel_times(self):
        # Arrays
        numerator = np.zeros(self.n_routes)
        denominator = np.zeros(self.n_routes)

        # Index (1-based) of each route's most recent occurrence. Weights are
        # anchored per-route to this instead of to T: with a low gamma
        # (e.g. memory_level=0.01), a route not chosen in ~150+ episodes has
        # gamma**(T-j) underflow to 0.0 for every one of its entries when
        # anchored to T, turning numerator/denominator into 0/0 = NaN.
        # Anchoring to the route's own last visit keeps its top weight at
        # gamma**0 = 1, so denominator is never zero. Numerator and
        # denominator are both scaled by the same constant relative to the
        # T-anchored formula, so the resulting ratio is unchanged.
        last_seen = {}
        for j, (r, _, _) in enumerate(self.history, 1):
            last_seen[r] = j

        # Compute numerator and denominators formula PT
        for j, (r, tt, _) in enumerate(self.history, 1):
            weight = self.gamma ** (last_seen[r] - j)

            numerator[r] += weight * tt
            denominator[r] += weight

        # Compute PT all routes
        self.perceived_travel_times = numerator / denominator

    def _compute_perceived_waiting_times(self):
        """
        WT_r: gamma-weighted average of route r's waitingTime (same
        population/weights as PT_r, includes today). Structural copy of
        _compute_perceived_travel_times, accumulating waiting_time instead
        of tt.
        """
        numerator = np.zeros(self.n_routes)
        denominator = np.zeros(self.n_routes)

        last_seen = {}
        for j, (r, _, _) in enumerate(self.history, 1):
            last_seen[r] = j

        for j, (r, _, wt) in enumerate(self.history, 1):
            weight = self.gamma ** (last_seen[r] - j)

            numerator[r] += weight * wt
            denominator[r] += weight

        self.perceived_waiting_times = numerator / denominator

    def _compute_route_travel_time_std(self):
        """
        sigma_r: gamma-weighted standard deviation of route r's travel
        times (same population/weights as PT_r, includes today). Deviations
        are measured against self.perceived_travel_times, which must
        already be computed. Reduces to 0 when a route has only 1
        observation.
        """
        last_seen = {}
        for j, (r, _, _) in enumerate(self.history, 1):
            last_seen[r] = j

        numerator = np.zeros(self.n_routes)
        denominator = np.zeros(self.n_routes)

        for j, (r, tt, _) in enumerate(self.history, 1):
            weight = self.gamma ** (last_seen[r] - j)
            numerator[r] += weight * (tt - self.perceived_travel_times[r]) ** 2
            denominator[r] += weight

        self.route_travel_time_std = np.sqrt(numerator / denominator)

    def _compute_perceived_costs(self):
        """
        PC_r = PT_r + theta*sigma_r + phi*WT_r  (risk/waiting-adjusted perceived route cost)
        AC   = ET   + theta*sigma_ET + phi*AWT  (risk/waiting-adjusted aspiration)

        theta = reliability_sensitivity = 0 and phi = waiting_time_sensitivity = 0
        recovers PC_r = PT_r, AC = ET exactly.
        """
        self.perceived_costs = (
            self.perceived_travel_times
            + self.reliability_sensitivity * self.route_travel_time_std
            + self.waiting_time_sensitivity * self.perceived_waiting_times
        )
        self.aspiration_cost = (
            self.expected_travel_time
            + self.reliability_sensitivity * self.travel_time_std
            + self.waiting_time_sensitivity * self.expected_waiting_time
        )

    def _compute_stimulus(self, chosen):
        """
        stimulus = margin_chosen / normalisation, where normalisation is:
        diff >= 0:  max(margins) over all routes  (biggest possible benefit)
        diff <  0:  |min(margins)| over all routes (biggest possible loss)

        Normalising by the best/worst achievable deviation — not by AC itself —
        keeps stimulus in [-1, 1] and scales the signal relative to the full
        spread of route qualities on that episode.

        margins are the raw AC - PC_r deviations, UNLESS nonlinear_stimulus
        is on, in which case each route's relative margin
        (AC - PC_r) / AC is first passed through the dead-zone transform
        _apply_stimulus_threshold before max/min normalisation. See module
        docstring for the full formula of the nonlinear response.

        self.relative_margins (x_r) and self.transformed_margins (g_r) are
        stored as a side effect purely for debug_trace visibility (see
        snapshot()) — x_r is always recomputed here; g_r only when
        nonlinear_stimulus is on, otherwise it's left at its zero-initialized
        placeholder from __init__ (not a meaningful "off" value, just unused).
        """

        aspiration_cost = self.aspiration_cost
        perceived_costs = self.perceived_costs

        self.relative_margins = (aspiration_cost - perceived_costs) / aspiration_cost

        if self.nonlinear_stimulus:
            self.transformed_margins = self._apply_stimulus_threshold(self.relative_margins)
            margins = self.transformed_margins
        else:
            margins = aspiration_cost - perceived_costs

        diff = margins[chosen]

        if diff >= 0:
            biggest_benefit = max(margins) + self.epsilon
            stimulus = diff / biggest_benefit
        else:
            biggest_loss = abs(min(margins)) + self.epsilon
            stimulus = diff / biggest_loss

        # Make sure stimulus is between [-1,1]
        tol = 1e-4
        if not (-1 - tol <= stimulus <= 1 + tol):
            raise ValueError("Stimulus must be between -1 and 1.")

        return stimulus

    def _apply_stimulus_threshold(self, x):
        """
        Nonlinear response: dead-zone + quadratic-ramp transform,
        applied elementwise to each route's relative margin x_r before
        max/min normalisation (see module docstring).

        g(x) = sign(x) · ( max(0, |x| - tau) / (1 - tau + epsilon) )^2

        |x| <= tau  →  g(x) = 0          margins within tau are ignored entirely
        |x| = 1     →  g(x) = sign(x)    renormalised back to the full [-1, 1] range
        Quadratic ramp in between: weak sensitivity just above tau, strong
        sensitivity to severe deviations.
        """
        tau = self.stimulus_tau
        magnitude = np.maximum(0.0, np.abs(x) - tau) / (1 - tau + self.epsilon)
        return np.sign(x) * magnitude**2

    def _update_probabilities(self, chosen, stimulus):
        # Copy so a failed validation below never leaves self.p corrupted
        p = self.p.copy()

        # Good route
        if stimulus >= 0:
            p = self._reinforce_chosen(p, chosen, stimulus)
        # Bad route
        else:
            p = self._penalise_chosen(p, chosen, stimulus)

        # If the sum is close to 1, renormalize to remove tiny numerical error.
        s = np.sum(p)

        if np.isclose(s, 1.0, atol=1e-2) or self.n_routes == 1:
            p = p / s
        else:
            raise ValueError(f"Probabilities must sum to 1, got {s}")

        # Normalize
        self.p = p 

    def _reinforce_chosen(self, p, chosen, stimulus):
        """
        p_chosen ← p_chosen + (1 - p_chosen) · β · stimulus
        p_k      ← p_k     - p_k             · β · stimulus   for k ≠ chosen

        (1 - p_chosen) keeps p_chosen bounded below 1; the p_k factor keeps
        unchosen routes bounded above 0. Called only when stimulus >= 0.
        """
        # Update chosen route
        p[chosen] += (1 - p[chosen]) * self.beta * stimulus
        # Adjust other routes
        for k in range(self.n_routes):
            if k != chosen:
                p[k] -= p[k] * self.beta * stimulus
        return p

    def _penalise_chosen(self, p, chosen, stimulus):
        # the division cannot happen many times in a row, because it it happens once, 
        # then it means it is penalised, and other small probabilities are gonna grow, 
        # while dominant less dominant, so in the next iteration if penalised again, 
        # we are not gonna have tiny numerical values
        """
        p_chosen ← p_chosen + p_chosen · β · stimulus                         (stimulus < 0)
        p_k      ← (p_k - p_k · p_chosen · β · stimulus) / (1 - p_chosen)    for k ≠ chosen

        p_chosen factor keeps p_chosen bounded above 0. Division by (1 - p_chosen)
        renormalises the remaining mass to preserve sum(p) = 1. Called only when stimulus < 0.
        """
        old_chosen = p[chosen]

        # chosen update (Eq. 2)
        p[chosen] = old_chosen + old_chosen * self.beta * stimulus

        # Exceptional case in which old_chosen is (near-)saturated: the other
        # routes collectively held less than 0.1% of the mass, so their
        # individual values are noise, not signal — redistribute the freed
        # mass equally instead of proportionally scaling near-zero values
        # that can produce numerical instability because of dividing by
        # very small number (1-old_chosen)
        if old_chosen >= 0.999:
            diff = 1 - p[chosen]
            for k in range(self.n_routes):
                if k != chosen:
                    p[k] = diff / (self.n_routes - 1)
            return p

        # Scale remaining probabilities to preserve unity (orrected version Eq. 9)
        scale = (1 - old_chosen - old_chosen * self.beta * stimulus) / (1 - old_chosen)

        for k in range(self.n_routes):
            if k != chosen:
                # Excepcional case in which some route has 0 probbaility, so that it can be recovered
                if p[k] == 0:
                    p[k] = (p[k] + self.epsilon) * scale
                else:
                    p[k] = p[k] * scale
        return p

    def _update_history(self, chosen, reward, waiting_time):
        info = (chosen, reward, waiting_time)
        self.history.append(info)

    def internal_state(self, episode):
        rows = []
        memory_level = self.gamma
        for route_id in range(self.n_routes):
            rows.append(
                {
                    "episode": episode,
                    "agent_id": self.id,
                    "memory_level": memory_level,
                    "ET": self.expected_travel_time,
                    "sigma_ET": self.travel_time_std,
                    "AWT": self.expected_waiting_time,
                    "AC": self.aspiration_cost,
                    "stimulus": self.stimulus,
                    "route_id": route_id,
                    "PT": float(self.perceived_travel_times[route_id]),
                    "sigma_r": float(self.route_travel_time_std[route_id]),
                    "WT": float(self.perceived_waiting_times[route_id]),
                    "PC": float(self.perceived_costs[route_id]),
                    "p": float(self.p[route_id]),
                }
            )
        return rows

    def snapshot(self):
        """
        Full internal state as JSON-serializable primitives (numpy arrays →
        lists, numpy scalars → float/int). Used for debug traces of a single
        agent across episodes — see run_training.DEBUG_AGENT_ID — dumped
        as JSON so it can be browsed as a folding tree in VS Code, the same
        way the debugger's Locals/Watch panel shows nested variables.
        """
        return {
            # Runs Learner.snapshot on this same self → {"id": self.id}, unpacked
            # here as the first key; BM adds its own fields below
            **super().snapshot(),
            "history": [[int(route), float(tt), float(wt)] for route, tt, wt in self.history],
            "p": self.p.tolist(),
            "expected_travel_time": float(self.expected_travel_time),
            "perceived_travel_times": self.perceived_travel_times.tolist(),
            "travel_time_std": float(self.travel_time_std),
            "route_travel_time_std": self.route_travel_time_std.tolist(),
            "expected_waiting_time": float(self.expected_waiting_time),
            "perceived_waiting_times": self.perceived_waiting_times.tolist(),
            "aspiration_cost": float(self.aspiration_cost),
            "perceived_costs": self.perceived_costs.tolist(),
            "relative_margins": self.relative_margins.tolist(),
            "transformed_margins": self.transformed_margins.tolist(),
            "stimulus": float(self.stimulus),
            "chosen": int(self.history[-1][0]),
            "chosen_tt": int(self.history[-1][1])
        }

    def update(self, chosen, reward, waiting_time, episode):
        self._update_history(chosen, reward, waiting_time)

        # Before learning starts, two conditions must be satisfied:
        # 1. A minimum number of episodes must have elapsed
        # 2. The agent must have visited all routes at least once
        # The following conditional checks it:
        if (
            episode > self.warm_up
            and len({route for route, _, _ in self.history}) == self.n_routes
        ):
            self._compute_expected_travel_time()
            self._compute_perceived_travel_times()
            self._compute_travel_time_std()
            self._compute_route_travel_time_std()
            self._compute_expected_waiting_time()
            self._compute_perceived_waiting_times()
            self._compute_perceived_costs()

            self.stimulus = self._compute_stimulus(chosen)

            self._update_probabilities(chosen, self.stimulus)
