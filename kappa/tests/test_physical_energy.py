"""Synthetic reference cases for M06–M08 and the combined calculation."""

import unittest
from dataclasses import replace
from decimal import Decimal

from kappa.services.physical_energy import (
    GasState,
    SpecificHeatPoint,
    VolumeFlow,
    calculate_thermal_power,
    carnot_limit,
    evaluate_energy_stream,
    resolve_mass_flow,
)


INLET = GasState(400, 100000, 1)
ACTUAL = VolumeFlow(2, Decimal('1.2'), 'actual', INLET)
CP_TABLE = (SpecificHeatPoint(300, 1), SpecificHeatPoint(350, 1.4), SpecificHeatPoint(400, 1.2))


class TestMassFlow(unittest.TestCase):
    def test_actual_flow_uses_matching_density(self):
        result = resolve_mass_flow(ACTUAL)
        self.assertAlmostEqual(result.mass_flow_kg_s, 2.4)
        self.assertEqual(result.actual_volume_flow_m3_s, 2)
        self.assertEqual(result.actual_density_kg_m3, 1.2)

    def test_normal_flow_conserves_mass_and_uses_pressure_temperature_and_z(self):
        reference = GasState(300, 100000, 1)
        operating = GasState(450, 200000, 0.8)
        result = resolve_mass_flow(VolumeFlow(2, 1.2, 'normal', operating, reference))
        self.assertAlmostEqual(result.mass_flow_kg_s, 2.4)
        self.assertAlmostEqual(result.actual_volume_flow_m3_s, 1.2)
        self.assertAlmostEqual(result.actual_density_kg_m3, 2.0)
        self.assertAlmostEqual(result.actual_volume_flow_m3_s * result.actual_density_kg_m3, 2.4)

    def test_actual_and_normal_measurements_of_the_same_stream_agree(self):
        reference = GasState(300, 100000, 1)
        normalized = VolumeFlow(2, 1.2, 'normal', INLET, reference)
        measured = VolumeFlow(8 / 3, 0.9, 'actual', INLET)
        first = resolve_mass_flow(normalized)
        second = resolve_mass_flow(measured)
        self.assertAlmostEqual(first.mass_flow_kg_s, second.mass_flow_kg_s)
        self.assertAlmostEqual(first.actual_volume_flow_m3_s, second.actual_volume_flow_m3_s)
        self.assertAlmostEqual(first.actual_density_kg_m3, second.actual_density_kg_m3)

    def test_no_flow_preserves_density(self):
        reference = GasState(300, 100000, 1)
        result = resolve_mass_flow(VolumeFlow(0, 1.2, 'normal', INLET, reference))
        self.assertEqual(result.mass_flow_kg_s, 0)
        self.assertEqual(result.actual_volume_flow_m3_s, 0)
        self.assertAlmostEqual(result.actual_density_kg_m3, 0.9)

    def test_requires_unambiguous_flow_basis_and_operating_state(self):
        for flow in (replace(ACTUAL, basis='normal'), replace(ACTUAL, basis='unknown'),
                     replace(ACTUAL, reference_state=INLET), replace(ACTUAL, operating_state=None)):
            with self.subTest(flow=flow), self.assertRaises(ValueError):
                resolve_mass_flow(flow)

    def test_rejects_bad_flow_or_density(self):
        for field in ('volume_flow_m3_s', 'density_kg_m3_at_flow_basis'):
            for value in (None, True, '2', -1, float('nan'), float('inf')):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    resolve_mass_flow(replace(ACTUAL, **{field: value}))
        with self.assertRaises(ValueError):
            resolve_mass_flow(replace(ACTUAL, density_kg_m3_at_flow_basis=0))

    def test_requires_positive_finite_absolute_state(self):
        for index in range(3):
            for invalid in (0, -1, float('inf'), float('nan'), True):
                state = [400, 100000, 1]
                state[index] = invalid
                with self.subTest(state=state), self.assertRaises(ValueError):
                    GasState(*state)

    def test_refuses_nonfinite_mass_flow_result(self):
        with self.assertRaisesRegex(ValueError, 'mass_flow_kg_s'):
            resolve_mass_flow(replace(ACTUAL, volume_flow_m3_s=1e308, density_kg_m3_at_flow_basis=2))


