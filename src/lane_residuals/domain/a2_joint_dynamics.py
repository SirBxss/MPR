"""Differentiate the native affine controller and the fixed a2 rollout."""

from dataclasses import dataclass, replace
from functools import lru_cache

import numpy as np

from . import a2_budget_pilot as pilot, a2_continuous_rate as stage1
from . import a2_rate_design as rate, planner_parameter_selection as a2
from .artifact_registry import require
from .reference_planner import ReferencePlannerConfig
from .spatial_planner_response import STATIONS_M

BASE_WEIGHTS = np.array([a2.BASE.weight_curvature, a2.BASE.weight_curvature_rate])
BOUNDS = ((float(np.log2(min(a2.SCALES))), float(np.log2(max(a2.SCALES)))),
          (stage1.LOW - stage1.DEFAULT, stage1.HIGH - stage1.DEFAULT))
GATE_EPSILON = 1e-12


def native_config(z: tuple[float, float]) -> ReferencePlannerConfig:
    """Convert joint log2 coordinates to the corresponding native configuration."""
    effort, change = BASE_WEIGHTS * np.exp2(z)
    return replace(a2.BASE, weight_curvature=float(effort), weight_curvature_rate=float(change))


@lru_cache(maxsize=1)
def _riccati_graphs():
    """Encode the existing finite-horizon recursion and its two sensitivities."""
    import casadi as ca

    z = ca.SX.sym("log2_ratios", 2)
    distance = ca.SX.sym("distance")
    interpolation = ca.SX.sym("station_weights", 21, a2.BASE.horizon_steps)
    effort, change = [float(base) * ca.exp(np.log(2) * z[i]) for i, base in enumerate(BASE_WEIGHTS)]
    zeros = ca.SX.zeros
    a = ca.vertcat(ca.horzcat(1., distance, 0.), ca.horzcat(0., 1., 0.), zeros(1, 3))
    b = ca.vertcat(0., distance, 1.)
    q = ca.diag(ca.DM([2 * a2.BASE.weight_lateral, 2 * a2.BASE.weight_heading, 0.]))
    previous = ca.diag(ca.vertcat(0., 0., 2 * change))
    cross = ca.horzcat(0., 0., -2 * change)
    p, v = zeros(3, 3), zeros(3, 21)
    for step in reversed(range(a2.BASE.horizon_steps)):
        mult = a2.BASE.terminal_multiplier if step == a2.BASE.horizon_steps - 1 else 1.
        combined = p + mult * q
        linear = v - ca.vertcat(2 * mult * a2.BASE.weight_lateral * interpolation[:, step].T, zeros(2, 21))
        hessian = 2 * (effort + change) + b.T @ combined @ b
        term = b.T @ combined @ a + cross
        gain, offset = term / hessian, (b.T @ linear) / hessian
        p = previous + a.T @ combined @ a - term.T @ gain
        p = (p + p.T) * .5
        v = a.T @ linear - term.T @ offset
    first = ca.horzcat(-gain, -offset).T
    inputs = [z, distance, interpolation]
    return (ca.Function("joint_native_riccati", inputs, [first]),
            ca.Function("joint_native_riccati_jac", inputs, [first, ca.jacobian(first, z)]))


class RiccatiMap:
    """Precompute the speed-dependent prediction geometry for all rollout frames."""

    def __init__(self, speeds: np.ndarray):
        import casadi as ca

        require(speeds.ndim == 1 and len(speeds) > 0 and np.isfinite(speeds).all()
                and np.all((speeds >= a2.BASE.minimum_speed_mps) & (speeds <= 40.)), "joint_speed_support")
        self.count = len(speeds)
        self.distance = ca.DM(speeds[None, :] * a2.PROTOCOL["prediction_dt_s"])
        stations = np.eye(21)
        steps = np.arange(1, a2.BASE.horizon_steps + 1)
        self.interpolation = ca.DM(np.concatenate([
            np.array([np.interp((speed * a2.PROTOCOL["prediction_dt_s"]) * steps, STATIONS_M, unit)
                      for unit in stations]) for speed in speeds
        ], axis=1))
        self.functions = tuple(model.map(self.count) for model in _riccati_graphs())

    def __call__(self, z: tuple[float, float], differentiated: bool) -> np.ndarray:
        """Return speed × coefficient × (value and optional two derivatives)."""
        result = self.functions[differentiated](np.tile(np.asarray(z)[:, None], (1, self.count)),
                                                self.distance, self.interpolation)
        if differentiated:
            values, jacobian = map(np.asarray, result)
            return np.concatenate([values.T[..., None], jacobian.reshape(24, self.count, 2).transpose(1, 0, 2)], axis=2)
        return np.asarray(result).T[..., None]


