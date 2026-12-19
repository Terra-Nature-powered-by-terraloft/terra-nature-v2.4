/** Local-only smoke test for an already built Next.js demo; never contacts Render. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { spawn } from 'node:child_process';
import { createServer } from 'node:net';
import { once } from 'node:events';
import { setTimeout as sleep } from 'node:timers/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const socket = createServer();
socket.listen(0, '127.0.0.1');
await once(socket, 'listening');
const port = socket.address().port;
await new Promise((resolve, reject) => socket.close(err => err ? reject(err) : resolve()));
const base = 'http://127.0.0.1:' + port;
const child = spawn(process.execPath, [path.join(root, 'node_modules/next/dist/bin/next'), 'start', '--hostname', '127.0.0.1', '--port', String(port)], {
  cwd: root,
  env: { ...process.env, NODE_ENV: 'production', NEXT_PUBLIC_KAPPA_ENABLED: 'false', NEXT_TELEMETRY_DISABLED: '1' },
  stdio: 'inherit',
});
const request = (route, ms = 5000) => fetch(base + route, { signal: AbortSignal.timeout(ms), redirect: 'manual' });
const verify = r => {
  assert.equal(r.data_origin, 'simulation');
  assert.equal(r.hash_scheme, 'terra-demo-v1');
  const canonical = JSON.stringify(['terra-demo-v1', 'simulation', r.ts, r.device, Number(r.energy_kWh).toFixed(3), Number(r.heat_kWh).toFixed(3)]);
  assert.equal(r.proof_id, createHash('sha256').update(canonical).digest('hex'));
};
try {
  let healthy = false;
  for (let i = 0; i < 30; i++) {
    if (child.exitCode !== null) throw Error('Next exited: ' + child.exitCode);
    try { const r = await request('/api/healthz', 1000); if (r.ok) { assert.deepEqual(await r.json(), { status: 'ok' }); healthy = true; break; } } catch (e) { if (e instanceof assert.AssertionError) throw e; }
    await sleep(1000);
  }
  assert.equal(healthy, true, 'Next failed to start');
  const snapshot = await request('/api/metrics');
  assert.equal(snapshot.status, 200);
  assert.equal((await snapshot.json()).data_origin, 'simulation');
  const jsonl = await request('/api/export?format=jsonl&minutes=3');
  assert.equal(jsonl.status, 200);
  assert.match(jsonl.headers.get('content-disposition'), /SIMULATION/);
  const records = (await jsonl.text()).trim().split('\n').map(JSON.parse);
  assert.equal(records.length, 3);
  records.forEach(verify);
  const csv = await request('/api/export?format=csv&minutes=3');
  assert.equal(csv.status, 200);
  assert.match(csv.headers.get('content-disposition'), /SIMULATION/);
  const [header, ...rows] = (await csv.text()).trim().split('\n');
  assert.equal(header, 'timestamp,device,energy_kWh,heat_kWh,proof_id,data_origin,hash_scheme');
  assert.equal(rows.length, 3);
  for (const row of rows) {
    const [ts, device, energy_kWh, heat_kWh, proof_id, data_origin, hash_scheme] = row.split(',');
    verify({ ts, device, energy_kWh, heat_kWh, proof_id, data_origin, hash_scheme });
  }
  const stream = await request('/api/stream', 7000);
  assert.equal(stream.status, 200);
  const reader = stream.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '', found = false;
  try {
    while (!found) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const frames = buffer.split('\n\n');
      buffer = frames.pop();
      for (const frame of frames) {
        if (!frame.startsWith('data: ')) continue;
        const event = JSON.parse(frame.slice(6));
        if (event.type === 'metric') { assert.equal(event.data_origin, 'simulation'); found = true; break; }
      }
    }
  } finally { await reader.cancel().catch(() => {}); }
  assert.ok(found, 'no simulated metric arrived over SSE');
  const dashboard = await request('/dashboard');
  assert.equal(dashboard.status, 200);
  assert.match(await dashboard.text(), /SIMULATION/);
  assert.equal((await request('/api/kappa/health')).status, 404);
  assert.equal((await request('/kappa-ui')).status, 404);
  assert.equal((await request('/api/export?format=invalid')).status, 400);
  console.log('Sprint 02 local HTTP smoke test passed');
} finally {
  if (child.exitCode === null) child.kill('SIGTERM');
}