class TestThermalPower(unittest.TestCase):
    def calculate(self, cp=CP_TABLE, mass=2.4, inlet=400, outlet=300):
        return calculate_thermal_power(mass_flow_kg_s=mass, inlet_temperature_k=inlet,
                                       outlet_temperature_k=outlet, heat_capacity=cp)

    def test_constant_cp_matches_registry_fixture(self):
        result = self.calculate(cp=1, mass=2)
        self.assertAlmostEqual(result.enthalpy_drop_kj_kg, 100)
        self.assertAlmostEqual(result.sensible_thermal_power_kw, 200)

    def test_integrates_across_changes_in_cp_slope(self):
        result = self.calculate()
        self.assertAlmostEqual(result.enthalpy_drop_kj_kg, 125)
        self.assertAlmostEqual(result.sensible_thermal_power_kw, 300)

    def test_integrates_interpolated_endpoints_within_table(self):
        result = self.calculate(inlet=375, outlet=325)
        self.assertAlmostEqual(result.enthalpy_drop_kj_kg, 66.25)
        self.assertAlmostEqual(result.sensible_thermal_power_kw, 159)

    def test_enthalpy_and_power_are_additive_across_cooling_stages(self):
        first = self.calculate(outlet=350)
        second = self.calculate(inlet=350)
        whole = self.calculate()
        self.assertAlmostEqual(first.enthalpy_drop_kj_kg + second.enthalpy_drop_kj_kg,
                               whole.enthalpy_drop_kj_kg)
        self.assertAlmostEqual(first.sensible_thermal_power_kw + second.sensible_thermal_power_kw,
                               whole.sensible_thermal_power_kw)

    def test_zero_flow_or_temperature_drop_yields_zero_power(self):
        self.assertEqual(self.calculate(mass=0).sensible_thermal_power_kw, 0)
        self.assertEqual(self.calculate(outlet=400).sensible_thermal_power_kw, 0)

    def test_rejects_heating_invalid_temperatures_and_negative_mass_flow(self):
        for parameters in ({'outlet': 401}, {'inlet': 0}, {'outlet': -1}, {'inlet': float('nan')}, {'mass': -1}):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                self.calculate(**parameters)

    def test_rejects_cp_extrapolation(self):
        for parameters in ({'outlet': 299}, {'inlet': 401}):
            with self.subTest(parameters=parameters), self.assertRaisesRegex(ValueError, 'covered'):
                self.calculate(**parameters)

    def test_rejects_invalid_cp_models(self):
        for model in (0, -1, None, '1.2', True, float('inf'), (), (CP_TABLE[0],), CP_TABLE[::-1],
                      (CP_TABLE[0], CP_TABLE[0]), ((300, 1), (400, 1.2))):
            with self.subTest(model=model), self.assertRaises(ValueError):
                self.calculate(cp=model)
        with self.assertRaises(ValueError):
            SpecificHeatPoint(350, float('nan'))


class TestCarnotLimiter(unittest.TestCase):
    def test_calculates_25_percent_and_accepts_exact_boundary(self):
        self.assertEqual(carnot_limit(hot_temperature_k=400, cold_temperature_k=300,
                                      assumed_efficiency=0.25), 0.25)

    def test_rejects_30_percent_at_the_same_temperatures(self):
        with self.assertRaisesRegex(ValueError, 'exceeds the Carnot limit'):
            carnot_limit(hot_temperature_k=400, cold_temperature_k=300, assumed_efficiency=0.30)

    def test_equal_temperatures_allow_only_zero_efficiency(self):
        self.assertEqual(carnot_limit(hot_temperature_k=300, cold_temperature_k=300,
                                      assumed_efficiency=0), 0)
        with self.assertRaisesRegex(ValueError, 'exceeds the Carnot limit'):
            carnot_limit(hot_temperature_k=300, cold_temperature_k=300, assumed_efficiency=0.01)

    def test_rejects_invalid_efficiency_and_reservoir_temperatures(self):
        for efficiency in (-0.01, float('nan'), float('inf'), True, '0.2', 25):
            with self.subTest(efficiency=efficiency), self.assertRaises(ValueError):
                carnot_limit(hot_temperature_k=400, cold_temperature_k=300, assumed_efficiency=efficiency)
        for hot, cold in ((300, 400), (400, 0), (400, -1), (0, 300), (float('inf'), 300)):
            with self.subTest(hot=hot, cold=cold), self.assertRaises(ValueError):
                carnot_limit(hot_temperature_k=hot, cold_temperature_k=cold)


class TestPhysicalEnergyStream(unittest.TestCase):
    def test_synthetic_reference_chain(self):
        result = evaluate_energy_stream(flow=ACTUAL, outlet_temperature_k=300, heat_capacity=CP_TABLE,
                                        cold_sink_temperature_k=300, assumed_efficiency=0.20)
        self.assertAlmostEqual(result.mass_flow.mass_flow_kg_s, 2.4)
        self.assertAlmostEqual(result.thermal.enthalpy_drop_kj_kg, 125)
        self.assertAlmostEqual(result.thermal.sensible_thermal_power_kw, 300)
        self.assertAlmostEqual(result.inlet_carnot_limit, 0.25)

    def test_combined_calculation_propagates_the_carnot_rejection(self):
        with self.assertRaisesRegex(ValueError, 'exceeds the Carnot limit'):
            evaluate_energy_stream(flow=ACTUAL, outlet_temperature_k=300, heat_capacity=CP_TABLE,
                                   cold_sink_temperature_k=300, assumed_efficiency=0.30)
