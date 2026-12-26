"""Fit-compatible free-running samplers for the two historical AR recipes."""

from dataclasses import dataclass, replace

import numpy as np

from .aiohmm import (
    ABSOLUTE_LOG_PROBABILITY_IMPROVEMENT_PER_FRAME_CONVERGENCE,
    RELATIVE_TOTAL_LOG_PROBABILITY_CONVERGENCE,
    AIOHMMConfig,
    AutoregressiveInputOutputHMM,
)
from .matched_gaussian import MatchedGaussian
from .matched_one_state_ar import MAX_SAMPLED_PADDED_FRAMES, condition_tensor, unpad

REVISION = "matched_ar_variants_v1"
RESTARTS = 3
# The reviewed v0.15 recipes share these controls. In particular, retain
# diagonal shrinkage and the eigenvalue floor from the older covariance fit.
LEGACY_CONFIG = AIOHMMConfig(
    state_count=1,
    maximum_em_iterations=30,
    minimum_em_iterations=5,
    convergence_tolerance=1e-4,
    convergence_criterion=RELATIVE_TOTAL_LOG_PROBABILITY_CONVERGENCE,
    regression_ridge_penalty=1e-3,
    emission_parameter_pooling_penalty=10.0,
    state_covariance_pooling=0.5,
    covariance_diagonal_shrinkage=0.15,
    covariance_minimum_eigenvalue=1e-5,
    minimum_effective_state_observations=10.0,
    maximum_absolute_autoregression=0.99,
    transition_l2_penalty=1e-3,
    transition_learning_rate=0.03,
    transition_adam_steps=30,
    initial_probability_smoothing=1e-2,
    minimum_state_occupancy_fraction=0.05,
    initialization_seed=20260823,
    input_dependent_transitions=False,
)
CONFIGS = {
    "frozen_cap_ar": LEGACY_CONFIG,
    "two_state_aiohmm": replace(
        LEGACY_CONFIG,
        state_count=2,
        convergence_tolerance=1e-3,
        convergence_criterion=ABSOLUTE_LOG_PROBABILITY_IMPROVEMENT_PER_FRAME_CONVERGENCE,
        maximum_absolute_autoregression=0.98,
        input_dependent_transitions=True,
    ),
}


@dataclass(frozen=True)
class MatchedARVariant:
    """Keep the original Gaussian fold transform and generate in physical units."""

    variant: str
    transform_source: MatchedGaussian
    model: AutoregressiveInputOutputHMM

    def __post_init__(self):
        if type(self.variant) is not str or self.variant not in CONFIGS:
            raise ValueError("matched_ar_variant_unknown")
        if not isinstance(self.transform_source, MatchedGaussian) or self.transform_source.mode != "conditional_gaussian":
            raise ValueError("matched_ar_variant_conditional_transform_required")
        if not isinstance(self.model, AutoregressiveInputOutputHMM) or not self.model.is_fitted:
            raise ValueError("matched_ar_variant_fitted_model_required")
        fixed = replace(CONFIGS[self.variant], initialization_seed=self.model.config.initialization_seed)
        if self.model.config != fixed:
            raise ValueError("matched_ar_variant_fixed_configuration_required")
        payload = self.model.to_dict()
        if payload["training_frame_count"] != self.transform_source.training_rows:
            raise ValueError("matched_ar_variant_training_population_mismatch")

    def sample(self, features, offsets, *, sample_count, seed):
        """Only features and resets enter the free-running draw."""
        base = self.transform_source
        x, lengths = condition_tensor(features, offsets, base)
        padded_frames = len(lengths) * int(max(lengths))
        if type(sample_count) is not int or not 1 <= sample_count <= MAX_SAMPLED_PADDED_FRAMES // padded_frames:
            raise ValueError("matched_ar_variant_sampled_resource_bound")
        generated = self.model.sample(x, lengths, sample_count=sample_count, seed=seed)
        physical = unpad(generated.values, lengths) * base.residual_scale + base.residual_mean
        if physical.shape != (sample_count, int(sum(lengths)), 21) or not np.isfinite(physical).all():
            raise ValueError("matched_ar_variant_invalid_physical_draws")
        return physical

    def to_dict(self):
        return {
            "contract_revision": REVISION,
            "variant": self.variant,
            "transform_source": self.transform_source.to_dict(),
            "model": self.model.to_dict(),
        }

    @classmethod
    def from_dict(cls, value):
        from ..io.development_experiment import encoded

        if (
            type(value) is not dict
            or set(value) != {"contract_revision", "variant", "transform_source", "model"}
            or value["contract_revision"] != REVISION
        ):
            raise ValueError("matched_ar_variant_closed_state_schema")
        result = cls(
            value["variant"],
            MatchedGaussian.from_dict(value["transform_source"]),
            AutoregressiveInputOutputHMM.from_dict(value["model"]),
        )
        if encoded(result.to_dict()) != encoded(value):
            raise ValueError("matched_ar_variant_exact_state_required")
        return result
