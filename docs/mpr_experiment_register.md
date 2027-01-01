# MPR experiment register and model coverage

We study how probabilistic SENSOR EDP minus RLMB residuals affect planner
weight selection. We measure tuning quality on common scenarios and ask
how many labelled physical outings each sampler needs to meet a
predefined target. The target is a signed 21-station H100 residual
relative to a pseudo-reference. The a2 planner experiment measures
simulated local recovery using this residual.

The private companion `MPR_planner_experiment_register.private.md`
contains the owner receipts, source versions, exact findings and
limitations. Keep confirmed outcomes, failures and pending analyses
distinct when updating the public status and the private record.

## Existing corpus screen and reporting scope

The [owner screen](existing_recording_screen.md) verified the additional
available recordings against the archived readiness and cohort rules. The
private register holds the count decisions and outstanding session links.
Track count readiness, physical outing membership and prior exposure.
Keep the observed controller-design ablation from PR #75 and the
successor matched-budget comparison from PR #83 in the historical record.
The reproduced matched-model simulation, the controller-design ablation
and the observed budget comparison have distinct study questions and
evaluation populations. Carry those distinctions into the drafts.

## Required coverage in every new comparison

Use the complete implemented model inventory, with an explicit row for
each variant and each applicable baseline. Before running, freeze the
study's role, candidate roster, version and fit or checkpoint identity
for every arm, plus the shared scenarios, support, score, gates and
sample counts. For each cell, report a result, a pending admission, a
failed fit or unsupported inputs. Explain the evidence and required next
step for each missing result. Report incomplete coverage in the study
conclusion. A newly implemented variant gains a row before the next
comparative run.

A deterministic solver regression, metadata check or custody step can
serve a whole comparison once. A controlled ablation with a fixed
sampler answers the stated component question. Record the scope of
these checks and preserve the original coverage of historical pilots.

| Model or baseline | Stage 1 and Stage 2 coverage | Whole-outing budget pilot coverage | Matched development comparison |
| --- | --- | --- | --- |
| Zero disturbance | Scored as a control | Pending as a fixed policy control | Scored |
| Fixed reference controller | Fixed-default comparator scored in the original a2 benchmark | Pending as a fixed policy comparator | Scored |
| Frame empirical | Scored | Pending | Scored |
| Intact empirical windows | Scored | Scored | Scored as the reference |
| Unconditional Gaussian | Scored with the matched H100 sampler | Pending | Scored |
| Conditional Gaussian | Scored with the matched H100 sampler | Pending | Scored |
| Diagonal Gaussian | Historical spatial covariance control | Outside the pilot roster | Scored as a spatial covariance control |
| Stationary AR | Scored | Pending | Scored |
| One-state conditional AR | Scored | Scored | Scored |
| Stationary AR with permuted draws | Historical temporal response control | Outside the pilot roster | Scored as a framewise permutation control |
| One-state AR with permuted draws | Historical temporal response control | Outside the pilot roster | Scored as a framewise permutation control |
| Unconditional Flow Matching | Scored | Pending | Scored |
| Conditional Flow Matching | Scored | Pending | Scored |
| Frozen-cap AR | Historical covariance variant of the accepted one-state AR with the same cap | Pending budget-specific fit | Qualification and scoring record in the private register |
| Time-shuffled frozen development AR | Historical single-outing temporal ordering control | Outside the pilot roster | Historical checkpoint |
| Matched frozen-cap AR with within-sequence frame shuffle | Outside the Stage 1 and Stage 2 rosters | Outside the pilot roster | Ordering-control scoring record in the private register |
| Two-state AIOHMM | v0.15.0 fits reached occupancy and AR limits, and one selected fit failed convergence. v0.15.2 did not establish a switching benefit | Apply the recorded admission decision | Readiness recorded from PR #77 |
| Original three-state AIOHMM | Historical occupancy failure | Pending matched readiness | Historical readiness row |
| Temporally shuffled empirical windows | Outside the Stage 1 and Stage 2 rosters | Earlier budget supplement receipt outstanding | Scored as a framewise permutation control |

Preserve the v0.15.3 frozen-cap qualification stop and the v0.15.4
checkpoint from the earlier single-outing cohort. The PR #77 result
uses the matched development folds. The private companion holds the
matched policy scores, readiness outcomes and preserved attempt ledger.

