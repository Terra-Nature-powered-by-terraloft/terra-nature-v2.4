"""M10 checks with synthetic and FlexGeo laboratory reference data."""

import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from kappa.services.net_energy import calculate_net_energy
from kappa.services.orc_conversion import (
    InletTemperatureRange,
    OrcCurvePoint,
    OrcEfficiencyCurve,
    calculate_orc_power,
)
from kappa.services.physical_energy import GasState, VolumeFlow, evaluate_energy_stream


CURVE = OrcEfficiencyCurve(
    equipment_id='synthetic-orc-01',
    source_reference='M10-TEST-001 v1 synthetic design fixture',
    evidence='synthetic',
    efficiency_basis='gross_electric',
    hot_inlet=InletTemperatureRange(390, 410),
    cold_inlet=InletTemperatureRange(295, 305),
    points=(OrcCurvePoint(100, 0.08), OrcCurvePoint(300, 0.12), OrcCurvePoint(450, 0.14)),
)


class TestOrcPower(unittest.TestCase):
    def calculate(self, heat=200, auxiliary=3, hot=400, cold=300, curve=CURVE):
        return calculate_orc_power(absorbed_heat_kw=heat, auxiliary_electric_kw=auxiliary,
                                   hot_inlet_k=hot, cold_inlet_k=cold, curve=curve)

    def test_m10_test_001_interpolates_and_closes_both_balances(self):
        result = self.calculate()
        self.assertAlmostEqual(result.gross_electric_efficiency, 0.10)
        self.assertAlmostEqual(result.gross_electric_kw, 20)
        self.assertAlmostEqual(result.net_electric_kw, 17)
        self.assertAlmostEqual(result.thermal_remainder_kw, 180)
        self.assertAlmostEqual(result.thermal_remainder_kw + result.gross_electric_kw, result.absorbed_heat_kw)
        self.assertAlmostEqual(result.net_electric_kw + result.auxiliary_electric_kw, result.gross_electric_kw)
        self.assertEqual(result.inlet_carnot_limit, 0.25)

    def test_defines_curve_points_and_temperature_bounds_as_inclusive(self):
        for heat, efficiency in ((100, 0.08), (300, 0.12), (450, 0.14)):
            with self.subTest(heat=heat):
                result = self.calculate(heat=heat, hot=390, cold=305)
                self.assertEqual(result.gross_electric_efficiency, efficiency)

    def test_interpolates_the_local_segment(self):
        self.assertAlmostEqual(self.calculate(heat=375).gross_electric_efficiency, 0.13)

    def test_keeps_negative_net_as_electric_import(self):
        result = self.calculate(heat=100, auxiliary=10)
        self.assertEqual(result.net_electric_kw, -2)
        self.assertEqual(result.thermal_remainder_kw, 92)

    def test_zero_auxiliary_draw_is_allowed_when_explicit(self):
        self.assertEqual(self.calculate(auxiliary=0).net_electric_kw, 20)

    def test_rejects_out_of_range_heat_instead_of_extrapolating(self):
        for heat in (99.9, 450.1):
            with self.subTest(heat=heat), self.assertRaisesRegex(ValueError, 'heat is outside'):
                self.calculate(heat=heat)

    def test_rejects_invalid_heat_and_auxiliary_values(self):
        for value in (None, '', True, -1, float('nan'), float('inf')):
            with self.subTest(heat=value), self.assertRaises(ValueError):
                self.calculate(heat=value)
            with self.subTest(auxiliary=value), self.assertRaises(ValueError):
                self.calculate(auxiliary=value)
        with self.assertRaises(ValueError):
            self.calculate(heat=0)
        with self.assertRaises(ValueError):
            self.calculate(curve=None)

    def test_rejects_out_of_range_or_invalid_temperatures(self):
        for hot, cold in ((389, 300), (411, 300), (400, 294), (400, 306), (float('nan'), 300), (400, 0)):
            with self.subTest(hot=hot, cold=cold), self.assertRaises(ValueError):
                self.calculate(hot=hot, cold=cold)

    def test_preserves_curve_provenance(self):
        result = self.calculate()
        self.assertEqual(result.equipment_id, CURVE.equipment_id)
        self.assertEqual(result.curve_source_reference, CURVE.source_reference)
        self.assertEqual(result.curve_evidence, 'synthetic')

    def test_chains_sprint05_heat_balance_and_mrv_with_distinct_boundaries(self):
        upstream = evaluate_energy_stream(
            flow=VolumeFlow(2, 1.2, 'actual', GasState(400, 100000, 1)),
            outlet_temperature_k=300, heat_capacity=1.25, cold_sink_temperature_k=300,
        )
        self.assertEqual(upstream.thermal.sensible_thermal_power_kw, 300)
        # A separate, synthetic meter reading at the ORC boundary defines the transferred heat.
        result = self.calculate(heat=200)
        start = datetime(2026, 12, 21, tzinfo=timezone.utc)
        interval = calculate_net_energy(result.gross_electric_kw, result.auxiliary_electric_kw,
                                        start, start + timedelta(minutes=15))
        self.assertEqual(interval.net_kw, Decimal('17'))
        self.assertEqual(interval.net_kwh, Decimal('4.25'))


