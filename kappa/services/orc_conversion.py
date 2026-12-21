"""M10: steady-state gross and net electric power from an ORC performance curve."""

from bisect import bisect_left
from dataclasses import dataclass
from typing import Literal

from .physical_energy import Number, _nonnegative, _positive, carnot_limit


@dataclass(frozen=True)
class OrcCurvePoint:
    absorbed_heat_kw: float
    gross_electric_efficiency: float

    def __post_init__(self) -> None:
        object.__setattr__(self, 'absorbed_heat_kw', _positive(self.absorbed_heat_kw, 'absorbed_heat_kw'))
        efficiency = _nonnegative(self.gross_electric_efficiency, 'gross_electric_efficiency')
        if efficiency >= 1:
            raise ValueError('Gross electric efficiency must be a fraction below one')
        object.__setattr__(self, 'gross_electric_efficiency', efficiency)


@dataclass(frozen=True)
class InletTemperatureRange:
    minimum_k: float
    maximum_k: float

    def __post_init__(self) -> None:
        minimum = _positive(self.minimum_k, 'minimum_k')
        maximum = _positive(self.maximum_k, 'maximum_k')
        if minimum > maximum:
            raise ValueError('Minimum inlet temperature must not exceed the maximum')
        object.__setattr__(self, 'minimum_k', minimum)
        object.__setattr__(self, 'maximum_k', maximum)


@dataclass(frozen=True)
class OrcEfficiencyCurve:
    equipment_id: str
    source_reference: str
    evidence: Literal['manufacturer', 'measured', 'synthetic']
    efficiency_basis: Literal['gross_electric']
    hot_inlet: InletTemperatureRange
    cold_inlet: InletTemperatureRange
    points: tuple[OrcCurvePoint, ...]

    def __post_init__(self) -> None:
        for field in ('equipment_id', 'source_reference'):
            value = getattr(self, field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f'{field} must identify the curve and its provenance')
            object.__setattr__(self, field, value.strip())
        if self.evidence not in ('manufacturer', 'measured', 'synthetic'):
            raise ValueError('Curve evidence must be manufacturer, measured or synthetic')
        if self.efficiency_basis != 'gross_electric':
            raise ValueError('Only gross electric efficiency curves support a separate auxiliary load deduction')
        if not isinstance(self.hot_inlet, InletTemperatureRange) or not isinstance(self.cold_inlet, InletTemperatureRange):
            raise ValueError('Curve requires hot and cold inlet temperature ranges')
        if self.hot_inlet.minimum_k <= self.cold_inlet.maximum_k:
            raise ValueError('Hot inlet range must lie above the cold inlet range')
        try:
            points = tuple(self.points)
        except TypeError as error:
            raise ValueError('Curve requires at least two ORC curve points') from error
        if len(points) < 2 or any(not isinstance(point, OrcCurvePoint) for point in points):
            raise ValueError('Curve requires at least two ORC curve points')
        if any(first.absorbed_heat_kw >= second.absorbed_heat_kw for first, second in zip(points, points[1:])):
            raise ValueError('Curve heat input values must be strictly increasing')
        # A curve fitted only against heat input must remain plausible throughout its declared temperature band.
        for point in points:
            carnot_limit(hot_temperature_k=self.hot_inlet.minimum_k,
                         cold_temperature_k=self.cold_inlet.maximum_k,
                         assumed_efficiency=point.gross_electric_efficiency)
        object.__setattr__(self, 'points', points)


@dataclass(frozen=True)
class OrcPower:
    absorbed_heat_kw: float
    gross_electric_efficiency: float
    gross_electric_kw: float
    auxiliary_electric_kw: float
    net_electric_kw: float
    thermal_remainder_kw: float
    inlet_carnot_limit: float
    equipment_id: str
    curve_source_reference: str
    curve_evidence: Literal['manufacturer', 'measured', 'synthetic']


def calculate_orc_power(*, absorbed_heat_kw: Number, auxiliary_electric_kw: Number,
                        hot_inlet_k: Number, cold_inlet_k: Number, curve: OrcEfficiencyCurve) -> OrcPower:
    """Use actual heat transferred at the ORC boundary and auxiliary draw on the same basis."""
    if not isinstance(curve, OrcEfficiencyCurve):
        raise ValueError('An ORC efficiency curve is required')
    heat = _positive(absorbed_heat_kw, 'absorbed_heat_kw')
    auxiliary = _nonnegative(auxiliary_electric_kw, 'auxiliary_electric_kw')
    hot = _positive(hot_inlet_k, 'hot_inlet_k')
    cold = _positive(cold_inlet_k, 'cold_inlet_k')
    if not curve.hot_inlet.minimum_k <= hot <= curve.hot_inlet.maximum_k:
        raise ValueError('Hot inlet temperature is outside the curve range')
    if not curve.cold_inlet.minimum_k <= cold <= curve.cold_inlet.maximum_k:
        raise ValueError('Cold inlet temperature is outside the curve range')

    points = curve.points
    if not points[0].absorbed_heat_kw <= heat <= points[-1].absorbed_heat_kw:
        raise ValueError('Absorbed heat is outside the curve range')
    upper_index = bisect_left(points, heat, key=lambda point: point.absorbed_heat_kw)
    upper = points[upper_index]
    if heat == upper.absorbed_heat_kw:
        efficiency = upper.gross_electric_efficiency
    else:
        lower = points[upper_index - 1]
        fraction = (heat - lower.absorbed_heat_kw) / (upper.absorbed_heat_kw - lower.absorbed_heat_kw)
        efficiency = lower.gross_electric_efficiency + fraction * (
            upper.gross_electric_efficiency - lower.gross_electric_efficiency)

    limit = carnot_limit(hot_temperature_k=hot, cold_temperature_k=cold, assumed_efficiency=efficiency)
    gross = heat * efficiency
    return OrcPower(
        absorbed_heat_kw=heat,
        gross_electric_efficiency=efficiency,
        gross_electric_kw=gross,
        auxiliary_electric_kw=auxiliary,
        net_electric_kw=gross - auxiliary,
        thermal_remainder_kw=heat - gross,
        inlet_carnot_limit=limit,
        equipment_id=curve.equipment_id,
        curve_source_reference=curve.source_reference,
        curve_evidence=curve.evidence,
    )
