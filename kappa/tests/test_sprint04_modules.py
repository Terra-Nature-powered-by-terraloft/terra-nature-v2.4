"""Synthetic evidence only; no plant, external API or certification."""
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from kappa.services.net_energy import calculate_net_energy
from kappa.utils.audit import AuditLogger
from kappa.config import config

START = datetime(2026, 12, 20, 12, tzinfo=timezone.utc)


def test_s04_partition_conserves_net_energy():
    end = START + timedelta(minutes=15)
    split = START + timedelta(minutes=6)
    whole = calculate_net_energy(120, 20, START, end)
    a = calculate_net_energy(120, 20, START, split)
    b = calculate_net_energy(120, 20, split, end)
    assert a.net_kwh == Decimal('10')
    assert b.net_kwh == Decimal('15')
    assert a.net_kwh + b.net_kwh == whole.net_kwh == Decimal('25')


def test_s04_signed_net_consumption_offsets_generation():
    split = START + timedelta(minutes=15)
    end = split + timedelta(minutes=15)
    generation = calculate_net_energy(120, 20, START, split)
    consumption = calculate_net_energy(0, 40, split, end)
    assert generation.net_kwh == Decimal('25')
    assert consumption.net_kwh == Decimal('-10')
    assert generation.net_kwh + consumption.net_kwh == Decimal('15')


def test_s04_subsecond_interval_has_correct_units():
    result = calculate_net_energy(7200, 0, START, START + timedelta(milliseconds=500))
    assert result.duration_seconds == Decimal('0.5')
    assert result.net_kwh == Decimal('1')


def test_s04_dst_repeated_wall_time_has_real_elapsed_hour():
    berlin = ZoneInfo('Europe/Berlin')
    start = datetime(2026, 10, 25, 2, 0, tzinfo=berlin, fold=0)
    end = start.replace(fold=1)
    result = calculate_net_energy(12, 2, start, end)
    assert result.duration_seconds == Decimal('3600')
    assert result.net_kwh == Decimal('10')


def test_s04_audit_appends_and_retains_prior_bytes(tmp_path, monkeypatch):
    monkeypatch.setattr(config, 'enable_audit', True)
    path = tmp_path / 'evidence.jsonl'
    logger = AuditLogger(str(path))
    logger.log_query('synthetic private input', 'default', 'demo')
    first = path.read_bytes()
    logger.log_validation('synthetic statement', ['mrv'], {'approved': False, 'level': 'not_validated'}, 'demo')
    assert path.read_bytes().startswith(first)
    records = [json.loads(line) for line in path.read_text().splitlines()]
    assert len(records) == 2
    assert [r['event_type'] for r in records] == ['query', 'validation']
    assert all(r['timestamp'].endswith('Z') for r in records)
    assert records[1]['approved'] is False
    assert records[1]['approval_level'] == 'not_validated'
    assert 'synthetic private input' not in path.read_text()
    assert AuditLogger(str(path)).get_recent_events(2) == records


def test_s04_audit_endpoint_returns_exact_local_evidence(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from kappa.main import app

    path = tmp_path / 'api-evidence.jsonl'
    monkeypatch.setattr(config, 'environment', 'development')
    monkeypatch.setattr(config, 'enable_audit', True)
    monkeypatch.setattr(config, 'audit_path', str(path))
    logger = AuditLogger(str(path))
    logger.log_query('synthetic query', 'default', 'demo')
    logger.log_validation('synthetic statement', ['mrv'], {'approved': False, 'level': 'not_validated'}, 'demo')
    with TestClient(app) as client:
        response = client.get('/api/kappa/audit-log?limit=1')
        assert response.status_code == 200
        records = response.json()
        assert len(records) == 1
        assert records[0]['user'] == 'demo'
        assert records[0]['event_type'] == 'validation'
        assert records[0]['approved'] is False
        assert records[0]['approval_level'] == 'not_validated'
        monkeypatch.setattr(config, 'environment', 'production')
        assert client.get('/api/kappa/audit-log').status_code == 503
