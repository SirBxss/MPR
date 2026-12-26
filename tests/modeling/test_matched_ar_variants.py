"""Check both new sampler interfaces with the native AIOHMM engine."""

from copy import deepcopy
import unittest

import numpy as np

from lane_residuals.modeling import matched_ar_variants as variants
from lane_residuals.modeling.aiohmm import AutoregressiveInputOutputHMM
from lane_residuals.modeling.matched_one_state_ar import CONFIGURATION, fit_one_state_ar, padded_blocks
from tests.modeling.test_matched_one_state_ar import base, block


class MatchedARVariantTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        transform = base(160)
        training = padded_blocks([block(rows=160)], transform)
        cls.states = {}
        for variant, config in variants.CONFIGS.items():
            native = AutoregressiveInputOutputHMM(config)
            native.fit(training)
            cls.states[variant] = variants.MatchedARVariant(variant, transform, native)

    def test_recipes_are_distinct_and_keep_the_original_numerical_choices(self):
        frozen = variants.CONFIGS["frozen_cap_ar"]
        switching = variants.CONFIGS["two_state_aiohmm"]
        self.assertEqual(frozen.maximum_absolute_autoregression, CONFIGURATION["maximum_absolute_autoregression"])
        self.assertEqual(frozen.covariance_diagonal_shrinkage, 0.15)
        self.assertNotEqual(frozen.covariance_diagonal_shrinkage, CONFIGURATION["covariance_diagonal_shrinkage"])
        self.assertEqual(switching.state_count, 2)
        self.assertEqual(switching.maximum_absolute_autoregression, 0.98)
        self.assertEqual(switching.convergence_tolerance, 1e-3)
        self.assertTrue(self.states["two_state_aiohmm"].model.has_latent_state_switching)
        self.assertFalse(self.states["frozen_cap_ar"].model.has_latent_state_switching)

    def test_frozen_cap_is_a_covariance_variant_of_the_accepted_one_state_fit(self):
        accepted, _ = fit_one_state_ar(base(160), [block(rows=160)])
        old, new = accepted.model, self.states["frozen_cap_ar"].model
        np.testing.assert_array_equal(new.emission_coefficients, old.emission_coefficients)
        np.testing.assert_array_equal(new.autoregressive_coefficients, old.autoregressive_coefficients)
        np.testing.assert_array_equal(new.to_dict()["initial_emission_coefficients"],
                                      old.to_dict()["initial_emission_coefficients"])
        innovation = old.covariances[0]
        self.assertGreater(np.linalg.eigvalsh(innovation)[0], 1e-5)
        np.testing.assert_allclose(new.covariances[0], 0.85 * innovation + 0.15 * np.diag(np.diag(innovation)),
                                   atol=1e-12, rtol=0)

    def test_roundtrip_free_running_draws_preserve_causality_and_resets(self):
        conditions = np.zeros((12, 6))
        changed = conditions.copy()
        changed[4:6] = 3.0
        args = {"sample_count": 8, "seed": 123}
        for name, state in self.states.items():
            with self.subTest(variant=name):
                original = state.sample(conditions, [0, 6, 12], **args)
                restored = variants.MatchedARVariant.from_dict(state.to_dict())
                np.testing.assert_array_equal(original, restored.sample(conditions, [0, 6, 12], **args))
                perturbed = restored.sample(changed, [0, 6, 12], **args)
                np.testing.assert_array_equal(original[:, :4], perturbed[:, :4])
                np.testing.assert_array_equal(original[:, 6:], perturbed[:, 6:])
                self.assertEqual(original.shape, (8, 12, 21))
                self.assertTrue(np.isfinite(original).all())

    def test_state_cannot_relabel_the_other_regime_or_change_fit_recipe(self):
        state = self.states["frozen_cap_ar"]
        changed = deepcopy(state.to_dict())
        changed["variant"] = "two_state_aiohmm"
        with self.assertRaisesRegex(ValueError, "fixed_configuration"):
            variants.MatchedARVariant.from_dict(changed)
        changed = deepcopy(state.to_dict())
        changed["model"]["configuration"]["covariance_diagonal_shrinkage"] = 0.0
        with self.assertRaisesRegex(ValueError, "fixed_configuration"):
            variants.MatchedARVariant.from_dict(changed)
