---
title: Elliot, five years on
date: 2026-12-11
summary: >-
  What happened to our evaluation framework since SIGIR 2021, and where it is
  used today.
---

Elliot was presented at SIGIR in July 2021. The idea was simple: one
configuration file drives a whole recommendation experiment, from loading,
filtering and splitting the data to hyperparameter search, training and
evaluation with accuracy, beyond-accuracy, bias and fairness metrics.

Five years later it keeps coming back in our work. It is the base of
[V-Elliot](https://doi.org/10.1145/3460231.3478881) for visual recommenders, of
our [reproducibility study on graph collaborative filtering](https://doi.org/10.1145/3604915.3609489)
and of the [large-scale multimodal benchmarks](https://doi.org/10.1016/j.eswa.2025.130813)
we ran together with Ducho. OpenAlex counts more than 220 papers that cite the
[original article](https://doi.org/10.1145/3404835.3463245).

The code is open on [GitHub](https://github.com/sisinflab/elliot), with the
documentation on [Read the Docs](https://elliot.readthedocs.io/en/latest/).
