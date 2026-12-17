- Mention duaIterate uses a different route set than BM (in the number of routes and also in the routes themselves). The humber of routes can be fixed if duaIterate is called providing for the --max-alternatives argument the same number than in BM.







- Al drivers improve their mean travel time over time?. I mean i have checked for the aggregated mean travel times improves, but it could also be helpful to know if all drivers improve individually
- Old numbers in src/ comments, mainly in bush_mosteller.py, factory.py and config.py. Iván's branch changes those files, so I'd wait until it's merged. (this is related to the renaming of the research questions)
- Pasar a latex las metricas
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