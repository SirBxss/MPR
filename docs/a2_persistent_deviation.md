# A sampled persistent-deviation decision

The completed steering-rate and heading screens found a shared top feasible
setting on their tested grids. This follow-up holds the controller fixed and
asks a different question. At equal framewise error variance, can the temporal
law change a decision about sustained lateral deviation? The engineering
quantity is a simulated lateral buffer under a specified event probability.
The simulator uses an exogenous reference-error input and incremental state.
This buffer is a diagnostic scale for the experiment.

## Observed time support

Start the incremental state at zero on each original sequence. In the native
Euler dynamics a reference disturbance can first affect lateral position two
frames after reset. Require the original sequence to reach 0.6 s from that
first responsive frame. Retain the observed epochs through that horizon.
Within this window, an event at buffer (b) means that lateral state lies
strictly beyond (+b) or strictly below (-b), on the same side at every sampled
epoch of an interval spanning at least 0.3 s. Use the source timestamps to
time the event. The definition concerns sampled epochs. Preserve sequence
resets and use no interpolation, padding or invented continuation. Require
supported contexts from each of the five calibration outings and report how
many survived. Average first across contexts within outing and then across
outings. Coverage is conditional on the retained development windows.

## Synthetic decision

Use the original zero-mean stationary Gaussian probes at framewise RMS
0.005, 0.02 and 0.10 m, with frame correlations 0 and 0.9 and the same 30 m
spatial kernel. Use 8,192 simulated paths per context. Use the same innovations
across the two laws, with independent path draws within each law and context.
Linearity allows the same response to be scaled to each RMS. At each law and
RMS, estimate the risk at buffer values 0.25, 0.5, 1, 2 and 4 times the
existing 0.03 m lateral scale. Decide on the smallest tested buffer with
a risk at most 5%. These values specify the synthetic experiment.

For each fixed comparison, risk is a weighted mean of independent simulated
Bernoulli paths conditional on the contexts. If context weights are (w_c)
and there are (D) paths per context, the squared path weights sum to
(sum_c w_c^2/D). Use a two-sided weighted Hoeffding bound with a union
bound across all 30 risks. The resulting 95% simultaneous bounds quantify
Monte Carlo error on fixed inputs. Observed outings are not treated as
independent Monte Carlo draws. A buffer is resolved when the earliest
plausible buffer using lower bounds and the earliest certified buffer
using upper bounds agree. Keep unresolved and above-grid results visible.

The screen advances only if both laws have resolved, different buffers at
an equal RMS below the largest stress probe. Keep stress-only differences as
diagnostics and preserve stopped attempts. The workflow consumes the sealed
heading closure and calibration context metadata. Recorded residual arrays,
fits and held outcomes stay closed.

## Implication for the paper

A pass demonstrates that the synthetic decision can respond to persistence
at fixed marginal error. It establishes eligibility for development
evaluation of model forecasts. Assess predicted sustained-deviation
magnitudes and threshold-event calibration with observed residuals before
comparing the tuning or calibration-data efficiency of learned and empirical
methods. Compare intact empirical sequences with AR and a temporal shuffle
that preserves framewise marginals. Account for the number of usable events
and outings before attempting independent evaluation. Prioritize a continuous
score for deviation magnitude if rare-event counts cannot support a stable
risk comparison. Freeze the endpoint, assignment of independent outings and
metrics before inspecting their outcomes. This local simulator does not
establish vehicle clearance, safety limits, performance in unobserved longer
windows or reuse across actual perception-pipeline versions.