@dataclass(frozen=True)
class RolloutLayout:
    speed: np.ndarray
    intervals: np.ndarray
    length: np.ndarray
    valid: np.ndarray


def _layout(sequences: list[tuple[np.ndarray, np.ndarray]]) -> RolloutLayout:
    length = np.asarray([len(speed) for speed, _ in sequences])
    shape = (len(sequences), int(length.max()))
    velocity, intervals = np.full(shape, 20.), np.ones(shape)
    valid = np.arange(shape[1])[None, :] < length[:, None]
    for i, (speed, dt) in enumerate(sequences):
        require(len(speed) >= 3 and dt.shape == (len(speed) - 1,)
                and np.all((dt >= a2.BASE.minimum_dt_s) & (dt <= a2.BASE.maximum_dt_s)),
                "joint_observed_time_support")
        velocity[i, :len(speed)] = speed
        intervals[i, :len(dt)] = dt
    return RolloutLayout(velocity, intervals, length, valid)


def _square(value: np.ndarray) -> np.ndarray:
    """Square the value and propagate its derivative in the trailing columns."""
    result = value * value[..., :1]
    result[..., 1:] *= 2.
    return result


def _rollout(layout: RolloutLayout, maps: np.ndarray, starts: np.ndarray, *,
             forces: np.ndarray | None = None) -> tuple[np.ndarray, list[np.ndarray], list[np.ndarray]]:
    """Apply the exact observed-clock rollout, carrying values and sensitivities."""
    contexts, frames = layout.speed.shape
    columns = maps.shape[-1]
    state = np.zeros((contexts, len(starts), 3, columns))
    state[..., 0] = starts
    components = np.zeros_like(state)
    accelerations, jerks = [], []
    previous = np.zeros_like(state[:, :, 0])
    for step in range(frames):
        transform = maps[:, step]
        speed = layout.speed[:, step, None, None]
        valid = layout.valid[:, step, None, None]
        command = np.einsum("ctjp,cj->ctp", state, transform[..., 0])
        if columns > 1:
            command[..., 1:] += np.einsum("ctj,cjp->ctp", state[..., 0], transform[..., 1:])
        if forces is not None:
            command += forces[:, step]
        acceleration = speed**2 * command
        components[:, :, 1] += valid * _square(acceleration / 3.)
        if forces is None:
            accelerations.append(acceleration[layout.valid[:, step]])
        if step:
            tracking = _square(state[:, :, 0] / .03) + _square(state[:, :, 1] / .003)
            jerk = (acceleration - previous) / layout.intervals[:, step - 1, None, None]
            components[:, :, 0] += valid * tracking
            components[:, :, 2] += valid * _square(jerk / 5.)
            if forces is None:
                jerks.append(jerk[layout.valid[:, step]])
        previous = acceleration
        advance = (step + 1 < layout.length)[:, None, None]
        distance = speed * layout.intervals[:, step, None, None] * advance
        state[:, :, 0] += distance * state[:, :, 1]
        state[:, :, 1] += distance * command
        state[:, :, 2] = np.where(advance, command, state[:, :, 2])
    lengths = np.stack([layout.length - 1, layout.length, layout.length - 1], axis=1)
    return components / lengths[:, None, :, None], accelerations, jerks


@dataclass(frozen=True)
class Nominal:
    gate: dict
    constraints: np.ndarray
    components: np.ndarray
    gate_rows: tuple[tuple[str, slice], ...]
    peak_indices: tuple[int, int]

    @property
    def feasible(self) -> bool:
        return not self.gate["failures"]


