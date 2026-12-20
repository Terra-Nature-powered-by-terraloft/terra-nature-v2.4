const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
const ts = require('typescript');

// Load actual TS modules without a Next.js server. Full Next build/smoke test is separate.
const root = path.resolve(__dirname, '..');
function load(relative, overrides = {}) {
  const file = path.join(root, relative);
  const source = fs.readFileSync(file, 'utf8');
  const { outputText } = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, esModuleInterop: true } });
  const mod = { exports: {} };
  const requireLocal = id => Object.hasOwn(overrides, id) ? overrides[id] : id.startsWith('.') ? load(path.relative(root, path.resolve(path.dirname(file), id + '.ts')), overrides) : require(id);
  new Function('require', 'module', 'exports', outputText)(requireLocal, mod, mod.exports);
  return mod.exports;
}

const bridge = load('lib/kappa/integration/terra-metrics-bridge.ts');
const metric = (changes = {}) => ({
  timestamp: '2026-12-20T12:00:00Z', device_id: 'demo-test',
  data_origin: 'simulation', energy_kWh: 10, heat_kWh: 7, Pel_kW: 5, ...changes
});

test('S04: context derives explicit demo ratio and labels CO2 arithmetic unverified', () => {
  const ctx = bridge.extractMetricContext(metric());
  assert.equal(ctx.efficiency_percent, 70);
  assert.equal(ctx.co2_compensation_kg, 4);
  assert.equal(ctx.status, 'healthy');
  assert.match(bridge.formatMetricContextForKappa(metric()), /kein MRV-Nachweis/);
  assert.match(bridge.generateMetricStatement(metric()), /SIMULATION/);
});
test('S04: invalid metric values yield no derived claim', () => {
  for (const bad of [null, metric({energy_kWh: NaN}), metric({heat_kWh: -1}),
    metric({Pel_kW: Infinity}), metric({timestamp: 'invalid'}), metric({device_id: ''}),
    metric({energy_kWh: Number.MIN_VALUE, heat_kWh: 10})]) {
    assert.deepEqual(bridge.extractMetricContext(bad), {status: 'error'});
    assert.match(bridge.formatMetricContextForKappa(bad), /Keine gültigen/);
  }
  assert.match(bridge.generateMetricStatement(metric({energy_kWh: NaN})), /keine Aussage/);
});
test('S04: zero energy does not fabricate percent or Infinity', () => {
  const sample = metric({energy_kWh: 0});
  const ctx = bridge.extractMetricContext(sample);
  assert.equal(ctx.status, 'degraded');
  assert.equal(ctx.efficiency_percent, undefined);
  assert.match(bridge.generateMetricStatement(sample), /nicht bestimmbar/);
  assert.equal(bridge.recommendExpertMode(sample), 'default');
  assert.match(bridge.checkMetricAnomalies(sample, []).join(' '), /nicht bestimmbar/);
});
test('S04: ratio above 100 is a demo boundary warning, not a physical verdict', () => {
  const sample = metric({heat_kWh: 11});
  assert.equal(bridge.extractMetricContext(sample).status, 'degraded');
  assert.match(bridge.checkMetricAnomalies(sample, []).join(' '), /Systemgrenzen prüfen/);
});
test('S04: unchanged positive readings yield stable trends', () => {
  const result = bridge.detectMetricTrends(metric(), [metric(), metric()]);
  assert.equal(result.length, 4);
  for (const item of result) {
    assert.equal(item.trend, 'stable');
    assert.equal(item.change_percent, 0);
  }
});
test('S04: relative trend from zero is undefined; invalid or mixed-device history rejected', () => {
  const zero = metric({energy_kWh: 0, heat_kWh: 0, Pel_kW: 0});
  for (const item of bridge.detectMetricTrends(metric(), [zero])) {
    assert.equal(item.trend, 'increasing');
    assert.equal(item.change_percent, null);
  }
  assert.deepEqual(bridge.detectMetricTrends(metric(), [metric({energy_kWh: NaN})]), []);
  assert.deepEqual(bridge.detectMetricTrends(metric(), [metric({device_id: 'other'})]), []);
});
test('S04: UTC minute anchor gives contiguous deterministic records across offset change', () => {
  const {jsonl} = load('lib/mock.ts');
  const anchor = new Date('2026-10-25T02:01:13+01:00');
  const expected = ['2026-10-25T01:01:00.000Z', '2026-10-25T01:00:00.000Z', '2026-10-25T00:59:00.000Z'];
  assert.deepEqual([0,1,2].map(n => jsonl(n,anchor).ts), expected);
  assert.deepEqual(jsonl(2, anchor), jsonl(2, new Date('2026-10-25T01:01:59Z')));
  assert.equal(anchor.toISOString(), '2026-10-25T01:01:13.000Z');
});
test('S04: export uses a single time anchor and contiguous records, bounded to 1440', async () => {
  const mock = load('lib/mock.ts');
  const anchors = [];
  class NextResponse extends Response { static json(data, options) { return Response.json(data, options); } }
  const {GET} = load('app/api/export/route.ts', {
    'next/server': {NextResponse}, '@/lib/mock': {...mock, jsonl(n, anchor) {
      anchors.push(anchor); return mock.jsonl(n, anchor);
    }}
  });
  const result = await GET({nextUrl: new URL('https://example.invalid/api/export?format=jsonl&minutes=9999')});
  assert.equal(result.status, 200);
  const rows = (await result.text()).trim().split('\n').map(JSON.parse);
  assert.equal(rows.length, 1440);
  assert.ok(anchors[0] instanceof Date);
  assert.ok(anchors.every(anchor => anchor === anchors[0]));
  assert.equal(new Set(rows.map(r => r.ts)).size, 1440);
  for (let i=0; i<rows.length; i++) {
    const row = rows[i];
    assert.equal(row.data_origin, 'simulation');
    if (i) assert.equal(Date.parse(row.ts) - Date.parse(rows[i-1].ts), 60000);
    const independent = JSON.stringify(['terra-demo-v1','simulation',row.ts,row.device,row.energy_kWh.toFixed(3),row.heat_kWh.toFixed(3)]);
    assert.equal(row.proof_id, createHash('sha256').update(independent).digest('hex'));
  }
});

test('S04: anomaly rules detect high power and zero heat relative to same-device history', () => {
  const anomalies = bridge.checkMetricAnomalies(metric({Pel_kW: 8, heat_kWh: 0}), [metric(), metric()]);
  assert.equal(anomalies.length, 2);
  assert.match(anomalies[0], /150%/);
  assert.match(anomalies[1], /Wärmeerzeugung liegt bei null/);
  assert.deepEqual(bridge.checkMetricAnomalies(metric(), [metric(),metric()]), []);
  assert.match(bridge.checkMetricAnomalies(metric(), [metric({device_id: 'other'})])[0], /nicht vergleichbare/);
});
