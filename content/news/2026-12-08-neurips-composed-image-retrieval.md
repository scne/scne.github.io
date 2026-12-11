---
title: "At NeurIPS 2026: do image retrieval benchmarks really need both image and text?"
date: 2026-12-08
summary: >-
  Our paper in the Evaluations and Datasets Track shows that many composed
  image retrieval queries can be solved with one modality alone.
---

Our paper "Do Composed Image Retrieval Benchmarks Require Multimodal
Composition?" is at NeurIPS 2026, in the Evaluations and Datasets Track.

In composed image retrieval the query is a reference image plus a short text
that says what to change, and the system has to find an image that satisfies
both. We asked how often a query really needs both inputs.

We tested four benchmarks with eleven embedding models. Between 32.2% and
83.6% of the queries can be solved from the text alone or from the image
alone. We removed those and asked human annotators to check the 4,741 queries
that were left. Only 1,689 turned out to be well formed. The others often had
an ambiguous edit or a target that did not match.

The validated set is called CIRCUS. It gives a different picture of how well
the models perform and of how much they rely on each modality. It also shows
that a high score on the original benchmarks can overstate the ability to
combine image and text.

The work was led by Matteo Attimonelli, with Alessandro De Bellis, Aryo
Pradipta Gema, Rohit Saxena, Monica Sekoyan, Wai-Chung Kwan, Alessandro
Suglia, Dietmar Jannach, Tommaso Di Noia and Pasquale Minervini.

[Read the preprint](https://doi.org/10.48550/arxiv.2605.14787).
