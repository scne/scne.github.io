---
title: A survey on data processing for offline evaluation
date: 2026-09-18
summary: >-
  Our new survey looks at what happens to the data before a recommender is
  trained and evaluated.
---

Our new survey, "Data Processing for Offline Evaluation in Recommender
Systems", is on arXiv.

Papers on recommender systems describe models in detail and say much less
about what happens to the data before training. We follow the whole pipeline:
choosing the dataset, representing the interactions, extracting multimodal
features, and splitting into training, validation and test sets. The survey
covers collaborative, sequential, graph-based and LLM-based recommenders, and
proposes a common taxonomy for these steps.

Two things stand out. The field relies on a small set of dataset
transformations, above all filtering out users and items with few
interactions. And the way side information is prepared and the way splits are
described change a lot from paper to paper.

The work is with Alberto Carlo Maria Mancino, Angela Di Fazio, Danilo Danese,
Matteo Attimonelli, Daniele Malitesta, Antonio Ferrara and Tommaso Di Noia.

[Read the preprint](https://doi.org/10.48550/arxiv.2609.31696).