class TestOrcEfficiencyCurve(unittest.TestCase):
    def test_requires_asset_evidence_and_source(self):
        for change in ({'equipment_id': ''}, {'source_reference': ' '}, {'evidence': 'unknown'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                replace(CURVE, **change)

    def test_rejects_net_efficiency_to_avoid_double_deducting_parasitics(self):
        with self.assertRaisesRegex(ValueError, 'Only gross electric efficiency'):
            replace(CURVE, efficiency_basis='net_electric')

    def test_requires_at_least_two_strictly_increasing_points(self):
        for points in (None, (), CURVE.points[:1], CURVE.points[::-1], (CURVE.points[0], CURVE.points[0])):
            with self.subTest(points=points), self.assertRaises(ValueError):
                replace(CURVE, points=points)

    def test_copies_curve_points_so_validated_inputs_cannot_mutate(self):
        points = list(CURVE.points)
        curve = replace(CURVE, points=points)
        points.clear()
        self.assertEqual(curve.points, CURVE.points)

    def test_rejects_invalid_curve_point_values(self):
        for heat, efficiency in ((0, 0.10), (100, -0.01), (100, 1), (100, 12), (100, float('nan'))):
            with self.subTest(heat=heat, efficiency=efficiency), self.assertRaises(ValueError):
                OrcCurvePoint(heat, efficiency)

    def test_rejects_curve_over_carnot_at_least_favorable_declared_conditions(self):
        # 23% is below the 25% nominal inlet limit but above the worst corner of the declared band.
        with self.assertRaisesRegex(ValueError, 'Carnot limit'):
            replace(CURVE, points=(OrcCurvePoint(100, 0.08), OrcCurvePoint(300, 0.23)))

    def test_rejects_reversed_invalid_or_overlapping_temperature_ranges(self):
        for minimum, maximum in ((410, 390), (0, 390), (390, float('inf'))):
            with self.subTest(minimum=minimum, maximum=maximum), self.assertRaises(ValueError):
                InletTemperatureRange(minimum, maximum)
        with self.assertRaisesRegex(ValueError, 'above the cold inlet range'):
            replace(CURVE, cold_inlet=InletTemperatureRange(300, 390))


class TestFlexGeoOrcReference(unittest.TestCase):
    def test_interpolates_at_held_out_flexgeo_operating_point(self):
        # Ten-minute means at 110 °C, 7 bar evaporation and 460 rpm pump speed.
        # Fit on 25 and 27 September. The 26 September output is held out.
        low_heat, low_gross = 47.941746906292, 1.906539775
        high_heat, high_gross = 57.888344025055, 1.950030973333
        curve = OrcEfficiencyCurve(
            equipment_id='FlexGeo TUM reversible test rig',
            source_reference='doi:10.5281/zenodo.20830203, 2024-09-25 and 2024-09-27',
            evidence='measured',
            efficiency_basis='gross_electric',
            hot_inlet=InletTemperatureRange(382.15, 384.15),
            cold_inlet=InletTemperatureRange(309.15, 311.15),
            points=(
                OrcCurvePoint(low_heat, low_gross / low_heat),
                OrcCurvePoint(high_heat, high_gross / high_heat),
            ),
        )
        result = calculate_orc_power(
            absorbed_heat_kw=52.281851798346,
            auxiliary_electric_kw=0.297114571333,
            hot_inlet_k=109.914363916667 + 273.15,
            cold_inlet_k=37.226316666667 + 273.15,
            curve=curve,
        )
        measured_gross_kw = 1.899170668333
        measured_net_kw = 1.602056097
        self.assertAlmostEqual(result.gross_electric_kw, 1.940394830504, places=9)
        self.assertAlmostEqual(result.net_electric_kw, 1.643280259170, places=9)
        self.assertAlmostEqual(
            measured_gross_kw - result.auxiliary_electric_kw, measured_net_kw, places=9,
        )
        # Regression tolerance for this point, independent of metrological accuracy.
        self.assertAlmostEqual(result.net_electric_kw, measured_net_kw, delta=0.05)
