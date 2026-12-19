"""Synthetic reference case MRV-TEST-001 and input validation regressions."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from kappa.services.net_energy import calculate_net_energy

START = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
END = START + timedelta(minutes=15)


def test_mrv_test_001_net_electric_energy():
    result = calculate_net_energy(120, 20, START, END)
    assert result.start_utc == START
    assert result.end_utc == END
    assert result.duration_seconds == Decimal('900')
    assert result.net_kw == Decimal('100')
    assert result.net_kwh == Decimal('25')
    assert result == calculate_net_energy(120, 20, START, END)


@pytest.mark.parametrize('bad', [None, True, '120', -1, float('nan'), float('inf')])
@pytest.mark.parametrize('field', ['gross', 'auxiliary'])
def test_invalid_power_rejected(bad, field):
    with pytest.raises(ValueError):
        calculate_net_energy(bad if field == 'gross' else 120,
                             bad if field == 'auxiliary' else 20, START, END)


@pytest.mark.parametrize('start,end', [(START, START), (END, START), (None, END),
                                        (START.replace(tzinfo=None), END)])
def test_invalid_interval_rejected(start, end):
    with pytest.raises(ValueError):
        calculate_net_energy(120, 20, start, end)


def test_negative_net_is_not_clamped():
    assert calculate_net_energy(10, 20, START, END).net_kwh == Decimal('-2.5')


def test_equivalent_offsets_same_result():
    local = timezone(timedelta(hours=1))
    assert calculate_net_energy(120, 20, START, END.astimezone(local)) == calculate_net_energy(120, 20, START, END)
