import { createHmac } from 'node:crypto';
import { describe, expect, it } from 'vitest';
import { buildApp } from '../src/app.js';
import { loadEnv } from '../src/config/env.js';
import { SqliteAlertStore } from '../src/db/store.js';
import { MemoryIngestQueue } from '../src/queue/ingestQueue.js';
import { createLogger } from '../src/utils/logger.js';

function makeTestEnv() {
  return loadEnv({
    NODE_ENV: 'test',
    LOG_LEVEL: 'silent',
    NOTIFY_API_KEY: 'test-api-key',
    NOTIFY_HMAC_SECRET: 'test-hmac-secret',
    DB_DRIVER: 'sqlite',
    SQLITE_PATH: ':memory:',
    QUEUE_MODE: 'memory',
    MQTT_ENABLED: 'false',
    COOLDOWN_WINDOW_SEC: '60',
  });
}

describe('HTTP API & Auth', () => {
  it('enforces X-API-Key or X-Signature-256 and returns 202 Accepted on valid ingest', async () => {
    const env = makeTestEnv();
    const store = new SqliteAlertStore(':memory:');
    const ctx = await buildApp({
      env,
      store,
      routingConfig: { channels: {}, rules: [] },
      logger: createLogger('silent'),
    });

    const payload = {
      event_id: 'evt-api-1',
      source: 'perimeter-ai-nvr',
      category: 'intrusion',
      event_type: 'intrusion.detected',
      severity: 'critical',
      timestamp: new Date().toISOString(),
      device_id: 'CAM-GATE-01',
      message: 'Intrusion detected at North Gate',
      metadata: { zone: 'North Gate' },
    };

    // 1. Unauthenticated -> 401
    const unauth = await ctx.app.inject({
      method: 'POST',
      url: '/api/v1/alerts',
      payload,
    });
    expect(unauth.statusCode).toBe(401);

    // 2. X-API-Key -> 202 Accepted
    const accepted = await ctx.app.inject({
      method: 'POST',
      url: '/api/v1/alerts',
      headers: { 'x-api-key': 'test-api-key' },
      payload,
    });
    expect(accepted.statusCode).toBe(202);
    expect(accepted.json()).toEqual({ accepted: true, event_id: 'evt-api-1' });

    // Drain in-memory queue
    await (ctx.queue as MemoryIngestQueue).drain();

    // 3. HMAC signature -> 202 Accepted
    const payload2 = { ...payload, event_id: 'evt-api-2', event_type: 'power.mains_failed', category: 'power' };
    const rawBody = JSON.stringify(payload2);
    const sig = createHmac('sha256', 'test-hmac-secret').update(rawBody).digest('hex');

    const hmacRes = await ctx.app.inject({
      method: 'POST',
      url: '/api/v1/alerts',
      headers: {
        'content-type': 'application/json',
        'x-signature-256': `sha256=${sig}`,
      },
      payload: rawBody,
    });
    expect(hmacRes.statusCode).toBe(202);
    await (ctx.queue as MemoryIngestQueue).drain();

    // 4. List, Detail, Ack, Healthz
    const listRes = await ctx.app.inject({
      method: 'GET',
      url: '/api/v1/alerts',
      headers: { 'x-api-key': 'test-api-key' },
    });
    expect(listRes.statusCode).toBe(200);
    const listJson = listRes.json() as { count: number; items: Array<{ id: string; status: string }> };
    expect(listJson.count).toBe(2);

    const firstId = listJson.items[0].id;
    const detailRes = await ctx.app.inject({
      method: 'GET',
      url: `/api/v1/alerts/${firstId}`,
      headers: { 'x-api-key': 'test-api-key' },
    });
    expect(detailRes.statusCode).toBe(200);

    const ackRes = await ctx.app.inject({
      method: 'POST',
      url: `/api/v1/alerts/${firstId}/ack`,
      headers: { 'x-api-key': 'test-api-key' },
      payload: { acknowledged_by: 'operator-1' },
    });
    expect(ackRes.statusCode).toBe(200);
    expect(ackRes.json().incident.status).toBe('acknowledged');

    const healthRes = await ctx.app.inject({ method: 'GET', url: '/healthz' });
    expect(healthRes.statusCode).toBe(200);
    expect(healthRes.json().ok).toBe(true);

    const uiRes = await ctx.app.inject({ method: 'GET', url: '/' });
    expect(uiRes.statusCode).toBe(200);
    expect(uiRes.headers['content-type']).toContain('text/html');
    expect(uiRes.body).toContain('dev-notify');

    const chRes = await ctx.app.inject({
      method: 'GET',
      url: '/api/v1/channels',
      headers: { 'x-api-key': 'test-api-key' },
    });
    expect(chRes.statusCode).toBe(200);
    expect(chRes.json()).toHaveProperty('channels');
    expect(chRes.json()).toHaveProperty('rules');

    await ctx.app.close();
    await ctx.queue.stop();
    await ctx.store.close();
  });
});
