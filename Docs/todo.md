- Ask Mari Paz about the Luxemburgo demand generation. It seems they prefer to generate demand from demographic plus model and then validate with small sample real fcd, than to directly extrapolate from fcd.
- Seguir debug una ejecucion
Future:
- Data processing when a lot of experiments (DuckDB, Arrow). 
- - run_analysis.py: write runs to the parquet one by one instead of joining them all in memory with pandas (do it before running the 15 seeds).
- API for R-gap.

preguntar ivan como hizo lo del migration plan
 faltaria por incluir lo que comentamos el otro dia en la reunion, de la matriz de learning rates y lo que dijo manuel de la signifancia del r-gap en lugar de porcentajes

- The heatmap 2b 2c in rational study could also be pretty interesting, in case I were analyzing the waiting time aversion, and in particular, i could check that for higher waiting time aversion, less halting.
1. Databricks (managed MLFlow solution). With Databricks free edition is more than enough. Artifact storage would have to go on AWS S3 bucket. (very cheap 1-2€ month). Metadata DB goes in Databricks.
2. In order to generate more noise in the network, we could randomly disrupt the network (it resembles what happens in real life, there is incidents in the network, every day and randomly...). 
3.  Shiny application (to explore experiments, I think thats a good option)
4.  Agentic AI for hyperparameter tuning (automate that process)
5.  Apply the maths i learned to visualize things. Bayesian change point model para empezar esta bien
6.  Be able to better follow agents learning, one by one if we want
We have two kinds of experiment designs:
1. Detect if network works
2. Once we have the network, run the needed experiments to study the behavioral parameters...
3. write briefly in the analysis report appendix the relative l2 error
4. Maybe a good approach to find the right demand size could be to just send all drivers random routing until teleports start appearing.