The one-state AIOHMM adapter implements a conditional AR law. It
has no latent switching and counts once. Earlier Gaussian implementations,
the v0.15.1 and v0.15.3 AR cap variants and the synthetic Flow prototype
have different training or artifact histories. Log these by version,
features, population and support. Add a separate result row when an older
variant provides a distinct compatible sampler. If a variant is a
predecessor implementation of the same matched arm, record the
correspondence and its original evidence. Independent of a configuration's
historical availability, a new matched arm needs the same target, clocks,
sequence resets, fit data and evaluation rules. The RC-GAN proposal
closed at the original development gate without a sampler implementation.
The modeling plan proposed conditional Flow Matching as its replacement,
subject to a supervisor-visible scope decision. See the
[modeling plan](modeling_plan.md#fixed-scientific-rules),
[AIOHMM record](aiohmm.md) and [matched model protocol](matched_flow_v01927.md).

## Experiment history

| Study | Coverage and status | Record |
| --- | --- | --- |
| Matched residual model fitting and statistical validation | Six original matched learned model configurations, with historical variants recorded separately | [Matched Flow](matched_flow_v01927.md), [AIOHMM](aiohmm.md), [project history](current_status.md) |
| v0.16 through v0.16.2 planner studies | Earlier single-outing development cohort. The original sensitivity study used zero disturbance, frozen AR and time-shuffled frozen AR. The Gaussian transfer used the unconditional Gaussian. The spatial-structure audit compared the frozen draws and Gaussian draws | [Reference planner](reference_planner_predeclaration.md), [spatial-structure audit](spatial_structure_audit_predeclaration.md), [project history](current_status.md) |
| Spatial planner pilot and replication | Zero disturbance, empirical, diagonal and full Gaussian, and unconditional Flow reset draws. Development only | [Spatial replication](spatial_planner_replication_v01931.md) |
| Short temporal planner pilot and replication | Zero disturbance, empirical, conditional Gaussian, stationary AR, one-state AR, and permuted controls for both AR laws. Development only | [Temporal replication](temporal_planner_replication_v01933.md) |
| A2 nominal design and original effort grid | Failed synthetic designs preserved. Corrected effort grid completed with the six matched models and two controls | [Original A2 protocol](planner_parameter_selection_v01934_a2.md) |
| Budget pilot and repeated steering-rate study | Two-arm development comparisons. Feasibility and replay exposure have separate receipts | [Pilot](a2_calibration_budget_pilot.md), [rate design](a2_steering_rate_design.md), [support](a2_repeated_budget_support.md), [replay exposure](a2_replay_exposure_preflight.md), [repeated budget](a2_repeated_budget_study.md) |
| Heading and persistent-deviation screens | Completed synthetic screens with predefined decision rules. See the private owner record for their outcomes | [Heading](a2_heading_sensitivity.md), [persistence](a2_persistent_deviation.md) |
| Forecast at the shared rate policy | Two-arm development comparison on the previously consulted audit outing | [Paired forecast](a2_matched_paired_forecast.md) |
| Continuous rate-only, Stage 1 | Discrete replays of the eight-arm effort benchmark and two-arm rate-budget study. Continuous landscape and independent simulation covered nine arms | [Stage 1](a2_continuous_rate.md) |
| Continuous effort and change, Stage 2 | Stage 1 slice replay, gradient parity, joint landscape and independent simulation for the same nine arms | [Stage 2](a2_joint_weights.md) |
| Matched whole-outing selection | Sealed two-arm development pilot. The original held roster was consumed by PR #75. Independent budget evaluation needs a fresh cohort | [Matched budgets](a2_matched_budget_validation.md) |
| Held planner comparison, PR #75 | Completed descriptive rate-only versus joint ablation using intact windows for both policy selections. Both scored outings are consumed as holdouts | [Held comparison](a2_held_planner_comparison.md), [custody](a2_blind_handoff.md) |
| Split-matched AR variant qualification | PR #77 merged. The owner completed the sealed attempt on the original development folds. Use the private outcome and diagnostics for the matched roster | [Matched AR variant workflow](matched_ar_variants.md) |
| Matched development planner comparison, PR #78 | Completed. Repeated the Stage 1 rate search and re-scored the sealed Stage 2 choices. Evaluated the roster on a simulated reference bank from the original development donors | [Matched-model protocol](a2_matched_model_roster.md), private companion |
| Matched roster workflow verification | Synthetic selection-to-evaluation regression and qualification archive tests cover legitimate failed-fit records and missing required artifacts | [Workflow regression and qualification evidence](a2_matched_model_roster.md#workflow-regression-and-qualification-evidence) |
| Successor calibration-budget study, PR #82 | Completed. Owner sealed all 16 matched calibration subsets with zero unavailable selector trials. PR #83 used these choices for observed scoring | [Selection protocol and primary comparison](a2_successor_budget_selection.md), private companion |
| Successor observed budget comparison, PR #83 | Completed on five locked physical outings. The descriptive report retains the primary contrast and all roster entries and budgets, including unavailable arms | [Observed comparison](a2_successor_observed.md), private companion |

## Eligibility for a new independent evaluation

The two PR #75 outings were scored and are consumed. Exclude both raw
recordings and their linked physical sessions from any new independent
evaluation, including a new budget, model or planner comparison. Keep
the original cohort lock unchanged at its recorded path. The loaders
verify that lock to reproduce the frozen development roles. Preserve
the original selection, comparison plan and claim as evidence for the
completed run.

The scoring claim is local to its study directory and writes no
registry event. Keep the two scoring exposures and exclusion identities
in the private owner record. A development reservation or publication
for either recording would cause the current loader to reject the
locked development cohort. Retain the current registry history for
these outings pending a reviewed successor protocol. See the
[development loader](../src/lane_residuals/io/locked_development.py).

The five PR #83 outings were scored and are also consumed. Preserve
their successor lock, capture and score evidence and exclude their raw
identities and linked physical sessions from a new independent study.
Retain the original exposure history when screening another cohort.

The original [generic cohort command](generic_cohort_v01914.md) creates
one successful lock per project catalogue. The distinct
[successor lock](a2_successor_holdout.md) anchors the new observed roster
while the original cohort continues to bind development. The v2 lock replays
the full count screen, binds the accepted 67-file expanded legacy corpus
and preserves every flagged clock comparison and exact pair resolution.
The owner published the successor lock after the archived exclusion
review. The [successor calibration-budget selection](a2_successor_budget_selection.md)
binds its digest and the original matched budget catalogue before
training. Both historical arms must be reproducible in all subsets. The
primary descriptive comparison uses one-state AR and intact empirical
windows at the one-outing budget with the five-outing window policy as
the reference. Secondary arms, budgets, controls and unavailable variants
remain in the report. The private register records the lock receipt and
the status of each planned arm.

The original two-arm evaluator used five independent held outings as
its inference floor. For the successor, fewer than six outings give a
minimum two-sided exact sign-flip p-value above 0.05, so report the
comparison descriptively. Six outings only make a smaller p-value
arithmetically possible. Predeclare the practical margin, contrast family
and uncertainty procedure. Check reference quality and usable planner
support before scoring.

## Reporting and any future comparison

Use the sealed successor aggregates in the drafts. Report the
predeclared primary comparison first, then secondary arms, temporal
controls and fit availability. Report outing ranges and leave-one-out
sensitivity as descriptive summaries. Keep the reporting scope to the
observed residual support and the shared simulated planner task.

1. Use the completed [matched development comparison](a2_matched_model_roster.md)
   and its private receipts to establish the roster baseline. Use the
   qualification and workflow checks as regressions when adding
   budget-specific fits. Preserve the legacy fit authorizations as
   historical evidence. Before a new real fit,
   use a reviewed authorization for the current scope that records the
   consumed outcomes and confirms their exclusion from fitting,
   configuration and selection.
2. Before any new independent observed study, use the reviewed cohort
   and registry amendment to verify exclusions and bind a fresh cohort.
   Freeze the reporting unit, uncertainty procedure and practical margin.
   Preserve the original 2% pilot margin as a documented reference.
   Predeclare what establishes equivalence or non-inferiority, and what
   an empirical shortfall would establish about relative data efficiency.
   Evaluate transfer to new scenario or perception conditions when the
   corresponding external support is available and the comparison is
   declared in advance.
3. Use the same nominal-feasible catalogue and matched whole-outing
   budgets across all samplers. Fit transforms and laws from the declared
   calibration labels only and log fit, sampling, selection and evaluation
   times separately. Keep the historical discrete and continuous results
   as references. Assess policy loss on common evaluation scenarios,
   selected weights, nominal pass rates, uncertainty and the first budget
   that meets the predefined target.
4. Verify the optional projected-moment, temporal shuffle and narrow
   boundary checks on development data if their receipts are needed.
   Preserve intact spatial profiles and the fixed loss. Keep the primary
   model and budget comparison on the existing planner.

## Update after each experiment

1. Add the question, protocol, applicable model versions, actual data and
   coverage, result or failure, limitations, and next decision to this
   register and the relevant runbook.
2. Update the root README, the project status and the agent handoff with
   the owner entry point and verified status. Link the original source or
   protocol for each conclusion.
3. In the private register, record source and runner versions, exact
   sample roles, seed and bank identity, original receipt locations and
   digests where available, corrections, unresolved points and impact on
   thesis claims. Preserve original and failed receipts. Follow the
   existing source evidence before proposing a new Copilot question.