@dataclass(frozen=True)
class JointPoint:
    nominal: Nominal
    draws: dict[str, np.ndarray]

    def metrics(self, arm: str, prefix: int, response: str = "total") -> np.ndarray:
        return self.samples(arm, response)[:prefix].mean(axis=0)

    def samples(self, arm: str, response: str = "total") -> np.ndarray:
        components = self.draws[arm]
        if response == "total":
            components = components + self.nominal.components[None, ...]
        return np.concatenate([components, components.sum(axis=1, keepdims=True)], axis=1)


class JointEvaluator:
    """Fixed-bank a2 evaluator with full smooth nominal constraint rows."""

    def __init__(self, bank: dict[str, np.ndarray], speeds: np.ndarray, contexts: list[dict], tracking_anchor: list[float]):
        ids = np.asarray([row["outing_id"] for row in contexts])
        groups = sorted(set(ids))
        require(bool(groups) and tuple(bank) == stage1.ARMS, "joint_training_panel_or_arm_order")
        self.masks = [ids == group for group in groups]
        self.context_weights = np.array([1 / (len(groups) * sum(ids == group)) for group in ids])
        anchor = np.asarray(tracking_anchor, dtype=float)
        require(anchor.shape == (len(groups),) and np.isfinite(anchor).all() and (anchor >= 0).all(),
                "joint_nominal_anchor")
        self.tracking_limit = (1 + rate.PROTOCOL["tracking_allowance"]) * anchor
        sizes = [1] + [stage1.PROTOCOL["draws"]] * (len(stage1.ARMS) - 1)
        require(all(draws.shape == (count, len(speeds), 21) and np.isfinite(draws).all()
                    for draws, count in zip(bank.values(), sizes)) and not np.any(bank[stage1.ARMS[0]]),
                "joint_draw_arrays")
        draw_offsets = np.cumsum([0, *sizes])
        self.arm_slices = {arm: slice(lo, hi) for arm, lo, hi in
                           zip(stage1.ARMS, draw_offsets[:-1], draw_offsets[1:])}
        sequence_inputs = []
        end = 0
        for row in contexts:
            lo, hi = row["start_row"], row["stop_row"]
            require(lo == end and 3 <= hi - lo <= rate.PROTOCOL["maximum_frames"] and hi <= len(speeds),
                    "joint_context_partition")
            sequence_inputs.append((speeds[lo:hi], np.asarray(row["interval_ns"]) / 1e9))
            end = hi
        require(end == len(speeds), "joint_context_coverage")
        self.contexts = _layout(sequence_inputs)
        self.nominal_layout = _layout(sequence_inputs + list(stage1._probes()))
        unique, inverse = np.unique(self.nominal_layout.speed, return_inverse=True)
        self.control = RiccatiMap(unique)
        self.nominal_indices = inverse.reshape(self.nominal_layout.speed.shape)
        self.context_indices = self.nominal_indices[:len(contexts), :self.contexts.speed.shape[1]]
        self.flat_indices = self.context_indices[self.contexts.valid]
        self.probe_passive = a2.passive_probes()
        self.profiles = np.ascontiguousarray(np.concatenate(tuple(bank.values())).transpose(1, 0, 2))
        self.ncontexts = len(contexts)
        self.calls = dict(nominal=0, objective=0, differentiated=0)

    def _nominal(self, maps: np.ndarray) -> Nominal:
        components, acc, jerk = _rollout(self.nominal_layout, maps[self.nominal_indices, :3], a2.TASKS)
        by_context = components[:self.ncontexts].mean(axis=1)
        tracking = np.array([by_context[mask, 0].mean(axis=0) for mask in self.masks])
        ratios = components[self.ncontexts:, :, 0] / self.probe_passive[..., None]
        acc, jerk = [np.concatenate(steps, axis=0).reshape(-1, maps.shape[-1]) for steps in (acc, jerk)]
        peaks = np.array([np.max(np.abs(values[:, 0])) for values in (acc, jerk)])
        peak_points = [int(np.argmax(np.abs(values[:, 0]))) for values in (acc, jerk)]
        allowed_ratio = rate.PROTOCOL["passive_probe_tracking_fraction"]
        blocks = [
            ("outing_tracking", tracking, self.tracking_limit + GATE_EPSILON),
            ("passive_recovery", ratios.reshape(-1, maps.shape[-1]), allowed_ratio + GATE_EPSILON),
            ("nominal_acceleration", _square(acc) / pilot.NOMINAL_PEAK_LIMIT[0]**2, 1.),
            ("nominal_jerk", _square(jerk) / pilot.NOMINAL_PEAK_LIMIT[1]**2, 1.),
        ]
        rows, values, start = [], [], 0
        for name, actual, limit in blocks:
            slack = -actual.copy()
            slack[:, 0] += limit
            rows.append((name, slice(start, start + len(slack))))
            values.append(slack)
            start += len(slack)
        gate = {
            "failures": rate._candidate_reasons(tracking[:, 0], self.tracking_limit, ratios[..., 0], peaks[None, :]),
            "nominal_tracking_by_outing": tracking[:, 0].tolist(),
            "tracking_slack_by_outing": (self.tracking_limit - tracking[:, 0]).tolist(),
            "passive_ratio_slack": float(allowed_ratio - ratios[..., 0].max()),
            "peak_slack_acceleration_jerk": (np.asarray(pilot.NOMINAL_PEAK_LIMIT) - peaks).tolist(),
        }
        combined = np.einsum("n,ncp->cp", self.context_weights, by_context, optimize=False)
        return Nominal(gate, np.concatenate(values), combined, tuple(rows),
                       tuple(rows[i][1].start + point for i, point in enumerate(peak_points, start=2)))

    def native_gate(self, z: tuple[float, float]) -> list[str]:
        """Check candidate feasibility using the original numerical rollout."""
        config = native_config(z)
        lengths = self.nominal_layout.length
        velocities = self.nominal_layout.speed
        intervals = self.nominal_layout.intervals
        rows = [rate.nominal_summary(velocity[:length], dt[:length - 1], config)
                for length, velocity, dt in zip(lengths, velocities, intervals)]
        by_context = np.array([row[0][0] for row in rows[:self.ncontexts]])
        tracking = np.array([by_context[mask].mean() for mask in self.masks])
        ratios = np.array([row[1] for row in rows[self.ncontexts:]]) / self.probe_passive
        return rate._candidate_reasons(tracking, self.tracking_limit, ratios, np.asarray([row[2] for row in rows]))

    def __call__(self, z: tuple[float, float], *, differentiated: bool = False,
                 nominal_only: bool = False, arm: str | None = None):
        require(len(z) == 2 and all(lo <= x <= hi for x, (lo, hi) in zip(z, BOUNDS)), "joint_weight_box")
        self.calls["nominal"] += 1
        self.calls["differentiated"] += differentiated
        maps = self.control(z, differentiated)
        require(np.isfinite(maps).all(), "joint_finite_riccati")
        nominal = self._nominal(maps)
        if nominal_only:
            return nominal
        self.calls["objective"] += 1
        profiles = self.profiles if arm is None else self.profiles[:, self.arm_slices[arm]]
        profile_maps = maps[self.flat_indices, 3:]
        forces = np.zeros((*self.contexts.speed.shape, profiles.shape[1], maps.shape[-1]))
        forces[self.contexts.valid] = np.einsum("fdi,fip->fdp", profiles, profile_maps, optimize=False)
        starts = np.zeros((profiles.shape[1], 3))
        components, _, _ = _rollout(self.contexts, maps[self.context_indices, :3], starts, forces=forces)
        averages = np.einsum("n,ndcp->dcp", self.context_weights, components, optimize=False)
        require(np.isfinite(averages).all() and np.isfinite(nominal.constraints).all(), "joint_finite_outer_evaluation")
        draws = ({name: averages[indices] for name, indices in self.arm_slices.items()}
                 if arm is None else {arm: averages})
        return JointPoint(nominal, draws)
