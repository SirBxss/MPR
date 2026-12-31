"""Refit the existing residual laws to one explicitly supplied calibration subset."""

from dataclasses import asdict, replace
from pathlib import Path
from time import perf_counter

import numpy as np

from ..domain import a2_matched_budget as budget, a2_model_roster as roster
from ..domain.artifact_registry import require
from ..io import development_experiment as original, development_flow
from ..modeling.matched_ar_variants import CONFIGS, RESTARTS, MatchedARVariant
from ..modeling.matched_flow import fit_matched_flow, sample_matched_flow
from ..modeling.matched_flow_calibration import calibrate_solver
from ..modeling.matched_gaussian import fit_matched_gaussian
from ..modeling.matched_one_state_ar import OneStateAR, padded_blocks
from ..modeling.matched_stationary_ar import fit_stationary_ar
from .a2_matched_budget import _arms, _bank_sha
from .locked_development_export import write
from .matched_ar_variants import _one_state_coefficient_parity
from .sequence_aiohmm import RESTART_SEED_STRIDE, _fit_restarts

# The fixed Flow fitting and sampling limits report TimeoutError.
FIT_ERRORS = (ValueError, RuntimeError, ArithmeticError, TimeoutError, np.linalg.LinAlgError)


def fit_banks(blocks, members, panel, conditions, offsets, directory: Path, subset_index: int):
    """Use only the declared donor labels, with all fits and controls on one panel."""
    original_ar = directory / "one_state_ar.private.json"
    records, banks = _arms(blocks, members, panel, conditions, offsets, original_ar)
    training = [blocks[name] for name in members]
    y = np.concatenate([block.y for block in training])
    x = np.concatenate([block.x for block in training])
    sample = {"sample_count": budget.DRAWS, "seed": budget.SEED}
    shape = (budget.DRAWS, len(conditions), 21)
    states = {}

    def record(name, generate):
        result = records[name] = {}
        start = perf_counter()
        try:
            values = generate(result)
            require(values.shape == shape and np.isfinite(values).all(), "successor_budget_finite_bank")
            banks[name] = values
            result.update(status="sampled", draw_sha256=_bank_sha(values))
        except FIT_ERRORS as error:
            result.update(status="fit_or_sampling_failed", error_type=type(error).__name__, detail_private=str(error)[:500])
        result["wall_seconds"] = perf_counter() - start

    def save(name, state, result, started, fit_report=None):
        path = directory / f"{name}.private.json"
        write(path, {"state": state.to_dict(), "fit_report": fit_report})
        state_pin = original.sha(path)
        result["fit_state_sha256"] = state_pin
        saved, _ = original.pinned_json(path, state_pin)
        restored = type(state).from_dict(saved["state"])
        result["fit_seconds_including_state_round_trip"] = perf_counter() - started
        return restored

    def timed(result, generate):
        started = perf_counter()
        try:
            return generate()
        finally:
            result["sampling_seconds"] = perf_counter() - started

    record("zero_disturbance", lambda r: timed(r, lambda: np.zeros(shape)))
    record("empirical", lambda r: timed(
        r, lambda: y[np.random.default_rng(budget.SEED).integers(len(y), size=shape[:2])]))

    def gaussian(name, mode, result):
        started = perf_counter()
        fitted = fit_matched_gaussian(y, x, mode=mode)
        states[name] = save(name, fitted, result, started)
        return timed(result, lambda: states[name].sample(conditions, **sample))

    record("unconditional_gaussian", lambda r: gaussian("unconditional_gaussian", "unconditional_gaussian", r))
    record("conditional_gaussian", lambda r: gaussian("conditional_gaussian", "conditional_gaussian", r))

    def derived(name, source, generate):
        if source not in banks:
            records[name] = {"status": "source_arm_unavailable", "source_arm": source}
            return
        record(name, lambda result: timed(result, generate))
        records[name]["source_arm"] = source

    def diagonal():
        base = states["unconditional_gaussian"]
        return replace(base, covariance=np.diag(np.diag(base.covariance))).sample(conditions, **sample)

    derived("diagonal_gaussian", "unconditional_gaussian", diagonal)

    def fitted_conditional(name, generate):
        base = states.get("conditional_gaussian")
        if base is None:
            records[name] = {"status": "transform_unavailable", "source_arm": "conditional_gaussian"}
        else:
            record(name, lambda result: generate(base, result))

    def stationary(base, result):
        started = perf_counter()
        state = fit_stationary_ar(base, [(block.y, block.x, block.offsets) for block in training])
        restored = save("stationary_ar", state, result, started)
        return timed(result, lambda: restored.sample(conditions, offsets, **sample))

    fitted_conditional("stationary_ar", stationary)

    def frozen_cap(base, result):
        started = perf_counter()
        if "one_state_ar" not in banks:
            raise ValueError("frozen_cap_reference_ar_unavailable")
        model, fit, restarts = _fit_restarts(
            padded_blocks(training, base), base_config=CONFIGS["frozen_cap_ar"], restart_count=RESTARTS,
            seed_offset=(subset_index - 1) * RESTARTS * RESTART_SEED_STRIDE,
            scope="successor_training_subset_only", fold_id=f"subset_{subset_index:02d}", held_out_drive_id=None,
        )
        result["failed_restarts"] = sum(row["status"] == "failed" for row in restarts)
        restored = save("frozen_cap_ar", MatchedARVariant("frozen_cap_ar", base, model), result, started,
                        {"selected": asdict(fit), "restarts": restarts})
        reference, _ = original.pinned_json(original_ar, records["one_state_ar"]["fit_state_sha256"])
        result["coefficient_parity"] = _one_state_coefficient_parity(OneStateAR.from_dict(reference["state"]).model, restored.model)
        require(fit.metrics["em_converged"] == 1.0 and result["failed_restarts"] == 0
                and result["coefficient_parity"]["passed"], "successor_frozen_cap_qualification")
        return timed(result, lambda: restored.sample(conditions, offsets, **sample))

    fitted_conditional("frozen_cap_ar", frozen_cap)

    def flow(name, mode, base, result):
        def checkpoint(state):
            write(directory / f"{name}_epoch_{len(state.training_losses):03d}.private.json",
                  {"diagnostic_only_not_resumable": True, "state": state.to_dict()})

        started = perf_counter()
        state, report = fit_matched_flow(base, training, mode=mode,
                                         seed=development_flow.PROTOCOL["training_seed"] + subset_index - 1,
                                         checkpoint=checkpoint)
        restored = save(name, state, result, started, report)
        calibration_started = perf_counter()
        calibration = calibrate_solver(restored, training)
        calibration_path = directory / f"{name}_solver.private.json"
        write(calibration_path, calibration)
        result.update(solver_screen_sha256=original.sha(calibration_path),
                      solver_screen_seconds=perf_counter() - calibration_started)
        require(calibration["passed"] is True, "successor_flow_training_solver_screen")
        return timed(result, lambda: sample_matched_flow(restored, conditions, offsets, steps=calibration["selected_steps"],
                                                        solver=calibration["solver"], **sample))

    for mode in ("unconditional", "conditional"):
        name = f"{mode}_flow"
        fitted_conditional(name, lambda base, result: flow(name, mode, base, result))

    for name, source, seed_offset in (("stationary_ar_permuted", "stationary_ar", 11),
                                      ("one_state_ar_permuted", "one_state_ar", 21),
                                      ("empirical_windows_shuffled", roster.REFERENCE, 41)):
        derived(name, source, lambda: roster._permuted_halves(banks[source], offsets, budget.SEED + seed_offset))
    derived("frozen_cap_ar_time_shuffled", "frozen_cap_ar",
            lambda: roster._shuffle_frames(banks["frozen_cap_ar"], offsets, budget.SEED + 31))

    require(set(records) == set(roster.SELECTORS), "successor_budget_complete_sampling_roster")
    return records, {name: banks[name] for name in roster.SELECTORS if name in banks}
