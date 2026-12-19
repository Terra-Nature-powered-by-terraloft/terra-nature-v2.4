"""MRV-TEST-001: electrical net energy, not a sensor or plant verification.

Inputs are interval-average gross generation and own consumption in kW,
measured over the same explicitly bounded interval. Result is signed.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, localcontext


@dataclass(frozen=True)
class NetEnergy:
    start_utc: datetime
    end_utc: datetime
    duration_seconds: Decimal
    gross_kw: Decimal
    auxiliary_kw: Decimal
    net_kw: Decimal
    net_kwh: Decimal


def _power(value: int | float | Decimal) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError('Power is required as a number in kW')
    result = Decimal(str(value))
    if not result.is_finite() or result < 0:
        raise ValueError('Power must be finite and nonnegative')
    return result


def calculate_net_energy(gross_kw: int | float | Decimal, auxiliary_kw: int | float | Decimal,
                         start: datetime, end: datetime) -> NetEnergy:
    """Convert kW to kWh via elapsed UTC time; never replace missing readings."""
    if not all(isinstance(t, datetime) and t.utcoffset() is not None for t in (start, end)):
        raise ValueError('Both interval timestamps must be timezone aware')
    start_utc, end_utc = start.astimezone(timezone.utc), end.astimezone(timezone.utc)
    delta = end_utc - start_utc
    gross, auxiliary = _power(gross_kw), _power(auxiliary_kw)
    with localcontext() as ctx:
        ctx.prec = 34
        seconds = Decimal(delta.days * 86400 + delta.seconds) + Decimal(delta.microseconds) / Decimal(1000000)
        if seconds <= 0:
            raise ValueError('Interval duration must be positive')
        net = gross - auxiliary
        energy = net * seconds / Decimal(3600)
    return NetEnergy(start_utc, end_utc, seconds, gross, auxiliary, net, energy)
