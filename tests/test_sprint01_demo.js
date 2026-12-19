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

test('synthetic snapshot and record carry explicit provenance', () => {
  const { sample, jsonl } = load('lib/mock.ts');
  const snapshot = sample();
  const record = jsonl();
  assert.equal(snapshot.data_origin, 'simulation');
  assert.match(snapshot.device_id, /^demo-/);
  assert.equal(record.data_origin, 'simulation');
  assert.equal(record.hash_scheme, 'terra-demo-v1');
});

test('demo hash can be recomputed from exported values, changes on alteration', () => {
  const { jsonl } = load('lib/mock.ts');
  const { canonicalDemoPayload } = load('lib/demo-proof.ts');
  const digest = s => createHash('sha256').update(s).digest('hex');
  for (const ago of [0, 1, 59, 120, 1440]) {
    const r = jsonl(ago);
    // Independent representation, not just reuse of the production helper.
    const independent = JSON.stringify(['terra-demo-v1', 'simulation', r.ts, r.device, r.energy_kWh.toFixed(3), r.heat_kWh.toFixed(3)]);
    assert.equal(digest(independent), r.proof_id);
    assert.notEqual(digest(canonicalDemoPayload(r.ts, r.device, r.energy_kWh + 1, r.heat_kWh)), r.proof_id);
  }
});

test('non-finite demo values are rejected', () => {
  const { canonicalDemoPayload } = load('lib/demo-proof.ts');
  assert.throws(() => canonicalDemoPayload('2026-01-01T00:00:00Z', 'demo', Infinity, 1));
});

test('CSV and JSONL export label simulation and hash scheme', async () => {
  const mock = load('lib/mock.ts');
  class NextResponse extends Response { static json(data, options) { return Response.json(data, options); } }
  const { GET } = load('app/api/export/route.ts', { 'next/server': { NextResponse }, '@/lib/mock': mock });
  const request = format => ({ nextUrl: new URL(`https://example.invalid/api/export?minutes=1&format=${format}`) });
  const csv = await GET(request('csv'));
  assert.equal(csv.status, 200);
  assert.match(csv.headers.get('Content-Disposition'), /SIMULATION/);
  const rows = (await csv.text()).trim().split('\n');
  assert.match(rows[0], /data_origin,hash_scheme$/);
  assert.match(rows[1], /,simulation,terra-demo-v1$/);
  const response = await GET(request('jsonl'));
  assert.equal(response.status, 200);
  assert.match(response.headers.get('Content-Disposition'), /SIMULATION/);
  assert.equal(JSON.parse((await response.text()).trim()).data_origin, 'simulation');
});

test('production client refuses request even when enable flag is true', async () => {
  const old = process.env.NODE_ENV, flag = process.env.NEXT_PUBLIC_KAPPA_ENABLED;
  const oldFetch = global.fetch;
  let calls = 0;
  try {
    process.env.NODE_ENV = 'production';
    process.env.NEXT_PUBLIC_KAPPA_ENABLED = 'true';
    global.fetch = async () => { calls++; throw new Error('must not fetch'); };
    const { KappaClient } = load('lib/kappa/client.ts');
    const client = new KappaClient({ api_url: 'https://example.invalid', enabled: true });
    assert.equal(client.isEnabled(), false);
    await assert.rejects(client.health(), /disabled/);
    await assert.rejects(client.transcribeAudio(new Blob(['demo'])), /disabled/);
    assert.equal(calls, 0);
  } finally {
    if (old === undefined) delete process.env.NODE_ENV; else process.env.NODE_ENV = old;
    if (flag === undefined) delete process.env.NEXT_PUBLIC_KAPPA_ENABLED; else process.env.NEXT_PUBLIC_KAPPA_ENABLED = flag;
    global.fetch = oldFetch;
  }
});

test('SSE cancellation clears both interval and timeout', async () => {
  const mock = load('lib/mock.ts');
  const saved = [global.setInterval, global.clearInterval, global.setTimeout, global.clearTimeout];
  const cleared = [];
  try {
    global.setInterval = () => 101;
    global.setTimeout = () => 102;
    global.clearInterval = id => cleared.push(id);
    global.clearTimeout = id => cleared.push(id);
    const { GET } = load('app/api/stream/route.ts', { 'next/server': {}, '@/lib/mock': mock });
    const response = await GET({ signal: new AbortController().signal });
    const reader = response.body.getReader();
    const first = await reader.read();
    assert.match(new TextDecoder().decode(first.value), /connected/);
    await reader.cancel();
    assert.ok(cleared.includes(101));
    assert.ok(cleared.includes(102));
  } finally {
    [global.setInterval, global.clearInterval, global.setTimeout, global.clearTimeout] = saved;
  }
});

test('screenshot feature fails closed instead of returning a fabricated image', async () => {
  const { captureScreenshot } = load('lib/kappa/vision.ts');
  await assert.rejects(captureScreenshot(), /not available/);
});
