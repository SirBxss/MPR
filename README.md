# Minimal Path-Residual Model (MPR)

## Current study — 30 December 2026

Open `~/PycharmProjects/MPR` in PyCharm. After each GitHub merge, update
its `main` branch using the [checkout steps](docs/current_status.md#owner-checkout).

We compare how lane-residual models select planner weights and how the
quality of those choices changes with the number of labelled outings.
Start with the [experiment register](docs/mpr_experiment_register.md)
for the model inventory, coverage of earlier runs and next development
checks. Keep the fixed a2 objective, nominal gates and discrete baselines.

The owner completed the held comparison of the frozen Stage 1 rate-only
and Stage 2 joint policies selected with intact empirical windows. This
is a descriptive result for two outings, both now consumed as holdouts.
A separate development pilot compared whole-outing budgets for one-state
AR and intact windows. The owner completed the sealed
[matched AR qualification](docs/matched_ar_variants.md). PR #78 merged
with the completed
[matched development comparison](docs/a2_matched_model_roster.md).
It used the recorded admission, a shared policy catalogue and fresh
intact-window draws from the Stage 2 development donors. The private
experiment register records the per-arm results, readiness decisions
and paired simulation uncertainty. The PR #79 regression and owner replay
reproduced the comparison.

1. Use the completed comparison and its sealed evidence in the thesis
   and paper drafts, with simulated and observed results labelled.
2. PR #81 merged and the owner published the
   [successor holdout lock](docs/a2_successor_holdout.md). Keep the
   verified lock and its evidence for the fresh observed evaluation.
3. Prepare the [successor calibration-budget selection](docs/a2_successor_budget_selection.md)
   from the original labelled development outings. Use all 16 matched
   subsets and record every qualified model and unavailable arm. PR #82
   captures Flow timeouts per subset and checks both historical arms
   before training. The primary descriptive comparison is one-state AR
   and intact empirical windows at one outing. Report the full roster
   at every budget. Approve the final prepared digest before fitting
   and seal the policies before observed custody.

The v2 successor lock has a separate path from the original cohort. Bind
its published digest before calibration selection. The original lock
continues to define the development population and the consumed holdouts.

- [Held-out planner comparison](docs/a2_held_planner_comparison.md)
- [Matched-budget protocol](docs/a2_matched_budget_validation.md)
- [Current project status](docs/current_status.md)

## Earlier implementations

These checkpoints retain the instructions and results from their dates.
Use the current implementation and its runbook for the active steps.

### Historical 28 November 2026 repeated steering-rate budget support

The steering-rate design is complete. The
[common-support check](docs/a2_repeated_budget_support.md) tests whether
repeated whole-outing subsets can use one shared calibration panel for
the sealed settings. It checks the nominal anchor on that same panel
and reports empirical exact-replay exposure. This stage uses calibration
metadata.

## Historical 27 November 2026 a2 steering-rate design check

PR 60 is merged. The budget pilot returned a common choice at the
feasible boundary. The [steering-rate design check](docs/a2_steering_rate_design.md)
reuses its calibration contexts and checks nominal feasibility and
tracking–jerk trade-offs before any new fitting or audit.

## Historical 25 November 2026 a2 calibration-budget pilot

PR 58 a2 is merged and its bounded planner-tuning development result is
accepted. The next candidate reuses that task and processed archives
for a [one-fold tuning-budget pilot](docs/a2_calibration_budget_pilot.md).
Run the metadata and nominal gates first, then freeze empirical and
one-state AR choices before opening the inner audit labels. The outer
held archive stays outside the pilot.

## Historical 20 November 2026 planner parameter selection a2 correction

PR 58 a1 remains unmerged and must not be executed. Independent review found
poor decision sensitivity and a nominal transient that dominated the proposed
loss. The a1 engineering checks and CI did not establish an answerable
scientific comparison. The original six fitted models and accepted spatial
and temporal development results remain intact.

A2 uses a bracketed curvature-weight axis with a fixed well-damped rate weight,
smaller nominal tasks, and explicit nominal/law/total response decomposition.
Increment exceedances exclude the nominal task transient. A synthetic fixture
checks decision sensitivity and nominal bounds. A separate training-metadata
design stage reports feasible sets, nominal gaps, synthetic moment choices
and law-free flip bounds before any real model sampling. An uninformative
design produces a preserved no-sampling result. Do not treat it as model failure.
Read [a2 protocol](docs/planner_parameter_selection_v01934_a2.md) and
[a2 handoff](docs/agent_handoff_v01934_a2.md). Apply the delta on the same
PR branch, obtain focused independent review and new actual-head CI, then
owner merge, native preflight and design-only execution. Real sampling remains
subsequent. The old helper is historical and superseded for execution.
Keep private evidence out of public Git and preserve all prior and failed runs.

## Historical 17 November 2026 planner parameter selection candidate

PR 57 is merged and the owner temporal replication is accepted. The original
six matched configurations are fitted; spatial and temporal development
replications are complete. Comparative results, numerical findings and their
limitations remain in private evidence. Forecast agreement does not yet
establish improved planner parameter selection.

This candidate tests that next question with frozen laws, a fixed nine setting
planner grid, training outing contexts only, and choices saved before any
held response is scored. It includes zero disturbance, empirical and fixed
planner baselines, a common nominal recovery requirement, and prespecified
Monte Carlo and requirement sensitivities in the same run. Read the
[protocol](docs/planner_parameter_selection_v01934.md),
[handoff](docs/agent_handoff_v01934.md) and
[thesis/paper roadmap](docs/thesis_paper_plan_v01934.md).
Source, protocol and sealed private helper review, CI on the actual reviewed
head and owner merge precede real model sampling and parameter outcomes.
No planner parameters have been adopted. Preserve accepted and failed runs,
independent reservations and prospective recording roles. Earlier checkpoints
are historical.

## Historical 15 November 2026 temporal planner replication candidate

PR 56 is merged and its owner temporal pilot is accepted. The original
six matched configurations are fitted and spatial replication is complete.
The private assessment preserves comparative findings, evidence limits and
the prospective replication design. Keep all numerical and comparative
BMW results in private evidence.

This candidate keeps the frozen pilot experiment and restores every original
development fold. It checks every fold before sampling, requires complete
pilot score parity before the other outings, and reports equal outing
summaries separately for the full set and the six beyond the pilot. Read
[protocol](docs/temporal_planner_replication_v01933.md) and
[handoff](docs/agent_handoff_v01933.md). Source, protocol, sealed manifest and
helper review, CI on the actual reviewed head and owner merge precede the
replication run. Planner tuning benefit remains a subsequent experiment.
Preserve accepted returns, failed attempts, independent reservations and
prospective recording roles. Earlier checkpoints are historical.

## Historical 13 November 2026 temporal planner pilot candidate

PR 55 is merged and its owner spatial replication is accepted.
The six original matched configurations are fitted. This candidate
tests short temporal dependence with the frozen AR states and the
existing affine planner, carrying incremental state across recorded
source intervals. Per frame draw permutations preserve the complete
spatial profile ensembles for the temporal control.
Read [protocol](docs/temporal_planner_pilot_v01932.md) and
[handoff](docs/agent_handoff_v01932.md). The first temporal pilot awaits
source, protocol, sealed manifest and helper review, actual head CI
and owner merge. Preserve the independent reservations and accepted
results. Earlier checkpoints are historical.

## Historical 10 November 2026 spatial planner replication candidate

PR 54 is merged and the recorded spatial pilot is accepted. This
candidate extends the fixed snapshot comparison to the seven original
development folds with frozen models and no refit. It requires parity
with the accepted pilot before scoring the other six outings and
reports separate equal outing averages for all seven and for those six.
See [protocol](docs/spatial_planner_replication_v01931.md) and
[handoff](docs/agent_handoff_v01931.md). The replication awaits source
and sealed manifest review, actual head CI, owner merge and the owner
run. Preserve the independent reservations. Earlier checkpoints are
historical.

## Historical 9 November 2026 recorded spatial planner pilot candidate

PR 53 is merged and its owner cached preparation result is accepted.
v0.19.30 specifies the first recorded spatial engineering pilot using
the original held out fold, the same affine planner and frozen training
outings and model states. It adds incremental planner scoring, a
training only empirical arm, a diagonal covariance control and a
common support speed sensitivity check. See
[protocol](docs/recorded_spatial_planner_v01930.md) and
[handoff](docs/agent_handoff_v01930.md).
The real scored pilot awaits source and helper review, CI on the reviewed
head and owner merge. Keep existing speed semantics and the independent
outing reservations. Earlier checkpoints are historical.

## Historical 8 November 2026 cached spatial scenario candidate

PR 52 is merged with reviewed CI and reproduced owner synthetic evidence.
v0.19.29 prepares the first original development outing from the native
sealed experiment. It preserves row identities, speed, residuals and
resets, and reports eligibility for the fixed spatial prediction grid.
The experiment compares perturbation with a common nominal plan. The
affine initial state contribution cancels, so this specific incremental
question can use the validated caches while full coordinates and the
observed state remain explicitly unavailable. Read
docs/cached_planner_scenarios_v01929.md and docs/agent_handoff_v01929.md.
The next owner action is cache only preparation after review, CI and
merge. Model sampling, planner outcomes, new drives and final evaluation
are subsequent tasks. Preserve prior results and reserved outing roles.
Earlier conflicting checkpoints are historical.

## Historical 6 November 2026 spatial planner benchmark candidate

The original six matched development configurations are fitted and compared.
The accepted speed definition and short temporal support still apply.
v0.19.28 starts spatial planner work with the existing fixed lateral solver,
a horizon trace, an affine response to signed station offsets, and a
synthetic comparison through the matched Gaussian and unconditional flow
samplers. Read docs/spatial_planner_v01928.md and
docs/agent_handoff_v01928.md. A recorded replay study requires a verified
scenario join and a prospective evaluation protocol. Keep the new drives
separate until independent groups and their roles are established. Keep all
owner results and reserved outings intact. Earlier checkpoints are historical.

## Historical 5 November 2026 prospective solver correction

Read docs/matched_flow_v01927.md and docs/agent_handoff_v01927_a2.md. Independent
PR 51 review accepts v0.19.26 and the restricted original short support first
comparison, but blocks the first v0.19.27 solver screen. The original reviewed PR head CI
is green; that does not cover this correction. No BMW flow fit has begun.

A2 uses Heun 32, 64 and 128 with fixed final 128 steps, and a declared tail
exceedance fraction in place of a brittle pointwise maximum gate. Other numeric
limits, original data, transforms, folds, training settings and scoring remain
fixed. Report maxima and complete exceedance denominators. This is a numerical
tolerance, not a multiple testing significance procedure or global error bound.

The private runner preserves preparation evidence if false authorization
installation fails, refuses older or uncertain flow claims, and leaves CPU
margin above its wall limit. Request and authorization revisions and all
reviewed pins are reissued. Preserve the original packet and reviewer evidence.
Apply only the a2 delta on the same PR branch. Do not merge or use the old
launcher as the basis for an operation. Focused independent delta review and
new actual head CI precede merge. Owner adoption and supervisor acceptance
remain separate. All six authorization statements begin false.

The main agent accepts the restricted development scope: original matched
complete population, short retained dependence only, seven outing comparison
units, fusion pseudo reference, no speed attribution and no family wide
optimality claim. No online speed compatibility, long rollout validity, new
recording intake, final evaluation or planner benefit is established. Four
baseline configurations remain complete and two flows await fourteen outer
fits. Earlier conflicting checkpoints below are historical.

## Historical 4 November 2026 matched real flow candidate

The owner cached speed return has been technically checked against the v0.19.26
candidate. Preserve it and the completed speed study. Independent candidate
review and actual source CI are separate from that local return verification.
No replacement speed feature or longer training population has been adopted.

This implementation adds a separate real matched flow learner, exact original
fold lineage and transform reuse, saved states, bounded training, generated
history sampling, training only Euler calibration, matched scoring and Python
comparison plots. Read docs/matched_flow_v01927.md and
docs/agent_handoff_v01927.md. Previous source modules and historical results are
unchanged. Both real flow fits remain unexecuted. Only synthetic fixtures fit
models during local verification.

The proposed first comparison uses original complete feature rows with explicit
short temporal support claims. The restricted scope and supervisor visible
model substitution need scientific acceptance. Source, protocol and private
helper review, actual candidate CI, owner merge and separate adoption of six
false draft attestations precede real fitting. This is not evidence that the
longer temporal support gate has passed. Preserve final reservations.

Four matched baseline configurations are complete. Two flow configurations
remain, requiring fourteen outer fits on the retained seven folds, without
selection fits. Their completed comparison precedes model freeze, separate final
evaluation and planner assessment. The speed issue remains a separate versioned
feature decision. Additional reported long drives remain prospective intake.
Update all continuity documents after implementation, review and results.
Earlier conflicting checkpoints below are historical.

## Historical 3 November 2026 cached disagreement implementation

The completed direct speed study is preserved and technically accepted. This
candidate adds a bounded cached consumer for fixed disagreement and bracket
questions, with unchanged native selector/CSV replay. It performs no MCAP
operation, new training export, feature adoption, model fit or final exposure.
Read docs/speed_disagreement_v01926.md and docs/agent_handoff_v01926.md. Private
measurements and input pins remain outside public Git. Independent new code
and result review and actual reviewed head CI remain pending for this candidate.

Keep the investigation finite. The main agent proposes the original matched
dataset for the first flow comparison under explicitly reviewed short support
claims. This does not bypass the existing temporal/model substitution gates.
Read docs/flow_training_next_v01926.md. The real adapter/protocol/persistence,
separate owner authorization and accepted scope are still needed before fitting.
Original baselines and final reservations stay intact. Revised direct speed data
and additional reported recordings remain separate versioned future work.

Carry the prior result documentation closure in this implementation. Update
README, AGENTS, current status, modeling plan and handoff after every accepted
implementation/review/result. Earlier conflicting checkpoints are historical.

## Historical checkpoint: 3 November 2026 completed direct speed diagnostic

PR #50 is merged with the independently approved source and required CI. The
bounded owner continuation completed and its original return is preserved. The
main agent verified the execution evidence and replayed the original cached
lineage, diagnostics and descriptive population outputs without raw access or
fitting. Private observations and scientific qualifications stay in the private
assessment; completion grants no feature or population adoption.

Read docs/direct_speed_study_result_20261103.md and docs/agent_handoff_20261103.md.
Preserve all completed claims, prior attempts and original model comparisons.
Never repeat this completed study by renaming or changing a request. Keep the
prospective candidate identity, clock conventions, comparison limits, masks and
resets. The next limited task is cached diagnostic interpretation and an explicit
versioned data decision, not a new raw sweep or automatic model refit.

Four matched baseline configurations remain complete. Both flows await first
real matched fits under the existing scientific gates. Additional reported long
recordings remain prospective intake; metadata scaling needs separate review
before that work. Keep final outings unexposed. Carry this documentation closure
with the next authorized implementation and update continuity after each result.
Earlier conflicting checkpoints below are historical.

**Current checkpoint: 2 November 2026, v0.19.25 metadata correction.**
PR #49 is merged with accepted independent review and required CI. The first
owner study stopped during metadata preflight before claims, hashing, payload
decoding or population comparison. The failed attempt is preserved.

The [engineering correction](docs/direct_speed_metadata_recovery_v01925.md)
removes an unnecessary schema traversal by using the original planner's existing
descriptor observer during decoder construction. All metadata, decode, hash and
scientific limits remain unchanged. The original scientific request and claim
keys remain in force. The private recovery helper verifies the exact failed
return, checks existing claims and supplies one continuation command after new
independent review, actual head CI and owner merge. Parent signal handling and
partial evidence publication are also covered. No speed result or model fit
was produced by the failed preflight.

Read the [new handoff](docs/agent_handoff_v01925.md). Four baselines remain
complete, both flows await first real matched fits under existing gates, and
additional owner recordings remain prospective intake.

**Historical checkpoint (2026-10-29, v0.19.24 candidate):** PR #48 is merged.
Its independent source/result GO and exact-head three-job CI are accepted;
read the [closure](docs/speed_mechanism_review_20261029.md).

The [bounded direct-speed study](docs/direct_speed_study_v01924.md) implements
two fixed geometry-selected development windows, both timestamp conventions,
coverage/full-run and speed-agreement diagnostics, a cached population comparison
and Python plots. It preserves native experiment validation, live source/CI/
merge gates, original indexed decoder limits and durable no-retry claims.
New source/protocol/private-launcher review and actual-head CI are pending.
No real study payload or new population comparison ran in implementation.
The private packet supplies one owner command only after GO, CI and merge.

Old speed fragmentation is explained by its definition/guard; direct speed is
a versioned candidate, with cohort recovery unproven. Small review fixes are
carried here. Additional owner-reported recordings in ID-named storage are
[future intake](docs/additional_recordings_intake_v01924.md), outside the frozen
experiment. Four baselines are complete; both flows await first real matched
fits under existing gates. Read the [new handoff](docs/agent_handoff_v01924.md).

**Historical checkpoint (2026-10-29, v0.19.23 candidate):** PR #47 is merged.
Its independent GO, exact-head three-job CI and updated source-evidence
qualification are carried into this implementation. Read the
[acceptance record](docs/speed_source_review_20261029.md).

The [cache-only mechanism audit](docs/speed_mechanism_v01923.md) implements fixed
row-local endpoint/failure tables and clock observations on every original
development outing. It reuses the unchanged sealed experiment validator, reports
unknown brackets and counterexamples, and produces Python figures. Freeze the
protocol/code before inspecting other outings for the mechanism. No direct-speed
rule, new training eligibility, raw access or model fit is implemented. Original
support and all accepted results remain unchanged. The paired plot receives only
the reviewed label clarification. New-source independent review/actual-head CI
are pending; local evidence is private.

New source/numeric evidence supports a qualified offline direct-speed candidate;
physical availability and historical producer remain qualified. This audit can
check whether the old fragmentation mechanism extends beyond its original case.
It cannot measure direct-speed recovery without a later bounded payload study.
Four baselines are complete; both flows need first real matched fits under existing
gates. Start future work with the [new handoff](docs/agent_handoff_v01923.md).

**Historical checkpoint (2026-10-28, v0.19.22 candidate):** PR #46 is merged
with the approved tree. Its deferred review closure is included in this
implementation; do not apply it separately. The new
[paired source-tie diagnostic](docs/velocity_source_ties_v01922.md) preserves
the primary selector and reports a strict-source secondary on the same selected
update, clock observations, original gains/losses, and Python figures.
It reuses only a pinned completed cache. No speed feature, dataset, model or
raw-operation policy is changed. Independent new-source review and actual
new-head CI are pending; local validation and post-hoc cached evidence are
provided in the private packet.

Private source evidence does not establish recording-applicable producer/clock
semantics. Keep it private and distinguish numeric recorded order from physical
availability. Read the [new handoff](docs/agent_handoff_v01922.md) for the focused
next evidence step, interpretation decision and future bounded validation.
Both Gaussians and both AR controls are complete; both flows still need first
real matched fits under existing gates. No new owner diagnostic run is needed.

**Historical checkpoint (2026-10-28, PR #46 GO accepted):** Independent review gave
source/protocol/private-helper GO with no blockers and accepted the completed
cached diagnostic. All three exact reviewed-head CI jobs are independently
verified successful; PR #46 is ready for owner merge at its approved head.
No source correction or owner operation is needed. Read the
[review acceptance and next boundary](docs/velocity_history_review_20261028.md).

The source-tie convention has a material local sensitivity. Keep the primary
rule unchanged; predeclare a strict-source secondary on the same selected update
for future independent windows. Next obtain producer value/clock/stamping evidence
before proposing a bounded development expansion. Local topic correspondence is
a consistency check, not independent validation or feature adoption. Both flow
configurations still need matched real-data training; flow preparation continues
under existing gates. This is a documentation-only closure for after merge or
the next source checkpoint. All older conflicting checkpoints are historical.

**Historical checkpoint (2026-10-26, v0.19.21 cached history implemented):**
The [strict-prior-log investigation](docs/velocity_history_replay_v01921.md)
now has an isolated selector, cached-return verifier, diagnostic CLI and Python
plots. It checks one latest strictly earlier logged update without invalid-update
fallback and replays the original accepted analysis first. Existing runtime,
feature/model/data source and tests are unchanged. It opens no raw recording,
exports no training arrays and fits no model. The candidate remains post hoc on
the same cached window; producer/clock/availability semantics and generalization
remain unresolved. A private helper correction fixes an overly broad home-path
guard that blocked legitimate optional cached verification.

Read [the v0.19.21 handoff](docs/agent_handoff_v01921.md). Both Gaussians and both
AR controls remain complete; both flows still need matched real-data training.
Flow preparation can continue under existing scientific gates. Independent new
source/protocol assessment and actual new-head CI remain pending. No new raw
operation or feature/dataset adoption is authorized by this cached implementation.
Earlier checkpoints are historical on conflicts.

**Historical checkpoint (2026-10-26, timing return accepted):** PR #45 a2 received
independent source/protocol/private-packet GO, passed all three exact-head CI
jobs and merged before the owner's first bounded timing operation. Its exit-zero
return passes independent raw-free input/receipt/source and full analysis replay.
Read the [result and next boundary](docs/velocity_timing_result_20261026.md).
Preserve the original return and owner claim; do not rerun this completed design.

The reviewed latest-log screen does not resolve local temporal fragmentation.
A separate post-hoc cached replay using one latest strictly earlier logged
update is promising, but is not an adopted feature/dataset or availability proof.
Next specify and review that cached-only history policy and establish producer
semantics; no new raw/training command is issued. Both Gaussians and both AR
controls remain complete; both flows still need matched real-data training.
Flow protocol/software work can proceed under the existing scientific gates.

README, AGENTS, status, protocol and handoff are updated by this documentation-
only checkpoint. Runtime source/tests and accepted datasets/models are unchanged.
All earlier checkpoints below are historical where they conflict.

**Historical checkpoint (2026-10-26, PR #45 a2):** Independent review identified
incorrect local exclusion classification and a misleading combined-mask legend.
Both are corrected with regression checks. Canonical design claims, durable
phase receipts, pre-claim metadata budget planning and an exact reviewed-tree
pin in the private runner harden the same bounded diagnostic. The fixed window,
freshness screen, model/data contracts and accepted results are unchanged.
The a1 three-job CI passed; a2 needs focused source/private-packet GO and new-head
CI before owner merge or payload operation. No BMW pilot has run.

**Historical implementation checkpoint (2026-10-26):** The matched Gaussian pair and both AR
controls are trained and independently verified. Both flow modes remain
synthetic-only on this matched population; final held-out and planner work are
later phases. The summary-only velocity return is technically verified, with
its review/CI/merge prerequisite closure unestablished. Preserve it and all
accepted training evidence; do not repeat those operations.

The next implementation is a [bounded direct-velocity timing pilot](docs/velocity_timing_pilot_v01920.md):
one development recording, a fixed sustained geometry interval, selected indexed
payload decoding, diagnostic CSVs and Python plots. It adds an enforced live
merged-source/exact-head-CI gate and a durable one-attempt claim. No feature,
dataset or model is changed. Independent review, actual three-job CI and owner
merge are pending before its private operation.

Future agents start with [AGENTS.md](AGENTS.md), [current status](docs/current_status.md)
and the [complete v0.19.20 handoff](docs/agent_handoff_v01920.md). Update these
entry points and this README after each implementation/result/review. The private
patch packet includes apply, test, review, operation and return instructions;
private inputs/results must not be committed. All checkpoints below are historical.

**Historical checkpoint (2026-10-16):** PR #36 received NO-GO for evidence and
historical-consumer scope. The [a2 correction and evaluation](docs/edp_descriptor_compatibility_a2_review_20261016.md)
decodes actual interface 2.3 custom options, records the explicit compatibility
argument and restricts the second root to bounded readiness. Historical locks
retain their original policy. Apply a2 on the same PR; attach its actual ZIP
for focused review and new-head CI. Yield and training readiness remain unknown.

**Historical checkpoint (2026-10-15):** The descriptor follow-up supports a proposed
[exact EDP compatibility amendment and implementation](docs/edp_descriptor_compatibility_v01911.md).
It adds one fixed flag-absent schema under unchanged v2 rules and versions
bounded reports as v0.19.11. Focused amendment/code GO and new-head CI precede
merge and one new private successor. Actual new-data yield is still unknown.

**Historical checkpoint (2026-10-15):** The fresh bounded pilot returned exit 3
for an unsupported EDP descriptor generation. Selected decoding/CRCs and
RLMB/odometry bindings pass; scientific yield is unknown. Read the
[result and descriptor-only follow-up](docs/new_development_readiness_result_20261015.md).
Preserve the attempt and raw; inspect schema declarations before any compatibility
change or new scientific run.

**Historical checkpoint (2026-10-15):** PR #35 is merged at `4cf0af3`, exact
reviewed a2 tree. One fresh counts-only private pilot is authorized and its
verified owner launcher is delivered. Results are pending; read the
[post-merge pilot handoff](docs/generic_bounded_readiness_pilot_runbook_v01910.md).
Next is measured yield, generic numeric export/strict validation, then evidenced
sessions/splits and existing gates before real training. Preserve all raw paths
and prior reports. This local documentation checkpoint is for the next change.

**Historical checkpoint (2026-10-15):** PR #35 has one confirmed review blocker;
[the a2 correction](docs/generic_bounded_readiness_v01910_a2_review.md) and
[same-PR runbook](docs/generic_bounded_readiness_runbook_v01910.md) are prepared.
Old-head CI is verified; a2 GO/new-head CI precede merge and one private pilot.

**Historical implementation checkpoint (2026-10-15):** PR #34 contract a4 is accepted and merged
at `0f2950e`. The separately prepared bounded readiness implementation adds
`recording_ingestion bounded-readiness` for counts-only descriptor/H100/SENSOR/
causal-input/sequence assessment using the disk-index reader. Read the
[implementation record](docs/generic_bounded_readiness_v01910.md) and
[data-completion handoff](docs/generic_pipeline_data_completion_20261015.md).
Exact implementation review/new-head CI/merge precede one private pilot.
No numeric exporter, real fit, raw migration or deletion is added. Actual new-
recording yield remains unmeasured; use the pilot before bulk acquisition.

**Historical checkpoint (2026-10-14):** PR #33 is merged at `12ddee6a`.
A separately returned new development recording completed registration,
inventory and selected decoding. H100 support, causal features, usable
sequences and actual topology fractions remain unassessed. Read the
[`new handoff`](docs/development_recording_decode_followup_20261013.md) and
[`bounded scientific readiness draft`](docs/generic_recording_readiness_v01910_draft.md).
a1 received NO-GO with five documentation blockers; the
[`a2 amendment record`](docs/generic_recording_readiness_v01910_a2_review.md)
records their proposed resolutions and Codex-verified a1 CI. The a2 review
accepted B2–B5 and EDP generation, but has NO-GO for consumer-required bindings.
Read the [`a3 R1 correction`](docs/generic_recording_readiness_v01910_a3_review.md)
and [`public apply/test/push runbook`](docs/generic_recording_readiness_contract_runbook_v01910.md).
a3 at `1548382` received NO-GO only for R1-C (missing confidence declaration);
its Python 3.10/3.12 CI is Codex-verified. Read the
[`a4 evaluation and correction`](docs/generic_recording_readiness_v01910_a4_review.md).
a4 requires confidence binding, preserves invalid-value data accounting and
hardens the same-PR runbook. Focused a4 GO and new-head CI remain pending.
No new command,
numeric archive, real fit, data migration or raw deletion is implemented.

**Historical checkpoint (2026-10-09):** PR #32 is merged as `85cd9d6`; Claude GO
and Python 3.10/3.12 CI passed. The one authorized pilot decode check completed,
exit 0: **36,032 EDP, 36,032 RLMB and 109,191 odometry messages** decoded and
reconciled, with all 103,409 inspected selected-chunk CRCs validated. Read the
[`accepted result`](docs/recording_decode_check_batch03_v0199_result.md) and
[`generic-pipeline continuation`](docs/generic_pipeline_continuation_20261009.md).
Reusable registration/inventory/selected decoding now work on this supported
30 GB file; a generic numeric residual exporter and raw retirement are unfinished.
H100 pairs/features/sequences are unassessed, not zero. Do not repeat the
completed pilot commands. Next review the narrow bounded semantic/geometry
contract; no target/topology/reference adoption, real fit or deletion follows.

**Historical checkpoint (2026-10-08, decoder prepared):** PR #31 is merged as `05e0c71` and the
pilot's metadata inventory completed with exit 0. The next generic stage,
`recording_ingestion decode-check`, is prepared for implementation review:
explicit selected Protobuf streams, disk-backed index ordering, selected
chunk CRC coverage and advertised/decoded count reconciliation. It creates
no geometry, residuals or models. A synthetic 116,243-chunk memory check
passes; the real 30 GB pilot still has no completed decoding result. Read the
complete [`apply/test/PR/Claude/run instructions`](docs/generic_recording_decode_check_runbook_v0199.md),
[`decoding contract`](docs/generic_recording_decode_check_v0199.md) and
[`accepted inventory result`](docs/recording_inventory_batch03_v0198_result.md).
Review GO and Python 3.10/3.12 CI precede merge and one new private check.

**Historical checkpoint (2026-10-08, inventory implementation):** PR #30 is merged as `c8a7572`; final
review GO and Python 3.10/3.12 CI passed. Generic intake resumes with a new
registered-file `inventory` command: every summary topic/schema/count,
streamed chunk-index aggregates and nonzero summary CRC checks, without
payload decoding. Prepare/register/readiness stay reusable; a generic numeric
export, real fits and raw retirement are still later stages. The 30 GB pilot
has no completed decode result; old step 6 remains deferred. See the complete
[`apply/test/PR/review/pilot runbook`](docs/generic_recording_inventory_runbook_v0198.md),
[`inventory contract`](docs/generic_recording_inventory_v0198.md), and
[`post-merge evidence checkpoint`](docs/reference_evidence_checkpoint_20261008.md).

**Historical checkpoint (2026-10-04):** PR #30's original `cf2ae29` has Claude
GO/zero blockers and verified passing Python 3.10/3.12 CI (579 tests/two
existing skips). Returned metadata exposes EDP/RLMB/pose/foresight schemas;
advertised counts do not establish residual feasibility. Reported BMW source
shows shared map/pose dependencies and mode-dependent covariance/epoch
caveats. Foresight plus pose is not adopted as better independent truth.
**Old runbook step 6 remains deferred.** The docs-only same-PR closure and
focused next tasks are in the
[`complete follow-up runbook`](docs/reference_evidence_followup_runbook_20261004.md),
[`evidence reconciliation`](docs/reference_evidence_reconciliation_20261004.md)
and [`draft native-audit proposal`](docs/reference_native_structure_audit_proposal_20261004.md).
New-head delta GO/CI precede merge. No new decoder, residuals, covariance
propagation, all-topology export, fit or raw deletion follows from these files.

**Historical checkpoint (2026-10-03):** PR #29 merged as `fc6d5ff`, with the CRC
correction and final-head Python 3.10/3.12 CI. The post-merge 56 focused tests
passed. The private successor stopped **before hashing/decoding**, exit 2:
4.5 GiB available RAM < 6 GiB; disk free 53 GiB passed. No new report/pair
finding exists. Preserve the old ZstdError result. The new priority is a
**prospective all-topology EDP/reference study**, informed by the owner's
road-team discussion of map preference. Investigate position-on-map pose
covariance and foresight schemas/provenance before choosing a reference;
existing SENSOR-only targets/features remain unchanged. No new decoder,
residual archive or fit is implemented. Read the
[`investigation`](docs/reference_redesign_investigation_20261003.md),
[`preflight result`](docs/recording_ingestion_batch03_v0197_preflight_stop.md)
and [`complete commands/source prompts`](docs/reference_redesign_runbook_20261003.md).

**Historical checkpoint (2026-10-02, PR #29 review):** Claude GO has zero blockers
at `33f9542`; Python 3.10/3.12 CI passes there (576 tests, two skips).
The same-PR R1 delta enables stored chunk CRC checks for readiness after a
synthetic bit flip silently changed valid payload values. Valid inputs retain
their scientific results; failed checks publish null counts. Local validation:
579 tests (577 pass, two skips), 56 focused passes. Delta review/CI at the new
head precede merge and the one private successor. Read the complete
[`CRC delta runbook`](docs/bounded_storage_reader_crc_runbook_v0197.md).

**Earlier checkpoint (2026-10-02):** PR #28 is merged at `8d55edf` after
exact-head GO and passing Python 3.10/3.12 CI. The first 30 GB pilot audit is
**inconclusive (`ZstdError`)**, with null decoded counts, not zero pairs.
Its index advertises EDP, RLMB and odometry within the existing limits.
The v0.19.7 correction replaces an upstream storage-order payload queue with
one-chunk iteration and adds safe failure context plus a preserved-report
successor gate. Locally, 576 tests run (574 pass, two existing skips).
New-head corrective review and CI are pending before one private successor;
no residual archive, fit, outing role or deletion is authorized yet. Read the
[`result`](docs/recording_ingestion_batch03_v0196_result.md),
[`correction contract`](docs/bounded_storage_reader_v0197.md) and complete
[`apply/test/PR/review/run instructions`](docs/bounded_storage_reader_runbook_v0197.md).

**Historical checkpoint (2026-10-01):** PR #27 merged as `d03f776`; final-head
Python 3.10/3.12 CI and the C1 delta review passed. Both flow modes remain
synthetic-only. The new v0.19.6 branch implements reusable development-only
MCAP declaration, registration and bounded EDP/RLMB/causal-input readiness.
It accepts explicitly listed new files without changing the pinned batch02
workflows. No new private result, residual archive, model fit, outing lock or
raw deletion follows yet. For exact paths, PR/review steps and the new 30 GB
pilot commands, read the complete
[`v0.19.6 runbook`](docs/generic_recording_ingestion_runbook_v0196.md) and
[`scientific contract`](docs/generic_recording_ingestion_v0196.md).

**Historical checkpoint (2026-09-30):** PR #27 is open and unmerged. Claude
gave synthetic-scope GO with zero blockers at `08cdfdf`; GitHub Actions run
`36692825235` passed Python 3.10 and 3.12. A carried-forward finding C1
showed that floating-point rounding can give an exactly constant decimal
column a tiny positive standard deviation. The narrow follow-up detects
exact row equality and sets its mean to the recorded constant and scale to
one; genuinely varying columns keep their fitted statistics. Three new
regressions raise the suite to 526 tests. Apply this correction in PR #27
and require delta review plus CI on the new head before merging. Both flow
modes remain synthetic-only; the independent-data and real-fit gates stand.
See [`docs/current_status.md`](docs/current_status.md) and
[`docs/flow_matching_synthetic_contract_v0195.md`](docs/flow_matching_synthetic_contract_v0195.md).

**Historical checkpoint (2026-09-29):** PR #26 merged at `6d00ab8` after
focused review GO; final-head Python 3.10/3.12 CI passed at `b24d411`.
The v0.19.5 branch hardens the two existing synthetic-only flow fields:
it validates constructed model state, pairs training bridge draws across
modes with independent random streams, and checks Euler step halving on
learned synthetic fields. This changes no real-data fit or independent-outing
gate. See [`docs/flow_matching_synthetic_contract_v0195.md`](docs/flow_matching_synthetic_contract_v0195.md)
and [`docs/current_status.md`](docs/current_status.md).

**Historical PR #26 corrective checkpoint (2026-09-29):** Independent review gave GO
with zero blockers at `0dce87e`; GitHub Actions run `36575095341` passed both
Python 3.10 and 3.12 there. A material nonblocking finding showed that the
synthetic learner could ignore tiny but varying curvature features because of
an absolute normalization floor. A narrow follow-up commit preserves every
positive fitted standard deviation, validates deterministic seeds and pins
conditioned-offset training features in a regression test. Review and both CI
jobs must pass again on the **new pushed PR head** before merge. See
[`docs/current_status.md`](docs/current_status.md).

**Current checkpoint (2026-09-27):** PR #25 merged at `7a98804` after
independent re-review GO and Python 3.10/3.12 CI passed on final head
`ccac468`. The new v0.19.4 branch adds trainable **unconditional** and
**conditional** synthetic-only flow fields and free-running physical-unit
sampling. It does not fit batch02, open its final cohort or claim measured
performance. See [`docs/flow_matching_dual_synthetic_v0194.md`](docs/flow_matching_dual_synthetic_v0194.md).

**Historical pre-merge review checkpoint (2026-09-27):** PR #25 was open. Claude's
independent review of `df91ee8` returned GO for archive validation and
synthetic flow math, with zero blockers and a recommended hash/parse race
correction. The narrow correction and synthetic regression are prepared on
the exact reviewed head; they need focused re-review and Python 3.10/3.12 CI
at the final PR head before merge. No training or private rerun follows.
Read [`docs/current_status.md`](docs/current_status.md) for the gate.

**Historical checkpoint (2026-09-25):** PR #24 is merged at `95745ea`.
The v0.19.3 branch adds an exact, read-only validator for its published batch02
archive and synthetic conditional flow-matching bridge and free-running
sampling math. No fitted flow, outing lock or new performance result exists.
The 134 complete-condition rows are short and heavily concentrated in one
technical recording; a same-row, physically grouped comparison needs a
separately reviewed protocol and more independently identified outings. See
[`docs/flow_matching_foundation_v0193.md`](docs/flow_matching_foundation_v0193.md)
and [`docs/current_status.md`](docs/current_status.md).

**Historical checkpoint (2026-09-25):** PR #24 has focused review GO and passing
Python 3.10/3.12 CI. Its one private batch02 extraction is reconciled: 376
finite EDP/RLMB H100 pseudo-residuals, of which 134 have all six recorded-causal
conditions. The complete subset has 26 short file-local sequences, at most
10 frames / ~0.9 s, concentrated in one technical recording. This supports
an exploratory archive, not a defensible new temporal-model comparison or a
final independent-outing cohort. See
[`docs/exploratory_residuals_batch02_v0192_result.md`](docs/exploratory_residuals_batch02_v0192_result.md)
and [`docs/current_status.md`](docs/current_status.md). Apply the documentation
closure in the existing PR #24 and merge after new-head CI; do not rerun the
private extraction or fit a model on its own authority.

**Historical checkpoint (2026-09-24):** PR #23 and its result closure are merged
at `49ca002`; final-head Python 3.10/3.12 CI passed. The next bounded exploratory
EDP/RLMB extractor is implemented for review. It preserves H100 projection and
all prior counts/diagnostics, exports geometric residuals separately from rows
with all six recorded-causal conditions, and records file-local sequences.
The speed check rejects contributing future-state or late-log odometry without
changing the old 50 ms arithmetic. Actual residual counts are not known yet;
376 remains the geometric upper bound. Focused implementation GO and normal CI
must precede one private extraction run. No model fit or final-outing admission.
See [`docs/current_status.md`](docs/current_status.md),
[`docs/exploratory_residuals_predeclaration.md`](docs/exploratory_residuals_predeclaration.md)
and [`docs/commands.md`](docs/commands.md). Direct LTSB work stays on hold.

**Historical checkpoint (2026-09-22):** PR #23 received implementation/scope **GO**,
zero blockers, and passed Python 3.10/3.12 CI. Its completed real diagnostic
preserves every pilot count: all 29,569 generic reference errors are empty
lane-segment lists; all 7,743 anchored H100 pairs, including 376 sensor-topology
EDP candidates, have exact source-time delta zero. These are geometric
candidates, not computed residuals or a training dataset. The next scoped
implementation should check causal features and contiguous support, then export
exploratory EDP/RLMB pseudo-residuals. Direct LTSB work remains on hold.
See [`docs/current_status.md`](docs/current_status.md) and
[`docs/recording_pair_diagnostics_batch02_result.md`](docs/recording_pair_diagnostics_batch02_result.md)
for the evidence and closure/merge instructions. PR #22 is merged; PR #23 is
open. Do not repeat either completed diagnostic or infer independent outings.

**Historical checkpoint (2026-09-21):** PR #22 received implementation/scope **GO**,
zero blockers, and passed Python 3.10/3.12 CI; it remains open and unmerged.
The batch02 EDP/RLMB pilot completed: 7,743 H100/anchor candidates, including
376 with the required EDP sensor-topology label. These are geometric candidates,
not computed residuals or eligible independent outings. Generic reference
conversion failures and unreported timestamp offsets need a narrow follow-up
before residual extraction. See
[`docs/recording_pair_feasibility_batch02_result.md`](docs/recording_pair_feasibility_batch02_result.md)
and [`docs/current_status.md`](docs/current_status.md).
Session provenance remains unavailable. The preparation and metadata requests
below are historical; do not repeat the completed pilot or fill unknown facts.

**Historical checkpoint:** PR #21 received focused **GO with zero blockers**;
Python 3.10/3.12 CI passes. It is ready for the user's merge and was still
unmerged at the 2026-09-19 check. The four-file batch02 registration is reconciled.
The summaries advertise 57,256 messages each for EDP, RLMB, sensor/map
topology and sensor lane markings, plus odometry. The session manifest is
still an unfilled draft, so outing identity and eligibility remain unknown.
A narrow canonical timestamp-pairing optimization is accepted;
438 tests pass with two expected skips. Whole-file geometry memory still
needs assessment before a private intake. See
[`docs/independent_outing_batch02_registration_result.md`](docs/independent_outing_batch02_registration_result.md)
and [`docs/current_status.md`](docs/current_status.md) for the evidence and
single-PR handoff. For the next summary-time/RAM command and how to obtain
truthful acquisition/session declarations, see
[`docs/independent_outing_batch02_session_context.md`](docs/independent_outing_batch02_session_context.md).
Do not repeat the completed registration command below.

**Historical 2026-09-19 arrival preparation:** four new drives are reported, each in one large
MCAP. Start with
[`docs/independent_outing_batch02_arrival.md`](docs/independent_outing_batch02_arrival.md)
for the dedicated batch02 directory, private session declarations and existing
summary-only topic inventory. The earlier timestamp correction is already
pushed at `ca6b154`; do not apply it twice. Topic counts will inform the
whole-file memory/pairing assessment before a payload run. Four files are not
yet four eligible outings and cannot by themselves meet the seven-outing lock.
The historical status below remains evidence, not a command to rerun batch01.

Historical checkpoint (2026-09-18): PR #20 is merged at `1403927`. The new BMW
source inquiry reports configuration-dependent upstream tracking and
timestamp semantics. A documentation correction is prepared for focused
review; see
[`docs/bmw_sensor_topology_epoch_evidence.md`](docs/bmw_sensor_topology_epoch_evidence.md).
Batch01 remains closed negative: 9,235 reference-ready messages and 17,087
numeric header-time pairs, but zero 100 m sensor chains and zero synchronized
candidates. The recording's actual build/configuration and physical-frame
specification are still missing. No new extraction code or horizon is chosen.
See
[`docs/sensor_topology_batch01_v0181_result.md`](docs/sensor_topology_batch01_v0181_result.md)
and [`docs/current_status.md`](docs/current_status.md) for exact evidence and
the next step. No further run or residual construction is authorized.

MPR is the canonical implementation repository for the thesis. LEEM may be
consulted as historical implementation evidence, but new data contracts,
models, evaluation logic, and thesis results belong here.

The completed v0.18.0/v0.18.1 investigation followed a prospective contract. A BMW
three-stage source trace found that `/adp/lane_topology_sensor_based` publishes
camera-derived boundaries in a map-influenced topology graph, not a direct
centreline, and did not establish physical frame equivalence with RLMB. The
frozen a3 review candidate therefore asks only whether strict camera-only
topology chains have at least 100 m observed span and are source-time-coavailable
with an independently H100-ready `/adp/road_lane_map_based` message in the closed
86-file batch01. The technical decoder questions and complete tracked paths
are closed. The BMW commit SHA was not captured and remains a documented
source-trace reproducibility limit, but no further BMW-source answer is needed.
Focused independent contract and v0.18.0 implementation reviews returned
`GO`. The one authorized private run preserved lineage and decoded both
streams, but exposed one exact reference-descriptor binding defect:
`RoadLaneSegment.id_` is `uint64`, while the reviewed synthetic fixture and
validator required `int64`. The narrow v0.18.1 correction changes only that
binding, gives readable reference structural drift its own failure code, and
extends the import-graph test through the runtime MCAP decoder. It received
focused corrective `GO`; the corrected real output is reconciled and has
independent real-output `GO`. The original
v0.18.0 output remains immutable evidence. No threshold or sensor rule changes;
the first run observed zero strict sensor chains reaching 100 m.
It performs no cross-topic coordinate comparison and exports no timestamps,
coordinates, residuals, features, sequences, models, planner values, or
figures. It cannot adopt the new target. See
[`docs/sensor_topology_feasibility_predeclaration.md`](docs/sensor_topology_feasibility_predeclaration.md)
and
[`docs/sensor_topology_reference_schema_amendment.md`](docs/sensor_topology_reference_schema_amendment.md),
plus
[`docs/bmw_sensor_topology_source_evidence.md`](docs/bmw_sensor_topology_source_evidence.md).
The synthetic implementation boundary, verification record, and next-agent
checklist are in
[`docs/sensor_topology_feasibility_implementation_notes.md`](docs/sensor_topology_feasibility_implementation_notes.md).

For a meeting-ready, output-driven comparison of the Gaussian, autoregressive,
and latent-state results—including the plotting command, four common metrics,
model-by-model conclusion, and scientific limits—see
[`docs/model_comparison.md`](docs/model_comparison.md).

Version 0.17.1 retains the independently reviewed prospective independent-
outing intake and cohort lock and adds one narrowly pinned BMW EDP schema-v2
compatibility path. It recursively reconciles a private acquisition
manifest against newly acquired MCAP bytes, applies only the frozen raw,
topology, H100, six-input-availability, duration, and sequence-integrity gates,
and assigns content-hash-based development/final roles only when at least seven
new physical outings are eligible. The v2 path is admitted only when the
decoded message's own serialized file descriptor matches the reviewed exact
SHA-256; legacy descriptors remain structurally admitted only with an
explicitly true Boolean field 8. It exports no residual, condition, model, or
planner values. The first real one-outing v0.17.0 audit failed closed with no
role assignment; no successful v0.17 cohort lock exists yet.
The exact first-arrival procedure is frozen in
`docs/independent_outing_data_arrival_runbook.md`; its standalone standard-
library verifier independently reconciles preserved v0.17.0 and amended
v0.17.1 four-file outputs without decoding MCAP messages or writing output.

The 2026-09-06 arrival checkpoint must not be confused with the historical raw
corpora. MPR began with a ten-MCAP fixed cohort. The later accepted expanded
legacy lineage contains 67 MCAP files; a fresh read-only reconciliation found
all 67 accepted basenames, no duplicate basenames, no files outside that
lineage, and no SHA-256 mismatch. A separate new candidate set contains 86
MCAP chunks from one consecutively recorded physical outing, with no basename
or byte-content overlap against the legacy lineage.
Those 86 files are one candidate outing, not 86 independent outings. Filename
wall-clock time was confirmed as CEST and reconciled to internal UTC. No new-
outing residual, condition, model, planner, or figure has been inspected. The
real v0.17.0 audit exposed a BMW EDP schema-v2 transition, now recorded in
`docs/bmw_edp_schema_evidence.md`. Claude returned `GO` on the corrected narrow
v0.17.1 contract and implementation. The amended real run then decoded all
17,163 estimate messages and restored 5,289 H100-ready paths, but all 5,289
candidates were LANE_MAP and none was SENSOR_TOPOLOGY. The unchanged primary
gate therefore retained zero eligible frames and assigned no role. The
standalone verifier passed, Claude's final real-output review returned `GO`,
and the result is accepted as a negative technical audit—not a successful
cohort lock. Exact lineage, interpretation, and next acquisition steps are in
`docs/independent_outing_batch01_v0171_result.md` and
`docs/current_status.md`.

Version 0.16.2 adds the independently reviewed, lineage-locked A2/A3
cross-station structure audit. It consumes only the accepted generated
ensembles and reports complete
population covariance/correlation matrices, every station pair and separation,
and both pooled-frame and equal-sequence summaries. It is post-hoc descriptive
evidence with no interval, hypothesis test, decision gate, causal attribution,
planner execution, A4 arm, or final-model-selection claim.

Version 0.16.1 adds the independently reviewed unconditional-Gaussian A3
planner-transfer extension. It samples only the stored v0.14 all-clean
descriptive fit, executes only A3, and compares it with immutable accepted
v0.16 A1/A2 metrics under hard-pinned lineage and reporting rules. The real
run is complete and independently reproduced: both predeclared families pass,
with a mandatory length-dependent qualifier on the deviation result.

Version 0.16.0 adds the predeclared temporal-order planner sensitivity
experiment. It compares zero, within-sequence shuffled frozen-AR, and original
frozen-AR residual order with a propagated linearized error state. It does not
claim BMW-planner behavior, planner benefit, safety, or production readiness.
Singleton sequences are excluded and audited before sampling because temporal
propagation and within-sequence shuffling require at least two frames.

Version 0.12.1 completes the read-only expanded-corpus inventory before any
cross-MCAP sequence work. It recursively hashes and inspects every MCAP,
requires exact basename coverage from the private physical-drive map, audits
required topics and schemas, compares filename hints with internal timing, and
proposes only fail-closed continuous blocks. It does not edit the drive map,
join frames, tune a model, change the accepted v0.5 native-alignment target, or
add delta-t compensation as a model input. The accepted 67-file audit contains
eight verified continuous blocks, but no sequence is stitched in this change.

Version 0.5.2 restores the accepted v0.5.0 native spatial projection and
resampling as a reproducible exact-manifest workflow. Source-time delta is
retained only as diagnostic evidence; no odometry motion compensation or
numeric delta-time path movement is applied. The historical v0.5.0 ten-file
contract remains readable, while v0.5.1 remains an optional sensitivity audit
and is not accepted for model inputs.

Version 0.12.2 adds a read-only, complete-corpus EDP topology-semantics and
alignment-quality audit. It preserves the SENSOR_TOPOLOGY gate and does not
change eligibility, stitch MCAPs, export residuals/features, or train models.

Version 0.13.0 builds the expanded physical-unit sensor-topology profile and
sequential dataset. Model-profile eligibility requires accepted H100 native
alignment, the exact 21-station grid, valid estimator/map/estimate geometry,
finite six-feature values, and anchor distance at most 1.0 m. The geometric
gate is fixed before modeling; no heading gate, split selection, hyperparameter
choice, or model training is performed.

Version 0.13.1 preserves v0.13.0 as the fail-closed parity baseline and permits
only the frozen unsigned 50 ms odometry-displacement speed to use the accepted
immediately preceding MCAP. Same-drive continuity, odometry topic/schema,
strict timestamp order, interpolation tolerance, and no-extrapolation checks
must all pass. EDP paths, residuals, and the other five conditions remain
recording-local. No split, standardizer fit, hyperparameter choice, or model
training is performed.

Version 0.14.0 establishes the expanded-data modeling baseline. It converts the
accepted v0.13.1 archive to padded sequences without dropping frame provenance,
then evaluates unconditional and six-feature conditional Gaussians on four
leave-one-clean-recording-group-out folds. Those four groups are separated
portions of one longer same-day outing, not four independent journeys. Drives
005--008 remain supplementary.
The contract reports both frame-wise energy and a length-normalized energy score
on each complete `[time, 21]` sequence.

Version 0.15.0 evaluates a fixed two-state AIOHMM on exactly the v0.14 folds,
training-only transforms, samples, and metrics. It also corrects the generalized
EM implementation: reset frames are excluded from state-specific AR emissions,
and occupancy-safe backtracking prevents a decreasing M-step from being silently
accepted. The real expanded run reduces macro lag-one correlation error from
0.888345 to 0.018276, while frame energy, coverage, and normalized sequence
energy do not all beat the conditional Gaussian. All 15 fits touch both the
occupancy and maximum-AR constraints. The result is therefore a temporal
success but not full generative acceptance or journey-level validation.

Version 0.15.1 runs the exact one-state conditional-AR ablation. On the
reviewed private corpus, it beats the original two-state fit on all five
macro sample-based metrics and on sequence energy in three of four technical
groups. It does not beat the Gaussian baselines on every marginal metric, and
all fits reach the 0.98 AR ceiling. The safe conclusion is that autoregression
provides the temporal gain while the fitted latent switch has not earned its
additional complexity on this one-outing development corpus.

Version 0.15.2 removes the remaining convergence confound before any AR-boundary
experiment. It re-fits only the frozen two-state architecture, replacing the
legacy relative-total-likelihood stopping rule with an absolute improvement
threshold of `1e-3` standardized nats per training frame. Every other model,
fold, transform, restart, seed, sampling, and metric setting must match the
hash-verified v0.15.0 and v0.15.1 artifacts. This is a diagnostic correction,
not a hyperparameter sweep or new model family.

Version 0.15.3 performs the separate one-state AR-ceiling sensitivity. It
retains the reviewed 0.98 result and fits only the predeclared 0.99, 0.995,
and 0.999 candidates with identical data, folds, transforms, architecture,
fitting settings, seeds, samples, and metrics. The audit adds the previously
omitted unconditional Gaussian to a consolidated comparison with the
conditional Gaussian, corrected two-state AIOHMM, and all one-state
candidates. Any supported ceiling remains a within-outing development choice;
final selection still requires untouched independent outings.

Version 0.15.4 freezes one development-only residual generator for planner
experiments without refitting or claiming final model selection. It selects
0.99 as the smallest tested ceiling above the common interior optimum shared
by the 0.99, 0.995, and 0.999 fits. This is a structural release of the binding
0.98 cap, not a held-out performance selection: the failed strict v0.15.3 gate
and the reviewed 0.98 reference remain explicit. A second command consumes
physical six-feature condition sequences and exports deterministic,
free-running H100 residual samples in metres. It does not alter path geometry,
run a planner, or claim planner benefit.

Version 0.11.0 implements the second thesis model family: an autoregressive
input-output hidden Markov model (AIOHMM). It keeps the exact v0.9.0 sequences,
six-feature schema, physical-drive folds, training-only transforms, sampling
seeds, and v0.10.0 metrics. The fixed exploratory default has three latent
states, condition-dependent transitions, station-wise AR(1) emissions, and
training-pooled emission parameters plus pooled/shrunk state-specific
21-dimensional covariances. A state-independent training-only conditional
Gaussian marginal supplies the reset distribution at each sequence start.
Multiple deterministic
restarts are selected by training likelihood only; held-out drives do not select
the state count, restart, transform, or any hyperparameter. State occupancy,
transition behavior, dwell estimates, AR coefficients, convergence, and restart
stability are explicit outputs. State labels are diagnostics, not physical
driving classes.

Version 0.10.0 implements the conditional Gaussian under the shared sequence
interface. It is deliberately a temporal null: active frames are fitted with a
linear conditional mean and spatial 21-dimensional covariance, but emissions
remain conditionally independent across time. The workflow evaluates exact
leave-one-physical-drive-out v0.9.0 folds and adds sample-based energy score,
marginal coverage, and lag-one correlation diagnostics that can also be used
for AIOHMM and RC-GAN.

Version 0.9.0 introduces the shared sequence contract required by all three
thesis model families: conditional Gaussian, AIOHMM, and RC-GAN. It converts
the frozen v0.8.0 H100 cohort into recording-local contiguous sequences,
splitting at missing pair indices or source-time gaps. It writes padded
`[sequence, time, feature]` conditions, padded
`[sequence, time, station]` residuals, explicit masks and lengths, exact
provenance, leave-one-physical-drive-out folds, and standardizers fitted on
training drives only. It does not train or select a new model.

Version 0.8.0 freezes the reviewed complete-feature cohort and performs the
first conditional-model comparison. It fits a six-feature linear conditional
mean with one fixed 21-dimensional Gaussian covariance and compares it with an
unconditional Gaussian refitted on the identical rows and identical
leave-one-physical-drive-out folds. Feature standardization is fitted inside
each training fold. The final all-row conditional model is fitted only after
evaluation, and the outputs report a negative result without promoting the
conditional model when held-out likelihood or RMSE does not improve.

Version 0.7.2 handles repeated odometry state timestamps without making an
arbitrary message-order choice. Duplicate groups are coalesced only when every
rear-axle pose is exactly identical. A group with conflicting position or yaw
is entirely discarded, and all duplicate, conflict, discard, and multiplicity
counts are retained in the audit outputs.

Version 0.7.1 keeps the fail-closed prediction-time feature audit and requires
an explicit speed contract. The original signed longitudinal signal remains
available as one mode. A second mode derives unsigned rear-axle speed from
odometry displacement between independently interpolated poses at the EDP
source epoch and exactly 50 ms earlier. Neither mode extrapolates or crosses an
MCAP boundary, and the output preserves the interpolation evidence.

Version 0.7.0 introduced the feature audit before any conditional model is
fitted. It matches each canonical residual vector to its original
recording-local EDP message, derives H100 curvature from the selected estimate,
and maps native 5 m KEEP_LANE confidence buckets to ego-relative bins without
padding or extrapolation.

Version 0.6.1 adds a fail-closed adequacy diagnostic for the v0.6.0
unconditional Gaussian. It recomputes every prediction by leaving out the
complete physical drive, then examines marginal coverage, tail shape, normal
Q–Q behavior, and multivariate Mahalanobis calibration. It does not treat the
1,777 sequential pairs as independent samples and does not apply a post-hoc
pass/fail threshold.

Version 0.6.0 freezes the accepted v0.5.0 complete H100 cohort as a canonical
21-dimensional residual-vector dataset and adds the first current statistical
baseline: one unconditional multivariate Gaussian. Evaluation holds out each
physical drive in turn; the final descriptive model is fitted on all vectors
only after the two held-out folds are evaluated.

Version 0.4.5 adds a corpus-level diagnostic over the validated v0.4.4
single-recording pipeline. It processes each MCAP independently, preserves
complete-stream timestamp pairing, and aggregates fixed complete cohorts at
0--60 m and 0--100 m. Per-drive and overall statistics are recomputed from the
underlying pair/station rows; recording medians are never averaged together.

Version 0.5.1 remains a separate optional RLMB motion-alignment sensitivity
audit. Its exploratory ten-recording run is not a prerequisite for v0.6.0:
the approximately 23.5 ms median source-time mismatch is retained as a
documented modelling limitation instead of blocking residual export.

The v0.4.4 geometry behavior remains unchanged. It extends the RLMB
pseudo-reference from the metadata-confirmed ego
segment by following only unique, explicit `successor_lane_segment_indices`.
Every junction must pass declared endpoint-gap and tangent-continuity limits.
The builder stops before branches, cycles, missing geometry, or discontinuous
junctions; it never chooses a nearby lane by distance.

The pairing audit now reports a primary 0–60 m diagnostic separately from the
full 0–100 m horizon. A pair may therefore remain useful for the conservative
near-horizon analysis even when the far horizon is unavailable. This does not
permit extrapolation and does not promote RLMB to physical ground truth.

The pairing and reference diagnostics now use `curvature_rate` as the
provisional reconstruction because this interpretation preserves retained
geometry across the observed rollovers. This is empirical evidence, not
official confirmation of the production field semantics. The transition audit
continues to export both `curvature_rate` and `curvature_delta` results.

The command still reconstructs the estimated `KEEP_LANE` spline and the
metadata-confirmed ego path from `/adp/road_lane_map_based`, places station zero
at each curve's ego-origin footpoint, and creates raw overlay diagnostics.

It does not promote the map signal to physical ground truth and does not export
a model-training residual dataset. The earlier implementation that treated
`ego_lane_path` as provisional ground truth remains withdrawn.

The thesis scope is fixed:

> **How wrong is the lane estimate likely to be under this situation?**

The target remains the signed lateral lane-estimation error along the normal of
a validated lane-reference path. The realised human-driven trajectory is not
substituted for the lane reference.

## Signal roles

| Object | v0.4.5 role |
|---|---|
| Estimated drive path | Lane estimate being evaluated |
| Same-estimator debug path | Spline-semantic oracle only |
| Direct map-lane geometry | Primary pseudo-reference candidate |
| Stable pose + `distance_to_centerline` | Independent reconstruction candidate |
| Future vehicle positions | Diagnostic realised trajectory only |
| Fused ego-lane path | Operational comparator only |
| Planar odometry | RLMB-to-EDP ego-frame compensation and audit evidence |
| GNSS, 6-DoF odometry, transforms | Additional pose/frame validation support |

No single MCAP topic is assumed to be physical ground truth. The v0.6.0 vectors
are EDP disagreement against the best available RLMB pseudo-reference; they
must not be described as independent physical ground-truth errors.

## EDP candidate-transition audit

Run this diagnostic on the second MCAP first, because its corrected pairing
audit showed clear EDP geometry regimes:

```bash
python -m lane_residuals.edp_transition_audit_cli \
  "data/raw/mcap/one_recording.mcap" \
  --output-directory "outputs/diagnostics/validation/edp_transition_audit"
```

The default run automatically detects all rollovers in the output tables and
plots up to four evenly distributed rollover windows. Detection does not use a
curve-jump threshold or interval-count change. It requires a unique longest
ordered match between a rebased previous boundary suffix and the current
boundary prefix, with at least three matched boundaries spanning at least 50 m.
Ties and insufficient overlap remain explicitly unassessed.

To reproduce the windows identified in the second audited MCAP, specify their
EDP message indices explicitly:

```bash
python -m lane_residuals.edp_transition_audit_cli \
  "data/raw/mcap/one_recording.mcap" \
  --transition-centers 92 113 133 153 172 190 208 227 247 \
  --transition-window-radius 3 \
  --output-directory "outputs/diagnostics/validation/edp_transition_audit_explicit"
```

The command writes:

| File | Purpose |
|---|---|
| `edp_message_inventory.csv` | Every EDP message and its exact KEEP_LANE selection state |
| `edp_candidate_inventory.csv` | Every candidate, literal metadata, confidence values, topology IDs, and raw spline parameters |
| `edp_candidate_geometry.csv` | Every reconstructable candidate sampled under both spline hypotheses |
| `edp_selected_transitions.csv` | Rollover status, station shift, boundary evidence, valid same-station metrics, and shift-aware metrics for both hypotheses |
| `edp_transition_windows.png` | All candidate curves around each ranked or explicit transition center |
| `edp_transition_metrics.png` | Transition metrics across the complete recording under both hypotheses |
| `edp_transition_summary.json` | Counts, ranked centers, assumptions, and the next scientific decision |

`path_index` is message-local and is never presented as a stable identity.
`lane_topology_ids` are exported literally as the only confirmed identity-like
metadata. The lane-role enum is exported literally; no separate
driving-intention field is claimed. All outputs contain BMW-derived raw values
and must remain private.

At a detected rollover, these fields are intentionally empty because equal
numeric native stations no longer denote the retained path portion:

- `station_zero_position_jump_m`
- `endpoint_position_jump_m`
- `sampled_position_rms_m`
- `rigid_normalized_shape_rms_m`

Use `station_shift_m` and `shift_aware_shape_rms_m` for the internal rollover
continuity diagnostic. Rigid normalization removes translation and heading
between the two EDP representations; therefore this metric is not a physical
lane-estimation error.

## One-file EDP–RLMB pairing audit

Start with one representative MCAP and plot at most 20 evenly distributed
diagnostic-ready pairs:

```powershell
python -m lane_residuals.pairing_audit_cli `
  ".\data\raw\mcap\one_recording.mcap" `
  --max-pairs 20 `
  --output-directory ".\outputs\diagnostics\validation\pairing_audit"
```

No timestamp validity threshold is applied by default because no production
synchronization tolerance has been proven. If a tolerance is later justified
before viewing the confirmatory result, pass it explicitly:

```powershell
--maximum-pair-delta-ms <predeclared_value>
```

The command writes:

| File | Purpose |
|---|---|
| `message_inventory.csv` | Every EDP/RLMB message, timestamp state, geometry state, failure code, and temporal association |
| `rlmb_chain_audit.csv` | Exact RLMB segment indices/IDs, junction checks, forward coverage, and fail-closed stop reason per map message |
| `pairing_overlays.png` | Raw EDP/RLMB overlays, ego origin, footpoints, and 0–100 m stations |
| `pairing_lateral_zoom.png` | Per-pair signed lateral disagreement with the primary 0–60 m region highlighted |
| `diagnostic_station_profiles.png` | Station-wise median, 5–95% band, RMS, and available pair count |
| `pairing_audit.csv` | Every accepted mutual-nearest temporal pair, including pairs whose geometry is invalid |
| `diagnostic_disagreement.csv` | Available reference-normal disagreement at 5 m stations, with primary/full-horizon availability flags; explicitly not thesis labels |
| `pairing_summary.json` | Counts, extraction failures, aggregate offsets, and scientific limitations |

`--max-pairs` limits only the number of overlay panels. It does not truncate
`message_inventory.csv`, `pairing_audit.csv`, or the diagnostic station rows.
Equal-distance timestamp ties and one-sided nearest candidates remain unmatched.
When `--maximum-pair-delta-ms` is supplied, candidates outside that predeclared
gate also remain unmatched and are reported in the inventory.

The audit uses geometric arc length independently for each curve. It projects
`(0,0)` onto both curves and evaluates station `d` at
`s_ego_footpoint + d`; native spline or map station origins are never assumed
to coincide. A reversed vertex order is normalized toward positive vehicle x
and recorded explicitly. No rigid alignment or timestamp motion compensation
is applied, because either would hide the frame mismatch this audit is intended
to reveal. EDP geometry uses the provisional `curvature_rate` reconstruction;
the summary records that its official interface meaning remains unconfirmed.

RLMB chaining is topology-first. It starts from exactly one
metadata-confirmed ego drive path and follows a successor only when the current
segment has exactly one explicit successor. The default safety limits are 16
segments, a 1.0 m endpoint gap, and a 30 degree tangent discontinuity. They can
be changed explicitly with `--map-max-segments`,
`--map-max-junction-gap-m`, and `--map-max-junction-heading-deg`; any change
must be reported with the experiment.

## Expanded-corpus continuity audit

Before extending the recording-local v0.9 sequence contract, update the
ignored private map so every recursively discovered MCAP basename occurs
exactly once. Several consecutive chunks may intentionally share a label when
the label denotes one physical session. Labels must come from external session
knowledge; filenames, wall-clock hints, and `MCAP_######` identifiers are never
used to assign a drive.

```bash
python -m lane_residuals.cli.corpus_inventory \
  "data/raw/mcap" \
  --drive-map "config/private/mcap_sessions.private.json" \
  --output-directory \
  "outputs/diagnostics/data/expanded_corpus_inventory_v0121"
```

The command writes six private outputs: `mcap_inventory.csv`,
`topic_compatibility.csv`, `recording_continuity.csv`,
`proposed_session_groups.json`, `corpus_inventory_summary.json`, and
`corpus_inventory_diagnostics.png`. Exit code 3 means the reports were written
but exact coverage or file usability failed. An edge is a stitch candidate
only when both files have the same explicit drive label, the next internal
MCAP start is at or after the previous internal end, relevant source time
increases strictly, the estimate-source gap is positive and no larger than
200 ms, and all required topic/schema signatures agree. Equal internal
endpoints are valid touching boundaries. Overlaps,
resets, missing evidence, unreadable/empty/duplicate files, and topic/schema
failures remain explicit exclusions. Filename timing and identifier jumps such
as `000307 -> 000398` are diagnostic flags, not identity evidence or automatic
continuity rejections.

This audit does not implement cross-MCAP sequence stitching. Its accepted next
step is the v0.5.2 native projection-alignment phase below. Any later sequence
contract must consume only reviewed stitchable edges, retain every frame's
original `recording_id`, preserve the native-alignment target, and avoid
delta-t compensation as a model feature.

## Ten-MCAP fixed-cohort batch diagnostic

Create a private grouping map whose keys exactly match the ten MCAP basenames.
Files from the same physical recording session must use the same label. The
accepted v0.4.5 batch used `mcap_sessions.private.json` through the historical
`--drive-map` flag; labels are still replaced with opaque `drive_###`
identifiers in aggregate outputs. The three-entry
`mcap_drives.private.example.json` is only a format example and is not suitable
for this corpus.

```bash
cp config/examples/mcap_sessions.private.example.json \
  config/private/mcap_sessions.private.json
```

Run the corpus audit from a new, empty output directory:

```bash
python -m lane_residuals.batch_pairing_audit_cli \
  "data/raw/mcap" \
  --drive-map "config/private/mcap_sessions.private.json" \
  --expected-file-count 10 \
  --max-pairs-per-recording 6 \
  --output-directory "outputs/diagnostics/validation/pairing_batch_v045"
```

Do not pass a timestamp gate or an outcome-tail threshold on the first
exploratory corpus run. If a physically justified threshold is later declared
before a confirmatory run, use `--primary-tail-threshold-m` and/or
`--full-tail-threshold-m`. When these are omitted, outcome-tail flags remain
empty instead of being defined circularly from the same observed distribution.

The batch command writes every existing one-file audit under
`recordings/recording_###/` plus:

| File | Purpose |
|---|---|
| `batch_manifest.json` | Exact corpus resolution, opaque drive assignment, per-recording status, failures, and completeness blockers |
| `recording_summary.csv` | One row per requested recording, including failed recordings and denominator-labelled H60/H100 metrics |
| `scope_horizon_metrics.csv` | Recording-, drive-, and corpus-level fixed-cohort metrics for H60 and H100 |
| `scope_station_metrics.csv` | Fixed-cohort station mean, RMS, median, 5th/95th percentiles, and constant pair denominator |
| `rlmb_chain_summary.json` | Coverage, multi-segment use, termination reasons, reciprocity, junction gaps, and junction headings by scope |
| `temporal_tail_events.csv` | Every temporal pair with relative time, H60/H100 eligibility and optional predeclared outcome-tail flags |
| `fixed_cohort_station_profiles.png` | Overall H60/H100 profiles without distance-dependent cohort shrinkage |
| `recording_horizon_summary.png` | Recording-level median per-pair RMS comparison |
| `temporal_diagnostic_events.png` | Drive-relative H60/H100 RMS timelines |
| `batch_summary.json` | Corpus reconciliation, overlap checks, pooled descriptive metrics, limitations, and next decision |

Canonical H60 always means the 13 stations `0, 5, ..., 60 m`; H100 always
means the 21 stations `0, 5, ..., 100 m`. A pair enters a horizon only when all
of its stations are available, so every station in that horizon has the same
pair count. H100 is always a subset of H60.

Timestamp pairing never crosses MCAP boundaries. Drive grouping comes only
from the exact private map, never from filenames or observed outcomes. Source
time overlap between chunks is reported as an incompleteness blocker rather
than silently deduplicated. Exit code `0` means a complete diagnostic run,
`3` means the outputs were written but the corpus is incomplete, and `2` means
invalid configuration or a global execution error.

These remain BMW-derived pseudo-residual diagnostics. They are not independent
samples, physical ground-truth lane errors, or a model-training dataset.

## Accepted native projection-alignment validation

v0.5.2 restores the accepted v0.5.0 spatial target over an arbitrary positive
exact manifest. Each MCAP is decoded and paired independently using complete-
stream mutual-nearest source timestamps. No timestamp gate is applied by
default. The signed source delta is reported but never used to translate,
rotate, extrapolate, or otherwise move either path.

EDP station zero is projected onto the native paired RLMB path. That projected
RLMB station becomes aligned zero, and both paths are sampled at equal forward
arc-length offsets. RLMB remains the best available pseudo-reference rather
than physical ground truth. H100 eligibility is a subset of H60, and only
complete 21-station H100 rows are model-eligible.

```bash
python -m lane_residuals.cli.projection_alignment_batch \
  "data/raw/mcap" \
  --drive-map "config/private/mcap_sessions.private.json" \
  --corpus-inventory-directory \
  "outputs/diagnostics/data/expanded_corpus_inventory_v0121" \
  --expected-file-count 67 \
  --output-directory \
  "outputs/diagnostics/validation/reference_alignment_batch_v052_expanded"
```

The workflow hashes the exact private map, the accepted corpus summary,
continuity edges, proposed session groups, and all generated batch-level
outputs. It performs no cross-MCAP pairing, residual export, feature
extraction, sequence construction, or model training.

## EDP topology semantics and alignment-quality audit

```bash
python -m lane_residuals.cli.topology_semantics_audit \
  "data/raw/mcap" \
  --drive-map "config/private/mcap_sessions.private.json" \
  --corpus-inventory-directory \
  "outputs/diagnostics/data/expanded_corpus_inventory_v0121" \
  --alignment-directory \
  "outputs/diagnostics/validation/reference_alignment_batch_v052_expanded" \
  --expected-file-count 67 \
  --output-directory \
  "outputs/diagnostics/validation/topology_semantics_alignment_quality_v0122"
```

Every EDP message retains its raw-wire enum value, embedded-descriptor enum
name, estimator/selection state, and v0.5.2 pair evidence. Within-MCAP and
within-session boundary transitions are explicit. Current H60-eligible anchor
distances above 1.0 m are listed without changing eligibility. Byte-identical
copies of all six accepted v0.12.1 inventory outputs are packaged under the
audit's `lineage/` directory and covered by SHA-256 provenance.

## Quality-gated expanded sequential dataset

```bash
python -m lane_residuals.cli.expanded_sequence_dataset \
  "data/raw/mcap" \
  --alignment-directory \
  "outputs/diagnostics/validation/reference_alignment_batch_v052_expanded" \
  --topology-audit-directory \
  "outputs/diagnostics/validation/topology_semantics_alignment_quality_v0122" \
  --expected-file-count 67 \
  --output-directory \
  "outputs/datasets/expanded_sensor_sequence_dataset_v0130"
```

The workflow retains tensors `[N,21]` and `[N,6]`, original timestamps and
recording/drive/MCAP identity, and a quality-gated physical-session sequence
identifier. An accepted MCAP boundary is stitched only when both immediate
endpoints are eligible sensor-topology profiles and the timestamp gap is
strictly positive and at most 200 ms. Lane-map or ineligible intervals always
split sequences. Standardization metadata remains unfitted and explicitly
requires future training-drive-only fitting after split assignments are chosen.

The v0.13.0 output remains immutable reproducibility evidence. Build v0.13.1
with that directory as an explicit byte-parity baseline:

```bash
python -m lane_residuals.cli.expanded_sequence_dataset_v0131 \
  "data/raw/mcap" \
  --alignment-directory \
  "outputs/diagnostics/validation/reference_alignment_batch_v052_expanded" \
  --topology-audit-directory \
  "outputs/diagnostics/validation/topology_semantics_alignment_quality_v0122" \
  --v0130-directory \
  "outputs/datasets/expanded_sensor_sequence_dataset_v0130" \
  --expected-file-count 67 \
  --output-directory \
  "outputs/datasets/expanded_sensor_sequence_dataset_v0131"
```

Every boundary-derived speed records both contributing private MCAP basenames
and the exact odometry timestamps. A parity audit requires every pre-existing
v0.13.0 residual and six-feature row to remain byte-identical.

## Expanded clean-drive Gaussian re-baseline

Run v0.14.0 directly from the complete unchanged v0.13.1 directory:

```bash
python -m lane_residuals.cli.expanded_gaussian \
  "outputs/datasets/expanded_sensor_sequence_dataset_v0131" \
  --output-directory "outputs/models/expanded_gaussian_v0140"
```

The primary cohort is fixed to clean sensor-topology groups 001--004 (4,084
frames in 16 sequences). These labels are separated portions of one longer
same-day outing. Each fold holds out one complete technical group and fits the
six condition transforms and 21 target transforms only on the remaining three
groups. An unconditional Gaussian and the six-feature
linear conditional Gaussian then use identical rows, transformations, samples,
and metrics. Results are reported both pooled by frame and macro-averaged with
equal weight per held-out drive.

Drives 005--008 contain 518 mixed-source fragments. They are never used for
fit or primary comparison; models trained on all four clean development drives
evaluate them only as a supplementary transfer check. v0.14.0 performs no
random frame split, held-out hyperparameter search, or final model selection.
Its frozen fold/metric contract is the input policy for v0.15.0.

## Expanded clean-drive AIOHMM evaluation

Run v0.15.0 against the exact v0.14.0 output directory:

```bash
python -m lane_residuals.cli.expanded_aiohmm \
  "outputs/datasets/expanded_sensor_sequence_dataset_v0131" \
  --gaussian-directory "outputs/models/expanded_gaussian_v0140" \
  --output-directory "outputs/models/expanded_aiohmm_v0150"
```

The state count is fixed at two after the v0.11 three-state occupancy collapse;
the command rejects other values. Three deterministic same-architecture
restarts are selected by training likelihood only. Generalized EM excludes each
sequence reset from the state-specific AR M-step and uses a non-decreasing,
occupancy-safe backtracking step. Held-out drives never choose the restart,
state count, transform, or any model setting.

On the 4,084-frame clean primary cohort, the reviewed run has macro-drive RMSE
0.374542 m, frame energy 1.018113 m, normalized complete-sequence energy
0.286286 m, marginal 95% coverage 0.868940, and lag-one error 0.018276. The
conditional Gaussian values are 0.362535 m, 0.994829 m, 0.286028 m, 0.928183,
and 0.888345 respectively. The AIOHMM captures temporal persistence, but its
marginal calibration is worse and one selected fold fit reaches the constrained
optimization boundary. Every completed restart touches the configured occupancy
and maximum-AR boundaries. Complete-sequence energy favors the AIOHMM on three
of four technical groups, but the groups belong to one outing and the macro
difference is too small to support an independent-journey claim. The summary
consequently records
`temporal_dependence_improved_but_full_generative_acceptance_not_met`; this
negative/partial result must not be rewritten as a general AIOHMM win.

## One-state conditional-AR ablation

v0.15.1 isolates autoregression from latent switching without changing the
data or evaluation. Run it against the exact v0.14.0 and reviewed v0.15.0
directories:

```bash
python -m lane_residuals.cli.expanded_ar_ablation \
  "outputs/datasets/expanded_sensor_sequence_dataset_v0131" \
  --gaussian-directory "outputs/models/expanded_gaussian_v0140" \
  --aiohmm-directory "outputs/models/expanded_aiohmm_v0150_reviewed" \
  --output-directory "outputs/models/one_state_ar_v0151"
```

The one-state model is the exact v0.15 conditional AR emission with a trivial
single component: no latent switching exists. The workflow validates both
baseline directories and rejects changes to folds, transforms, seeds, sample
count, restart count, or any non-architectural model hyperparameter. Its
summary reports AR-versus-Gaussian and two-state-versus-one-state deltas with
negative values always meaning better. The result remains within-one-outing
development evidence and cannot authorize final model selection.

## Two-state convergence audit

v0.15.2 resolves the convergence-method confound before the separate AR-limit
sensitivity study. Run it against the exact v0.14.0, reviewed v0.15.0, and
reviewed v0.15.1 directories:

```bash
python -m lane_residuals.cli.expanded_aiohmm_convergence \
  "outputs/datasets/expanded_sensor_sequence_dataset_v0131" \
  --gaussian-directory "outputs/models/expanded_gaussian_v0140" \
  --aiohmm-directory "outputs/models/expanded_aiohmm_v0150_reviewed" \
  --one-state-ar-directory "outputs/models/one_state_ar_v0151" \
  --output-directory "outputs/models/two_state_convergence_v0152"
```

The command changes only the convergence criterion and its fixed threshold.
It records the selected-fit iteration and likelihood changes, re-evaluates all
predeclared held-out metrics, and reports corrected-two-state deltas against
both frozen models. It fails before creating output when a reference hash or
any non-convergence setting differs. The later AR-boundary sweep remains a
separate experiment so its effect cannot be confused with convergence.

## One-state AR-boundary sensitivity

v0.15.3 varies only the reviewed one-state model's stability ceiling. Run it
against the exact v0.14.0, v0.15.0, v0.15.1, and v0.15.2 directories:

```bash
python -m lane_residuals.cli.expanded_ar_boundary \
  "outputs/datasets/expanded_sensor_sequence_dataset_v0131" \
  --gaussian-directory "outputs/models/expanded_gaussian_v0140" \
  --aiohmm-directory "outputs/models/expanded_aiohmm_v0150_reviewed" \
  --one-state-ar-directory "outputs/models/one_state_ar_v0151" \
  --two-state-convergence-directory \
  "outputs/models/two_state_convergence_v0152" \
  --output-directory "outputs/models/one_state_ar_boundary_v0153"
```

The 0.98 baseline is hash-validated rather than re-fitted. The command fits
only 0.99, 0.995, and 0.999, records paired fold and station evidence, and
applies the predeclared conservative development checks. The recorded pooled
coverage hypothesis of approximately 0.918 is diagnostic only and is never an
acceptance target. The command does not authorize final model selection or a
planner-level claim.

## Development-model freeze and residual sampling

Freeze the reviewed 0.99 all-clean development fit from the complete v0.15.3
audit. The command validates every v0.15.1 and v0.15.3 source hash and never
fits a model:

```bash
python -m lane_residuals.cli.development_model_freeze \
  "outputs/models/one_state_ar_boundary_v0153" \
  --one-state-ar-directory "outputs/models/one_state_ar_v0151" \
  --output-directory "outputs/models/development_residual_model_v0154"
```

Prepare a condition archive with exact keys `conditions` (`[B,T,6]`, physical
units), `lengths` (`[B]`), unique `sequence_ids` (`[B]`), and `feature_names`
in the canonical schema-v1 order. Then generate physical residual sequences:

```bash
python -m lane_residuals.cli.development_residual_sampling \
  "outputs/models/development_residual_model_v0154/development_residual_model.json" \
  "outputs/planner/planner_condition_sequences.npz" \
  --sample-count 128 \
  --seed 20260826 \
  --output-directory "outputs/planner/residual_samples_v0154"
```

Each input sequence receives exactly one model reset and is then sampled
recursively from generated history. Padding remains zero. The resulting signed
offsets are consumed by the reproducible MPR-owned v0.16 reference planner.
That workflow validates their left-normal geometry and uses the equivalent
signed Frenet offset directly; it does not emulate the BMW planner. BMW
integration is a separate optional transfer-validation step.

## Reference-planner temporal-order sensitivity

The corrected v0.16 run evaluates 128 paired residual draws on 15 sequences
and 4,083 active frames. A1 time-shuffles each A2 draw within sequence, so both
arms retain the exact same multiset of H100 residual profiles and differ only
in temporal order. Relative to A1, A2 frozen order increases integrated
absolute lateral error by `0.176956 m s` and maximum absolute lateral error by
`0.012402 m`, while reducing the fixed-envelope violation fraction by
`0.093137`. All three predeclared paired-draw intervals exclude zero; final
absolute error and the rare 0.3 m exceedance metric are indeterminate.

This demonstrates temporal-order sensitivity for one fixed reference planner
within one outing. It is a trade between accumulated deviation and command
smoothness, not evidence of planner benefit, comfort, safety, BMW behavior, or
journey-level generalization. Exact results, artifact hashes, the rejected
pre-fix run, and the post-run amendment disclosure are recorded in
`docs/current_status.md` and `docs/reference_planner_predeclaration.md`.

## Unconditional-Gaussian planner transfer

v0.16.1 is a separate A3 extension. It samples the stored v0.14 all-clean
unconditional Gaussian at 128 independent draws, verifies that its physical
standardizer exactly matches the frozen v0.15.4 standardizer, records A3/A2
per-station marginal diagnostics, and executes only A3 through the unchanged
v0.16 planner. Accepted A1/A2 frame metrics remain immutable.

The primary A3-minus-A2 comparison uses p95 curvature rate, p95 lateral jerk,
mean absolute lateral error, and integrated absolute lateral error. Sequences
shorter than 20 frames are excluded only from the primary p95 macros and remain
in mandatory all-sequence robustness results. Independent two-sample bootstrap
intervals quantify generated-ensemble Monte Carlo uncertainty, while `k/N`
sign agreement describes cohort consistency without becoming another gate.

A3 changes marginal distribution, cross-station covariance, and temporal
structure simultaneously. It cannot replace v0.16's causal A2-minus-A1
temporal-order result and cannot support generalization, benefit, comfort,
safety, BMW-planner, or final-model-selection claims. The reviewed fixed
contract is in `docs/gaussian_planner_transfer_predeclaration.md`.

The 128-draw real run returns `full support` under the fixed rule. Relative to
A2, A3 is 11.5 times higher on both primary p95 smoothness metrics, with
12/12 eligible-sequence directional agreement. Equal-sequence mean absolute
lateral error is 16.2% lower and integrated absolute error is 5.2% lower, with
10/15 directional agreement on each.

The deviation half is length-dependent and must not be quoted without this
qualifier. The same five sequences reverse both deviation metrics; they contain
57.9% of active frames and rank 1st, 2nd, 6th, 7th, and 8th by length. Pooled-
frame mean absolute error remains 5.4% lower, so the sign survives frame
weighting but the magnitude falls to one third of the equal-sequence result.
All five reversals are among the eight longest sequences, including both
longest sequences. This diagnostic does not change the predeclared decision.

## A2/A3 cross-station structure audit

v0.16.2 reads the complete accepted A2 and A3 sample directories without
refitting, resampling, or running the planner. Exact filenames, SHA-256 values,
summary identities, H100 axes, BMW condition schema, zero padding, sample
counts, sequence identities, and standardizer equality are validated before an
output directory is created.

The audit uses population moments over every active generated profile and
repeats them separately within each sequence. It reports complete matrices,
all 210 unordered station pairs, all 20 station separations, the pooled mean
off-diagonal and adjacent correlations, and equal-sequence macro summaries.
The equal nominal profile counts are not treated as equal inferential precision:
A2 is serially dependent and sequence-reset, while A3 uses independent active
frames. No scalar effective sample size, p-value, interval, or decision gate is
reported.

Claude computed the closed statistic list before implementation, after the list
was fixed. The accepted-artifact execution is therefore a lineage-controlled
reproducibility run rather than a first look. The final review independently
regenerated both ensembles and reproduced all 42,378 matrix values within
`1.55e-15`; the implementation and five-file artifact are accepted.

Pooled mean off-diagonal correlation is `0.3830158618` for A2 and
`0.5335912782` for A3. Adjacent-station correlation is `0.7030729727` and
`0.9689050398`, respectively. A3 exceeds A2 for 182 of 210 dependent station
pairs and in all 15 sequence-wise direction tallies. These are descriptions of
the exact generated ensembles, not a causal explanation of the planner result
or a general model ranking. This completes current-ensemble diagnostics.

## Prospective independent-outing intake

v0.17.0 implements the reviewed outcome-blind intake and cohort-lock contract
without opening a new model or planner experiment. Before inspecting any new-
outing outcome, create the strict private manifest described in
`docs/independent_outing_intake_predeclaration.md`, close the acquisition batch,
copy and replace every placeholder in
`config/examples/independent_outings_v017.private.example.json`, and run:

```bash
python -m lane_residuals.cli.independent_outing_intake \
  "data/raw/new_independent_outings" \
  --acquisition-manifest \
  "config/private/independent_outings_v017.private.json" \
  --output-directory \
  "outputs/diagnostics/data/independent_outing_intake_v017"
```

The initial run must not include `--prior-successful-lock`. A declared,
independently reviewed supersession requires both the exact prior lock argument
and the paired manifest fields. Exit `0` means at least seven technically
eligible new outings were deterministically locked; exit `3` writes the same
complete four-file audit without assigning any roles; usage or lineage errors
exit `2` before the output directory is created. Every real manifest and output
remains private and outside Git. A successful lock still does not authorize
opening final-outing residuals or implementing the final comparison.

Follow `docs/independent_outing_data_arrival_runbook.md` for the exact initial
manifest, execution, independent-verification, packaging, and review sequence.
After intake, run `scripts/inspection/verify_v017_intake_bundle.py` before
sharing the four-file lock for review. The verifier intentionally supports the
initial lock only; a supersession first requires a dated reviewed amendment.

## Optional odometry-compensated reference-alignment validation

v0.5.1 implements an optional common-time geometry sensitivity. RLMB is transformed from its
pose-validity ego frame into the EDP geometry-frame proxy using
`/adp/odometry`. EDP station zero is then projected onto the transformed RLMB
path. That projected station becomes aligned zero, and RLMB is sampled at the
same forward offsets `0, 5, ..., 100 m` as EDP.

The EDP topic does not publish its actual odometry geometry epoch. The offline
proxy is therefore the last odometry message recorded at or before the EDP
MCAP log time. Every pair reports the selected odometry timestamp, log-time
lag, RLMB interpolation span, SE(2) transform, and geometry-epoch delta. The
proxy is fail-closed when its lag or interpolation bracket exceeds the declared
limits.

Run one MCAP into a new validation directory:

```bash
python -m lane_residuals.cli.alignment \
  "data/raw/mcap/one_recording.mcap" \
  --output-directory \
  "outputs/diagnostics/validation/reference_alignment_recording_001"
```

The command writes `alignment_pair_audit.csv`,
`alignment_station_comparison.csv`, `alignment_comparison.png`, and
`alignment_summary.json`. It compares native and aligned residuals while
retaining the signed timestamp delta and constant H60/H100 eligibility.

This is explicit rear-axle SE(2) motion compensation followed by spatial
projection/resampling. It remains an offline approximation because the exact
DPE geometry epoch is not published. The v0.5.1 corpus result is an optional
sensitivity analysis and is explicitly rejected as v0.6.0 model input.

For the actual corpus, run the exact manifest batch command rather than a shell
loop:

```bash
python -m lane_residuals.cli.alignment_batch \
  "data/raw/mcap" \
  --drive-map "config/private/mcap_sessions.private.json" \
  --expected-file-count 10 \
  --output-directory \
  "outputs/diagnostics/validation/reference_alignment_batch_v051"
```

Do not use the unused three-entry drive-map example and do not add a timestamp
gate for the first exploratory alignment run.

## Canonical residual export and Gaussian baseline

Run v0.6.0 from either the historical accepted v0.5.0 batch or a complete
v0.5.2 native projection-alignment batch. The workflow refuses v0.5.1 motion
outputs, incomplete batches, non-exact drive
grouping, H100 pairs outside H60, duplicate or missing stations, non-finite
values, and any station-wise available-case cohort.

```bash
python -m lane_residuals.cli.gaussian_baseline \
  "outputs/diagnostics/validation/reference_alignment_batch_v050" \
  --output-directory "outputs/models/gaussian_baseline_v060"
```

The default diagonal covariance regularization is `1e-6 m²`. The command
writes the exact wide vectors, dataset reconciliation, leave-one-drive-out
evaluation at fold and station level, the final all-data Gaussian parameters,
and one diagnostic plot. Drive labels come only from the accepted batch
manifest; filenames are never used to infer groups.

The pair rows are sequentially correlated, so 1,777 vectors do not represent
1,777 independent experiments. With only two physical drives, held-out results
are a first between-session check rather than a population-level estimate.

## Gaussian adequacy diagnostics

Run v0.6.1 from a complete, unchanged v0.6.0 Gaussian output directory:

```bash
python -m lane_residuals.cli.gaussian_diagnostics \
  "outputs/models/gaussian_baseline_v060" \
  --output-directory \
  "outputs/diagnostics/modeling/gaussian_adequacy_v061"
```

The command validates the exact canonical H100 vector contract, refits the
stored all-data model to verify its mean and covariance, and reconciles the
reported v0.6.0 cross-validation metrics. It then writes per-vector
Mahalanobis evidence, per-drive and overall station diagnostics, multivariate
chi-square calibration summaries, two plots, and a strict JSON summary.

The output is diagnostic evidence, not a second model fit. Conventional iid
normality p-values are intentionally omitted because adjacent residual vectors
are sequentially correlated. Model-family selection should be based on the
tail and between-drive evidence together with predeclared requirements.

## Conditional-feature availability audit

Run v0.7.2 against the same accepted alignment manifest and raw ten-MCAP
corpus that produced the v0.6.0 residual vectors:

```bash
python -m lane_residuals.cli.conditional_features \
  "data/raw/mcap" \
  --alignment-batch-directory \
  "outputs/diagnostics/validation/reference_alignment_batch_v050" \
  --gaussian-baseline-directory \
  "outputs/models/gaussian_baseline_v060" \
  --speed-source odometry_50ms_displacement \
  --maximum-odometry-interpolation-gap-ms 50 \
  --output-directory \
  "outputs/diagnostics/modeling/conditional_feature_audit_v072_gap50"
```

The odometry mode computes Euclidean rear-axle displacement over the fixed
preceding 50 ms and is therefore unsigned: reverse-motion direction is not
observable from this feature. Both endpoint poses use recording-local linear
interpolation with a predeclared maximum bracket of 50 ms for the accepted
gap-50 audit. The exact accepted manifest maps opaque recording IDs to private
MCAP basenames; filenames and drive identity are not model features. Repeated
state timestamps are accepted
only under exact pose equality; conflicting groups are removed before
interpolation and remain visible in the summaries.

The intended first conditional feature vector is explicitly sourced speed,
EDP mean absolute curvature, EDP H100 curvature change, and near/middle/far
KEEP_LANE confidence. Lane width is excluded because the confirmed recorded
Road value is a fused minimum over a complete segment rather than an
ego-position measurement.

Exit code `0` means every canonical residual vector has all six features. Exit
code `3` means valid audit outputs were written but at least one vector is not
feature-ready. The command never selects a smaller training cohort and does
not fit the conditional Gaussian; cohort freezing and model comparison happen
only after this availability result is reviewed.

## Conditional Gaussian same-cohort comparison

Run v0.8.0 from the unchanged v0.6.0 Gaussian directory and its corresponding
reviewed v0.7.2 gap-50 feature audit:

```bash
python -m lane_residuals.cli.conditional_gaussian \
  "outputs/models/gaussian_baseline_v060" \
  "outputs/diagnostics/modeling/conditional_feature_audit_v072_gap50" \
  --output-directory "outputs/models/conditional_gaussian_v080"
```

The command verifies SHA-256 linkage to all four v0.6.0 source files, matches
every feature row to its exact recording/pair residual key, and admits only
finite complete features. The accepted audit produces 1,770 vectors: 971 from
`drive_001`, 799 from `drive_002`, and seven explicit pair-zero exclusions
caused only by recording-local odometry coverage at MCAP boundaries. No speed
extrapolation or cross-MCAP interpolation is introduced.

Both models use the same fixed covariance regularization (`1e-6 m²` by
default) and the same test vectors. The output includes fold, station, and
per-vector metrics, the frozen cohort and exclusions, an all-row descriptive
conditional model, and a comparison plot. With the reviewed data, the linear
conditional mean is slightly worse overall than the same-cohort unconditional
model on both held-out joint NLL and pooled mean-prediction RMSE; this is a
valid model-comparison result, not a training failure.

## Common sequential dataset

Build the v0.9.0 sequence contract from the complete v0.8.0 output:

```bash
python -m lane_residuals.cli.sequence_dataset \
  "outputs/models/conditional_gaussian_v080" \
  --output-directory "outputs/datasets/sequential_dataset_v090"
```

The default 200 ms continuity limit is deliberately above the observed normal
frame spacing but below the observed multi-second holes. A recording is also
split whenever pair indices are not consecutive. A sequence never crosses an
MCAP recording boundary, and physical-drive membership comes only from the
frozen cohort's exact manifest provenance.

On the reviewed 1,770-frame development cohort, the command produces 13
contiguous sequences across 10 recordings and two physical drives. Their total
within-sequence duration is approximately 140.58 s. This is sufficient for
pipeline implementation and preliminary temporal baselines, but not for a
final AIOHMM/RC-GAN comparison or an untouched thesis test. Additional
independent physical drives are required before final model selection.

The v0.8.0 conditional Gaussian is therefore a completed baseline experiment,
not the finalized Gaussian thesis model. The next comparison must first make
the Gaussian consume the same sequence folds and evaluation contract as the
temporal models. Feature expansion should then be tested as a predeclared
ablation using prediction-time EDP/vehicle signals only; residual or
pseudo-reference outcomes must never be used as input features.

The staged implementation, feature gates, and additional-data trigger are
specified in [`docs/modeling_plan.md`](docs/modeling_plan.md).

## Sequence-contract Gaussian temporal null

Run v0.10.0 from the complete unchanged v0.9.0 sequence directory:

```bash
python -m lane_residuals.cli.sequence_gaussian \
  "outputs/datasets/sequential_dataset_v090" \
  --output-directory "outputs/models/gaussian_sequence_v0100"
```

The model is fitted independently in each physical-drive fold using that
fold's stored training-only transform. It supports the common `fit`, `sample`,
`log_probability`, `save`, and `load` lifecycle. The final all-development-data
fit is written only after held-out evaluation and is explicitly descriptive,
not an untouched final model.

With 128 samples and seed `20260819`, the reviewed cohort gives a held-out
sample-mean RMSE of approximately 0.36445 m, energy score of 1.02288 m, and
sample-based marginal 95% coverage of 0.88612. Most importantly, median
observed lag-one correlation is 0.96554 while the generated temporal-null
median is only 0.09118. This large declared temporal mismatch is the direct
motivation for the next AIOHMM phase.

## Autoregressive input-output HMM

Run v0.11.0 from the same complete unchanged v0.9.0 sequence directory:

```bash
python -m lane_residuals.cli.sequence_aiohmm \
  "outputs/datasets/sequential_dataset_v090" \
  --output-directory "outputs/models/aiohmm_sequence_v0110"
```

The default command performs three deterministic restarts for each fixed
three-state fold model and the descriptive all-development-data model. It may
take materially longer than the Gaussian because every generalized-EM
iteration runs sequence-level forward-backward inference and updates full
21-dimensional spatial covariances. Use the defaults for the reviewed run; the
reduced iteration/restart settings in tests are smoke checks only.

The AIOHMM density is teacher-forced: the likelihood at frame `t` conditions
on the observed residual at `t-1`. Generated sequences are free-running and
condition on the model's previously generated profile. This distinction is
reported because likelihood can improve while long-horizon generative RMSE,
energy score, or calibration does not. The common sample metrics—not AIOHMM
NLL alone—decide whether the temporal model earns its added complexity.

See [AIOHMM design and evaluation](docs/aiohmm.md) for the equations,
generalized-EM estimator, restart policy, diagnostics, and interpretation
limits.

## What the command does

The audit:

1. scans all ten MCAP chunks using the private two-session map;
2. inventories every MCAP topic from channel metadata, then catalogs decoded
   fields, schemas, rates, timestamps, and coverage for the configured
   reference-relevant topics;
3. revalidates production spline parameters against the debug topic;
4. extracts strict metadata-confirmed ego geometry from the map-lane topic;
5. decodes pose and current centreline distance from explicit private field mappings;
6. reconstructs hindsight lane-centre points as

   ```text
   p_center_world(t) = p_vehicle_world(t) - d_center(t) * n_left(t)
   ```

7. transforms future reconstructed points into the estimate frame at `t0`;
8. rejects incomplete 0–100 m windows, source-time ambiguity, long gaps, lane
   changes, estimator failures, and unconfirmed conventions;
9. compares direct map geometry, pose-plus-offset reconstruction, realised
   trajectory, fused comparator, and the lane estimate without exporting labels;
10. applies a predeclared reference-selection gate.

Vehicle yaw is currently a documented fallback for lane heading in the
pose-plus-offset reconstruction. It is not silently presented as exact lane
orientation.

## Install and test

```powershell
python -m pip install -e ".[mcap]"
python -m unittest discover -s tests -t . -v
```

The categorized source tree, command matrix, and frozen output contracts are
documented in [architecture](docs/architecture.md),
[commands](docs/commands.md), and [output contracts](docs/output_contracts.md).

## Prepare the private signal configuration

```powershell
New-Item -ItemType Directory -Force ".\config\private"
Copy-Item ".\config\examples\reference_signals.private.example.json" `
  ".\config\private\reference_signals.private.json"
```

The template contains the known candidate topics and conservative field-path
aliases. Its following convention values intentionally remain `false` until
verified from schema evidence or a responsible signal owner:

- `pose_is_stable_world_or_map_frame`
- `pose_reference_point_confirmed`
- `candidate_paths_share_estimate_frame`

If pose fields do not resolve, the first run still writes
`decoded_field_catalog.json`; use its exact paths to update the private config.
Do not add a guessed path merely to make the gate pass.

## First ten-file discovery run

Do not specify a candidate-agreement threshold on the first exploratory run:

```powershell
python -m lane_residuals.reference_audit_cli `
  ".\data\raw\mcap" `
  --expected-file-count 10 `
  --session-map ".\config\private\mcap_sessions.private.json" `
  --signal-config ".\config\private\reference_signals.private.json" `
  --comparison-max-delta-ms 20 `
  --pose-lsa-max-delta-ms 50 `
  --output-directory ".\outputs\diagnostics\validation\mcap_v039_reference_audit"
```

Exit code `3` is expected while the reference is unresolved; the diagnostic
outputs are still written. Exit code `2` means invalid configuration or command
arguments. Exit code `0` means the pseudo-reference gate passed, but final
residual export remains disabled until the next reviewed version.

The agreement tolerance for a later confirmatory run must be justified from a
planner requirement, measurement uncertainty budget, or supervisor-approved
criterion **before** examining the confirmatory data. It can then be supplied as:

```powershell
--max-candidate-median-abs-m <predeclared_value>
```

## Outputs

| File | Purpose |
|---|---|
| `reference_source_inventory.json` | Topic roles, rates, schemas, corpus coverage |
| `decoded_field_catalog.json` | Exact nested decoded field paths and sampled ranges |
| `pose_source_audit.csv` | Pose rate, continuity, jumps, confirmation state |
| `lsa_centerline_audit.csv` | Direct and boundary-derived current lateral offsets |
| `debug_semantic_audit.csv` | Production/debug role, error, and spline correspondence |
| `duplicate_conflict_audit.csv` | Cross-chunk identical duplicates and conflicts |
| `reference_frame_eligibility.csv` | Denominator-preserving eligibility per estimate frame |
| `candidate_reference_metrics.csv` | Diagnostic candidate-to-candidate and estimate discrepancies |
| `reference_validation_summary.json` | Fail-closed scientific decision and blockers |

That historical reference-audit summary always records:

- thesis scope unchanged;
- driven trajectory is not lane ground truth;
- fused ego-lane path is not lane ground truth;
- no final residual dataset was generated;
- no Gaussian, AIOHMM, or RC-GAN was fitted.

## Reference-promotion gate

The direct map-lane candidate is supported only if all gates pass:

- complete ten-file, two-session scan;
- no conflicting cross-chunk duplicates;
- estimate/debug status and spline semantics pass;
- direct map geometry is available with full station coverage;
- pose-plus-centreline reconstruction is available with full coverage;
- both candidates are cross-validated in at least two sessions;
- pose frame, pose reference point, centreline sign, and relevant frame
  conventions are confirmed;
- their median lateral disagreement passes a predeclared tolerance.

If only the future driven trajectory is available, v0.4.5 leaves the lane
reference unresolved. It does not change the thesis into drive-path prediction.

## Reference-audit scientific boundary

That earlier diagnostic stage answers only:

> Which MCAP-derived reference candidate is defensible enough to define lane-estimation error?

Version 0.6.0 now creates the fixed 21-dimensional pseudo-residual vector at
`0, 5, ..., 100 m` from the separately accepted v0.5.0 alignment batch. It
does not retroactively change the outputs or claims of this reference audit.
Planner-level experiments remain a later stage.

## Confidentiality

MCAP files, private configs, decoded field names, output tables, measurements,
and geometry remain BMW-confidential. Keep them outside the public repository
unless publication is explicitly approved. The `.gitignore` excludes common
private inputs and generated artifacts.
