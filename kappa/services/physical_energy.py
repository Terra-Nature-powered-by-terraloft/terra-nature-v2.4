"""Steady-state, sensible-heat calculations for a single-phase gas stream."""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from math import fsum, isfinite, nextafter
from typing import Literal

Number = int | float | Decimal


def _finite(value: Number, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError(f'{name} must be a number')
    try:
        numeric = float(value)
    except (OverflowError, ValueError) as error:
        raise ValueError(f'{name} must be finite') from error
    if not isfinite(numeric):
        raise ValueError(f'{name} must be finite')
    return numeric


def _positive(value: Number, name: str) -> float:
    numeric = _finite(value, name)
    if numeric <= 0:
        raise ValueError(f'{name} must be positive')
    return numeric


def _nonnegative(value: Number, name: str) -> float:
    numeric = _finite(value, name)
    if numeric < 0:
        raise ValueError(f'{name} must be nonnegative')
    return numeric


@dataclass(frozen=True)
class GasState:
    temperature_k: Number
    pressure_pa_absolute: Number
    compressibility_factor: Number

    def __post_init__(self) -> None:
        for field in ('temperature_k', 'pressure_pa_absolute', 'compressibility_factor'):
            object.__setattr__(self, field, _positive(getattr(self, field), field))


@dataclass(frozen=True)
class VolumeFlow:
    """Volume rate and density at the same stated basis and gas composition."""

    volume_flow_m3_s: Number
    density_kg_m3_at_flow_basis: Number
    basis: Literal['actual', 'normal']
    operating_state: GasState
    reference_state: GasState | None = None


@dataclass(frozen=True)
class MassFlow:
    mass_flow_kg_s: float
    actual_volume_flow_m3_s: float
    actual_density_kg_m3: float


def resolve_mass_flow(flow: VolumeFlow) -> MassFlow:
    """M06: conserve mass when converting a reference volume to operating volume."""
    volume = _nonnegative(flow.volume_flow_m3_s, 'volume_flow_m3_s')
    density = _positive(flow.density_kg_m3_at_flow_basis, 'density_kg_m3_at_flow_basis')
    operating = flow.operating_state
    reference = flow.reference_state
    if not isinstance(operating, GasState):
        raise ValueError('Operating gas state is required')
    if flow.basis == 'actual':
        if reference is not None:
            raise ValueError('An actual volume flow must not supply a reference state')
        return MassFlow(_finite(volume * density, 'mass_flow_kg_s'), volume, density)
    if flow.basis != 'normal' or not isinstance(reference, GasState):
        raise ValueError('Use an actual flow or a normal flow with an explicit reference state')

    volume_ratio = _positive(
        (operating.temperature_k / reference.temperature_k)
        * (reference.pressure_pa_absolute / operating.pressure_pa_absolute)
        * (operating.compressibility_factor / reference.compressibility_factor),
        'actual_to_reference_volume_ratio',
    )
    return MassFlow(
        mass_flow_kg_s=_finite(volume * density, 'mass_flow_kg_s'),
        actual_volume_flow_m3_s=_finite(volume * volume_ratio, 'actual_volume_flow_m3_s'),
        actual_density_kg_m3=_positive(density / volume_ratio, 'actual_density_kg_m3'),
    )


@dataclass(frozen=True)
class SpecificHeatPoint:
    temperature_k: Number
    cp_kj_kg_k: Number

    def __post_init__(self) -> None:
        object.__setattr__(self, 'temperature_k', _positive(self.temperature_k, 'temperature_k'))
        object.__setattr__(self, 'cp_kj_kg_k', _positive(self.cp_kj_kg_k, 'cp_kj_kg_k'))


HeatCapacity = Number | Sequence[SpecificHeatPoint]


@dataclass(frozen=True)
class ThermalPower:
    enthalpy_drop_kj_kg: float
    sensible_thermal_power_kw: float


def _integrate_cp_table(points: Sequence[SpecificHeatPoint], low: float, high: float) -> float:
    if len(points) < 2 or any(not isinstance(point, SpecificHeatPoint) for point in points):
        raise ValueError('Heat capacity table requires at least two SpecificHeatPoint values')
    segments = tuple(zip(points, points[1:]))
    if any(first.temperature_k >= second.temperature_k for first, second in segments):
        raise ValueError('Heat capacity temperatures must be strictly increasing')
    if low < points[0].temperature_k or high > points[-1].temperature_k:
        raise ValueError('Cooling interval must be covered by the heat capacity table')

    contributions = []
    for first, second in segments:
        left = max(low, first.temperature_k)
        right = min(high, second.temperature_k)
        if left < right:
            # A linear cp segment integrates to its width times cp at its midpoint.
            width = right - left
            offset = (left - first.temperature_k) + width / 2
            fraction = offset / (second.temperature_k - first.temperature_k)
            mean_cp = (1 - fraction) * first.cp_kj_kg_k + fraction * second.cp_kj_kg_k
            contributions.append(width * mean_cp)
    try:
        return fsum(contributions)
    except OverflowError as error:
        raise ValueError('enthalpy_drop_kj_kg must be finite') from error


def calculate_thermal_power(*, mass_flow_kg_s: Number, inlet_temperature_k: Number,
                            outlet_temperature_k: Number, heat_capacity: HeatCapacity) -> ThermalPower:
    """M07: integrate cp over cooling at effectively constant pressure and composition."""
    mass_flow = _nonnegative(mass_flow_kg_s, 'mass_flow_kg_s')
    inlet = _positive(inlet_temperature_k, 'inlet_temperature_k')
    outlet = _positive(outlet_temperature_k, 'outlet_temperature_k')
    if outlet > inlet:
        raise ValueError('Cooling outlet temperature must not exceed inlet temperature')
    if isinstance(heat_capacity, Sequence) and not isinstance(heat_capacity, (str, bytes, bytearray)):
        enthalpy = _integrate_cp_table(tuple(heat_capacity), outlet, inlet)
    else:
        enthalpy = _positive(heat_capacity, 'cp_kj_kg_k') * (inlet - outlet)
    enthalpy = _finite(enthalpy, 'enthalpy_drop_kj_kg')
    return ThermalPower(enthalpy, _finite(mass_flow * enthalpy, 'sensible_thermal_power_kw'))


def carnot_limit(*, hot_temperature_k: Number, cold_temperature_k: Number,
                 assumed_efficiency: Number | None = None) -> float:
    """M08: return the reversible reservoir limit and reject efficiencies above it."""
    hot = _positive(hot_temperature_k, 'hot_temperature_k')
    cold = _positive(cold_temperature_k, 'cold_temperature_k')
    if cold > hot:
        raise ValueError('Cold reservoir temperature must not exceed hot reservoir temperature')
    limit = min((hot - cold) / hot, nextafter(1.0, 0.0))
    if assumed_efficiency is not None:
        efficiency = _nonnegative(assumed_efficiency, 'assumed_efficiency')
        if efficiency > limit:
            raise ValueError(f'Assumed efficiency {efficiency:g} exceeds the Carnot limit {limit:g}')
    return limit


@dataclass(frozen=True)
class PhysicalEnergy:
    mass_flow: MassFlow
    thermal: ThermalPower
    inlet_carnot_limit: float


def evaluate_energy_stream(*, flow: VolumeFlow, outlet_temperature_k: Number,
                           heat_capacity: HeatCapacity, cold_sink_temperature_k: Number,
                           assumed_efficiency: Number | None = None) -> PhysicalEnergy:
    """Combine M06–M08 for a volume measurement at the hot-stream inlet."""
    mass_flow = resolve_mass_flow(flow)
    inlet_temperature = flow.operating_state.temperature_k
    thermal = calculate_thermal_power(
        mass_flow_kg_s=mass_flow.mass_flow_kg_s,
        inlet_temperature_k=inlet_temperature,
        outlet_temperature_k=outlet_temperature_k,
        heat_capacity=heat_capacity,
    )
    limit = carnot_limit(
        hot_temperature_k=inlet_temperature,
        cold_temperature_k=cold_sink_temperature_k,
        assumed_efficiency=assumed_efficiency,
    )
    return PhysicalEnergy(mass_flow, thermal, limit)
