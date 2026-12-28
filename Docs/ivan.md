1. **Where should we save the algorithm-specific data?** Right now we save in three places:
   - `save_environment_files()`: static data, once before training.
   - `Record`: daily data. It doesn't know which algorithm is used.
   - `_save_bm_outputs()`: data that only exists in BM (convergence metric and debug trace).
     It is in `run_training.py`, so with the RNN we would need another function there.

   Should `Population` have a `save()` method that saves its algorithm-specific data, or
   should the population not write any files? Maybe it is better the first option, because everything
   about BM would be in one place. pandas could be imported inside the method, so the golden
   test would still only need numpy.

2. **Remove `run_single_episode_BM()`?** Only `plot_warm_up.py` uses it, and we could replace it
   with the normal training, using a single day:
   - Add a `max_days` argument to `orchestrate_training()` (default `config.max_episodes`).
   - In `plot_warm_up.py`, call it with `max_days=1` and `due=False`.
   - Choose `DEBUG_AGENT_ID` from the number of agents simulated, not from `config.n_agents`.
     `plot_warm_up.py` tries several demands, so with `n_agents: 2000` in the config it would look
     for `agent_1010` in a simulation with only 1000 agents, and crash.

3. Why it is used the day in the population.decide(). Maybe because of the warm up of the agents (RNN). First days explore more and later days less?
4. Pending to finish the config thing
5. No toda la implementacion esta terminada, solo parte. Por ejemplo sigue habiendo sitios que importan config como sumosimulator.py, en lugar de ser solo inicializado en main y pasado como argument downstream.