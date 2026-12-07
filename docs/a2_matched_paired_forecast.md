# Matched development forecasts of paired planner loss

This diagnostic compares two forecasts of the disturbance-induced response at the common controller already selected on the full calibration budget. The earlier selection and observed audit compared controller choices. The forecasters here estimate a distribution of loss for each of the same audit sequences at that one controller.

## Forecast stage

Bind the ready replay-exposure receipt, the prior selection and its subset records, the accepted archive set, and the original audit target. Both full-budget methods and their draw prefixes must agree on one controller. The recorded full-budget AR checkpoint must match its selection seal and calibration counts. Use the same runtime versions as those receipts.

Rebuild the frozen audit sequences and source intervals from allowlisted metadata. For each query, find the intact calibration windows that pass the existing cadence rule. A query with at least one such window is scored for both methods. Report the support for every query and stop before reading calibration labels if the intersection is empty. The query covariates and clocks are shared. The empirical sampler uses the existing outing, sequence and start-window rule. AR uses its saved fitted state and the query covariates. Both retain original sequence resets. Keep the existing draw count, seed and draw prefix.

For each residual draw, score the difference between the noisy and clean trajectories. The fixed a2 local rollout is linear in initial state and reference perturbations at the same frozen speeds and clocks. The difference is therefore the response to the residual starting from zero incremental state. Keep the normalized tracking, acceleration and jerk components and their sum. Also compute the clean recovery loss for each sequence under the original sign-symmetric tasks. Seal predictions, support, nominal components and source identity before opening the earlier observed audit receipt.

## Scoring stage

Verify the external forecast seal and the prior audit seal. Require the exact audit target, controller, sequence identities and input lineage. The older audit already saved total observed loss components for each sequence. It averaged the same disturbance over the sign-symmetric initial tasks, so the cross term between clean recovery and disturbance response cancels. Subtract the saved per-sequence nominal components to recover the observed paired loss. The score stage reads the observed receipt and associated manifests. The model checkpoint and numeric archives are unnecessary at this stage.

Use the mean scalar continuous ranked probability score (CRPS) for total paired loss as the primary descriptive comparison. Lower CRPS is better. Weight supported audit sequences equally. Also report component scores, forecast means, signed mean bias, mean absolute error of the forecast mean and the draw-prefix check. Report the matched sequence and frame counts with the comparison.

The audit outing was previously consulted, and each sequence supplies one realized response. This supports a development forecast comparison on the jointly supported contexts. Model calibration over independent outings and the data required to reach a target level of planner performance need separate evaluations. The fixed weights and metric keep this comparison directly tied to the earlier paired-loss diagnosis.
