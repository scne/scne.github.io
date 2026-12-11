---
title: Elliot, five years on
date: 2026-12-11
summary: >-
  What our evaluation framework does, what we have built on it since SIGIR
  2021, and where to find it.
---

Elliot was presented at SIGIR in July 2021. We built it because comparing
recommendation models fairly had become hard. Every paper chose its own data
split, its own tuning and its own metrics, so two results were rarely
comparable. In Elliot a single configuration file describes the whole
experiment, and the framework runs it from the raw data to the final tables.

## What it does

The [SIGIR paper](https://doi.org/10.1145/3404835.3463245) describes three
stages.

- **Data.** Elliot loads, filters and splits the dataset. It offers 13
  splitting methods and 8 filtering approaches, from a simple temporal split
  to nested k-fold cross-validation.
- **Models.** It tunes and trains about 50 recommendation algorithms with several
  hyperparameter optimisation strategies, and keeps the best configuration of
  each one.
- **Evaluation.** It computes 36 metrics that cover accuracy, beyond-accuracy
  quality, bias and fairness, and it checks the differences between models
  with the Wilcoxon and paired t-tests.

Since everything sits in the configuration file, sharing that file is enough
for someone else to run the same experiment again.

## What we built on it

- [V-Elliot](https://doi.org/10.1145/3460231.3478881), shown at RecSys 2021,
  extends it to visual recommenders, the models that also look at product
  images.
- In 2023 we brought in graph collaborative filtering, with
  [six graph-based models](https://doi.org/10.1145/3563359.3597411) written on
  PyTorch Geometric, a Docker image and a video tutorial. Our RecSys 2023
  reproducibility study,
  [Challenging the Myth of Graph Collaborative Filtering](https://doi.org/10.1145/3604915.3609489),
  runs on Elliot as well.
- Together with Ducho we used it for
  [large-scale benchmarks of multimodal recommenders](https://doi.org/10.1016/j.eswa.2025.130813).

## Where to find it

OpenAlex counts more than 220 papers that cite the original article. The code
is open on [GitHub](https://github.com/sisinflab/elliot) and the documentation
is on [Read the Docs](https://elliot.readthedocs.io/en/latest/). It runs on
Linux, Windows and macOS.
