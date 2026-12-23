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

| Model or baseline | Stage 1 and Stage 2 coverage | Whole-outing budget pilot coverage |
| --- | --- | --- |
| Zero disturbance | Scored as a control | Pending as a fixed policy control |
| Frame empirical | Scored | Pending |
| Intact empirical windows | Scored | Scored |
| Unconditional Gaussian | Scored with the matched H100 sampler | Pending |
| Conditional Gaussian | Scored with the matched H100 sampler | Pending |
| Stationary AR | Scored | Pending |
| One-state conditional AR | Scored | Scored |
| Unconditional Flow Matching | Scored | Pending |
| Conditional Flow Matching | Scored | Pending |
| Frozen development AR | Pending matched use of the v0.15.4 checkpoint or a separately identified matched variant | Pending budget-specific fit or a separately reported fixed-checkpoint control |
| Two-state AIOHMM | Pending matched fit and free-running sampler qualification | Pending |
| Original three-state AIOHMM | Historical occupancy failure, pending a matched readiness result | Pending matched readiness |
| Temporally shuffled empirical windows | Supplementary control implemented in the budget workflow | Execution outcome unverified |

The one-state AIOHMM adapter implements a conditional AR law. It
has no latent switching and counts once. Earlier Gaussian implementations,
the v0.15.1 and v0.15.3 AR cap variants and the synthetic Flow prototype
have different training or artifact histories. Log these by version,
features, population and support. Add a separate result row when an older
variant provides a distinct compatible sampler. If a variant is a
predecessor implementation of the same matched arm, record the
correspondence and its original evidence. Independent of a configuration's
historical availability, a new matched arm needs the same target, clocks,
sequence resets, fit data and evaluation rules. RC-GAN was discontinued
at the recorded development gate. See the [AIOHMM record](aiohmm.md)
and [matched model protocol](matched_flow_v01927.md).

## Experiment history

| Study | Coverage and status | Record |
| --- | --- | --- |
| Matched residual model fitting and statistical validation | Six original matched learned model configurations, with historical variants recorded separately | [Matched Flow](matched_flow_v01927.md), [AIOHMM](aiohmm.md), [project history](current_status.md) |
| Original planner spatial and short temporal response | Original matched configurations and corresponding empirical or temporal controls, development only | [Spatial replication](spatial_planner_replication_v01931.md), [temporal replication](temporal_planner_replication_v01933.md) |
| A2 nominal design and original effort grid | Failed synthetic designs preserved. Corrected effort grid completed with the six matched models and two controls | [Original A2 protocol](planner_parameter_selection_v01934_a2.md) |
| Budget pilot and repeated steering-rate study | Two-arm development comparisons. Feasibility and replay exposure have separate receipts | [Pilot](a2_calibration_budget_pilot.md), [rate design](a2_steering_rate_design.md), [support](a2_repeated_budget_support.md), [replay exposure](a2_replay_exposure_preflight.md), [repeated budget](a2_repeated_budget_study.md) |
| Heading and persistent-deviation screens | Controlled synthetic disturbance laws. Stopped under their predefined decision rules | [Heading](a2_heading_sensitivity.md), [persistence](a2_persistent_deviation.md) |
| Forecast at the shared rate policy | Two-arm development comparison on the previously consulted audit outing | [Paired forecast](a2_matched_paired_forecast.md) |
| Continuous rate-only, Stage 1 | Original discrete replays, full sampled landscape and independent simulation for nine arms. Disturbance-aware models shared a nominal boundary | [Stage 1](a2_continuous_rate.md) |
| Continuous effort and change, Stage 2 | Stage 1 slice, gradient parity, joint landscape and independent simulation for the same nine arms. Joint tuning separated several policy regimes | [Stage 2](a2_joint_weights.md) |
| Matched whole-outing selection | Sealed two-arm development pilot. The corresponding independent budget evaluation remains outstanding | [Matched budgets](a2_matched_budget_validation.md) |
| Held planner comparison, PR #75 | Completed descriptive rate-only versus joint ablation using intact windows for both policy selections. Its cohort was scored under the shared claim | [Held comparison](a2_held_planner_comparison.md), [custody](a2_blind_handoff.md) |

## Next comparison

1. Qualify missing variants on the frozen development panel. Verify the
   H100 target, condition schema, fold provenance, original resets, free
   running draws and fit stability. Check the original arms against the
   sealed Stage 1 slice and Stage 2 policy scores. Preserve failed or
   unsupported cases in the result.
2. Freeze the same nominal-feasible catalogue and matched whole-outing
   budgets across all samplers. Fit transforms and laws from the declared
   calibration labels only and log fit, sampling, selection and evaluation
   times separately. Keep the historical discrete and continuous results
   as references. Assess policy loss on common evaluation scenarios,
   selected weights, nominal pass rates, uncertainty and the first budget
   that meets the predefined target.
3. Before any new observed scoring, lock a fresh independent cohort,
   reporting unit, uncertainty procedure and practical margin. Preserve
   the original 2% pilot margin as a documented reference. Predeclare
   what establishes equivalence or non-inferiority, and what an empirical
   shortfall would establish about relative data efficiency. The two
   scored PR #75 outings retain their original role. Evaluate transfer to
   new scenario or perception conditions only when the corresponding
   external support is available and the comparison is declared in advance.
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
