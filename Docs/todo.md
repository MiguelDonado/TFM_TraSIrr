- Mention duaIterate uses a different route set than BM (in the number of routes and also in the routes themselves). The humber of routes can be fixed if duaIterate is called providing for the --max-alternatives argument the same number than in BM.
- Video explicando metricas yt  
- Make sure duaIterate is called using as max the same nº routes than BM.
- Write down learning rate and its meaning as a memory 
- By default it teleports vehicles stuck for 300 s, and vehicles that can't enter a full edge wait outside the network (waiting)
- It is not trivial to achieve that traffic propagates over time. Remember the Mari Paz plots, by intervals, in which the time cost of the paths, for the last episodes, is equal for first 0-15 min interval, than for last 45-60 min interval.
- Decirle a Ivan grayscale plots.
- maybe the scenario validation do it such that we can compare over networks
- Usuario ordenador universidad 
- Also when concatenating the parquets in run_Analysis it may give problems if too many experiments.
- Go over things that i had written down for today meeting.
- Aplicar los conceptos matematicas que vi en el master
- Average over 1-minute windows: a 5-second spike is not congestion, a minute with a high average is. relevant explanation for the average
- The heatmap 2b 2c in rational study could also be pretty interesting, in case I were analyzing the waiting time aversion, and in particular, i could check that for higher waiting time aversion, less halting.
- Al drivers improve their mean travel time over time?. I mean i have checked for the aggregated mean travel times improves, but it could also be helpful to know if all drivers improve individually
- Old numbers in src/ comments, mainly in bush_mosteller.py, factory.py and config.py. Iván's branch changes those files, so I'd wait until it's merged. (this is related to the renaming of the research questions)
1. Databricks (managed MLFlow solution). With Databricks free edition is more than enough. Artifact storage would have to go on AWS S3 bucket. (very cheap 1-2€ month). Metadata DB goes in Databricks.
2. API for R-gap.
3. check the janux route generator from the polaco guys.
4. In order to generate more noise in the network, we could randomly disrupt the network (it resembles what happens in real life, there is incidents in the network, every day and randomly...). 

5.  Check OD pairs and its nº routes
6.  Shiny application (to explore experiments, I think thats a good option)
7.  Run simulations in job computer
8.  Agentic AI for hyperparameter tuning (automate that process)

### Apply maths master
Find some use case for:
1. Clustering
2. Bayesian (change-point model)
3. Dimensionality reduction (PCA, MDS): For driver segmentation identify group of drivers with similar behaviors