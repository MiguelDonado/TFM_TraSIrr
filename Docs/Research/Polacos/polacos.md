## Polacos
### Goal
Basicamente quieren investigar los efectos de introducir AVs en la network, en particular su incidencia sobre los normal drivers. Con la idea de minimizar la probabilidad de efectos negativos y maximizar la probabilidad de efectos positivos quieren investigar cuales son los mejores algoritmos de routing para los AVs, y que rewards/strategies utilizar (malicious, selfish, altruist).  
### Findings
1. AVs may form exclusive clubs that take joint decisions in order to beenfit themselves. This clubs will be limited to upper classes only.
2. The AVs can crete chaos in the network to convince most drivers to join CAV fleet. CAVs can predict the chaos, but the normal drivers not
3. AVs can collaborate to trick adaptive traffic lights, and make humans wait longer.
### Resources
1. https://github.com/COeXISTENCE-PROJECT/URB (Benchmarking Routing Algorithms)
2. https://coexistence-project.github.io/RouteRL/ (framework study mix traffic drivers and AV, basically people that doesnt take decisions, but instead they just follow what an algorithm says to them, it doesnt have why to be AV, it could be following Google maps...)
3. https://github.com/COeXISTENCE-PROJECT/JanuX/tree/main (route generator)
4. https://www.rafalkucharskilab.pl/research/coexistence (official Web page of their project)
### Similarities
**Tienen muchos aspectos en comun a lo que nosotros estamos haciendo, pero en lugar de poner el foco en intentar mejorar el modelo que representa a los normal drivers, estan poniendo el foco en el algoritmo de routing que va a tomar decisiones para los AV.** Cuando hablan de AV, basicamente se refieren a un vehiculo en el que las decisiones no las toma un humano sino las maquinas. Pero, tambien utilizan SUMO, Traffic Assignment, MARL, y un poco Bounded Rationality.
### Others
- Interesting paragraph they said: This problem is amplified by the fact that we cannot rely entirely on simulated training, as there are no accurate models of human routing behavior. To model humans they are using the logit, or gawron...
- Relevant things: The PettingZoo AEC API compatibility, the TorchRL compatibility, the JANUX tool. They use TraCi, cuz they are using external information. And not all drivers decide automatically at the beginning of the episode their route, but they do it sequentially. 
