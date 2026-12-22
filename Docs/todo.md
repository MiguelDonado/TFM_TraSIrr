Now:
-  Write down learning rate and its meaning as a memory 

Future:
- Data processing when a lot of experiments (DuckDB, Arrow).
- Avoid generating agents with only one route
- API for R-gap.




 faltaria por incluir lo que comentamos el otro dia en la reunion, de la matriz de learning rates y lo que dijo manuel de la signifancia del r-gap en lugar de porcentajes
- implement janux in code
- The heatmap 2b 2c in rational study could also be pretty interesting, in case I were analyzing the waiting time aversion, and in particular, i could check that for higher waiting time aversion, less halting.
- Al drivers improve their mean travel time over time?. I mean i have checked for the aggregated mean travel times improves, but it could also be helpful to know if all drivers improve individually
- Old numbers in src/ comments, mainly in bush_mosteller.py, factory.py and config.py. Iván's branch changes those files, so I'd wait until it's merged. (this is related to the renaming of the research questions)
1. Databricks (managed MLFlow solution). With Databricks free edition is more than enough. Artifact storage would have to go on AWS S3 bucket. (very cheap 1-2€ month). Metadata DB goes in Databricks.
2. check the janux route generator from the polaco guys.
3. In order to generate more noise in the network, we could randomly disrupt the network (it resembles what happens in real life, there is incidents in the network, every day and randomly...). 
4. Maybe i could also do the variance when analyzing the paths
5. anotar lo de la reunion del otro dia, donde vimos lo de la matriz de los learning rate, y la diagonal...
Understand and inspect the networks and demands
Ver notas de la reunion de hoy, y lo que dijo mnauel era interesante, como hacian ellos el scenario validation
Ver tutorial Reminna, Remote Desktop solution
1.  Check OD pairs and its nº routes
2.  Shiny application (to explore experiments, I think thats a good option)
3.  Run simulations in job computer
4.  Agentic AI for hyperparameter tuning (automate that process)
5.  Apply the maths i learned to visualize things. Bayesian change point model para empezar esta bien
6.  Probar a la noche si funciona lo de acceder al servidor y al PC trabajo.
We have two kinds of experiment designs:
1. Detect if network works
2. Once we have the network, run the needed experiments to study the behavioral parameters...
3. write briefly in the analysis report appendix the relative l2 error
4. pull request ivan
5. Maybe a good approach to find the right demand size could be to just send all drivers random routing until teleports start appearing.
