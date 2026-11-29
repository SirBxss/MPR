# Replay exposure before repeated calibration-budget tuning

The comparison asks whether one-state AR needs fewer labelled calibration
outings than intact-sequence empirical resampling to choose a steering-rate
weight with comparable planner loss. The original budget pilot's selectors
all chose the same feasible frontier, so it supplied no estimate of a data
advantage. The bounded steering-rate design supplied several nominally
feasible settings with a tracking–jerk trade-off. This preflight uses the
common panel and passing grid from the repeated-support check.

## Metadata inputs and decision

- Bind the accepted archive set and the PR #60 preflight, PR #62 upper design
  and PR #63 support receipts by SHA-256. Recompute support and all nominal
  checks and require full parity with the sealed support receipt. Preserve
  the fixed rate grid and the order of the common contexts.
- Report context counts and frame-length histograms before and after the
  intersection. Require at least 11 of the intended 12 scoring contexts
  in each calibration outing. This is a development coverage rule for the
  frozen bank, chosen with its metadata in view. A shortfall gets a stop
  receipt with the available replay diagnostics. The floor measures coverage
  of the planned bank. Statistical representativeness requires separate evidence.
- Recover the evaluation contexts from the pinned, pre-outcome a2 selection
  manifest that was used for the original audit context parity check. Bind the
  same 12 original sequences, row spans and source clocks. The evaluation
  outing and its archive identities must be outside every calibration
  subset. The archive was already consulted for the earlier inner audit.
  Any evaluation on those contexts is development evidence. The outer
  held outcomes stay outside this design.
- Read the existing allowlisted calibration covariate and index members.
  Use the sealed row manifest for evaluation clocks. The preflight runs
  deterministic nominal and synthetic design replay. It reads no residual
  array or evaluation NPZ and performs no fit, empirical draws or
  outcome scoring.

## What the probability measures

A draw first chooses a supported calibration outing uniformly, then a
supported original sequence in that outing uniformly, then one of that
sequence's compatible starts uniformly. An exact replay means using the
target context's own outing and original start. Since the context is a
whole original sequence, that sequence has exactly one compatible start
for its own context. If the exact window is present and its outing is in
the subset, its probability is the reciprocal of the product of the
number of supported outings and the number of eligible donor sequences
in the query's own outing. Otherwise the probability is zero.

Record the exact fraction for every subset/context and a subset average
that weights contexts equally within an outing and outings equally.
The expectation across all 64-draw context batches counts draws, with
repeats. Keep the pooled eligible-window share as a separate support
diagnostic, and report contexts where the probability is one. A large
exposure identifies where the empirical selector could rely on examples
seen during calibration. The development target permits measuring
how the resulting choices transfer to a different outing.

## Following study

A ready receipt fixes this design for a separately reviewed selection and
audit. Fit one-state AR independently within each of the 16 whole-outing
subsets, with transforms fitted on the assigned training rows. Compare it
with intact-sequence empirical resampling from the identical subsets. Use
the fixed steering-rate grid and common panel for both, reuse the four a2
recovery tasks and the normalized planner loss, and use 64 draws with the
32-draw prefix as a Monte Carlo diagnostic. Use the same sampled profiles
across rate candidates within each arm. Freeze all choices before scoring
any of them on the accepted development evaluation contexts. Compare
paired choices at equal budgets and compare lower-budget AR against the
five-outing empirical selector on the same evaluation target.

The subsets overlap and the audit has one outing. Report sensitivity to
outing composition and observed planner loss as descriptive development
results. If full-budget methods favor different settings, the study must
address disturbance-law sensitivity before attributing a low-budget result
to sample efficiency. Stronger claims require independent outings and a
prospectively fixed evaluation. A ready metadata receipt gives no
authorization to do a private fit.
