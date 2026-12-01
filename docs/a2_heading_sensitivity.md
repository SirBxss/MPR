# Does temporal correlation change the heading-cost decision?

The repeated steering-rate study returned the same highest feasible tested
rate weight for both methods throughout. A different decision axis may respond
to how long lane-estimation errors persist. This screen tests the penalty on
heading error, which governs directional correction in the existing planner.
The same recovery task includes both heading and lateral initial offsets.

## Frozen development screen

- Use the common development panel sealed by the replay-exposure receipt.
  Verify all frozen repeated-budget selections match at the upper feasible
  steering-rate setting. Keep that configuration as the reference. Vary only
  the planner's heading cost weight.
- Keep the reference heading weight and test 1/8, 1/4, 1/2, 1 and 2 times the
  weight at which the lateral and heading penalties are equal at 0.03 m and
  0.003 rad, respectively. These are the existing evaluation scales and
  define comparable penalties in physical units. Keep the range fixed.
- Keep the evaluated loss, all tasks and original sequence clocks unchanged.
  Check nominal tracking against the best original curvature candidate per
  outing on the same contexts. Keep the existing tracking allowance, absolute
  recovery probes and nominal peak acceleration and jerk gates. Require the
  reference configuration to remain feasible.
- Use the existing synthetic choices of RMS, spatial covariance and per-frame
  temporal correlation. Compute expected quadratic loss from the nominal
  term and the covariance trace. Compare zero and high temporal correlation
  at the same RMS and spatial covariance. Weight contexts equally within
  outings and outings equally. The probes describe this local simulator.

For each probe, find all feasible settings within 2% of its minimum predicted
loss. Require at least one matched-RMS contrast with disjoint 2% bands. One
of its two preferred settings must have both immediately adjacent tested
settings feasible. This descriptive criterion rules out admitting a second
benchmark solely because choices moved from one feasible edge to another. It
provides no statistical inference about real disturbance laws.

The workflow reads allowlisted calibration metadata and the two sealed
receipts. It opens no outcome arrays, fits no model and does not authorize
independent scoring. A stop is a valid result. If the screen passes, a
separate protocol can freeze the axis and test the learned and empirical
methods on development outcomes before committing independent evaluation
data. Preserve a stopped screen and revisit engineering requirements for the
task before proposing any wider search.

## Bounded follow-up to a top-of-range stop

The initial range can end while the next setting still passes the standard
recovery probes. In that case a shared top-of-range choice is inconclusive
about the heading axis. The separately versioned upper screen verifies and
replays the sealed initial stop on the exact same panel. It adds only the
4-times-balance setting to the decision grid. The next doubling, 8 times
balance, is a nominal-only check and must fail the existing passive-recovery
gate to close the tested range. The justification is the recovery check,
which uses prescribed probes and no recorded outcomes. Persist both receipts.

The matched-RMS 2% and feasibility criteria remain fixed. A stop with a
verified nominal bound characterizes this discrete screen. Intermediate
weights and other operating regimes are outside that result. A pass at
the largest RMS alone requires an engineering plausibility check before
any subsequent development comparison.
