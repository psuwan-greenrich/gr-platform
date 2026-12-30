import { describe, expect, it } from 'vitest';
import { NotificationDispatcher } from '../src/channels/dispatcher.js';
import type { ChannelAdapter } from '../src/channels/types.js';
import { resolveChannelsForAlert, type RoutingConfig } from '../src/config/routing.js';
import { SqliteAlertStore } from '../src/db/store.js';
import type { IncomingAlert } from '../src/types/alert.js';
import { createLogger } from '../src/utils/logger.js';

const sampleAlert: IncomingAlert = {
  schema_version: '1.0',
  event_id: 'evt-route-1',
  source: 'solartech-plc',
  category: 'power',
  event_type: 'power.solar_failed',
  severity: 'critical',
  timestamp: new Date().toISOString(),
  device_id: 'INV-001',
  message: 'Solar DC failed',
  metadata: {},
};

describe('Routing & Retries/DLQ', () => {
  it('matches rules by category, event_type wildcard, and severity', () => {
    const cfg: RoutingConfig = {
      channels: {
        tg: { id: 'tg', adapter: 'telegram', enabled: true, config: {} },
        slack: { id: 'slack', adapter: 'slack', enabled: true, config: {} },
        disabled_ch: { id: 'disabled_ch', adapter: 'discord', enabled: false, config: {} },
      },
      rules: [
        {
          name: 'critical power',
          match: { category: ['power'], event_type: ['power.*'], severity: ['critical'] },
          channels: ['tg', 'disabled_ch'],
          stop: false,
        },
        {
          name: 'all critical',
          match: { severity: ['critical'] },
          channels: ['slack'],
          stop: true,
        },
      ],
    };

    const targets = resolveChannelsForAlert(sampleAlert, cfg);
    expect(targets.map((t) => t.id)).toEqual(['tg', 'slack']);
  });

  it('retries transient failures and succeeds on subsequent attempt', async () => {
    const store = new SqliteAlertStore(':memory:');
    await store.init();
    let calls = 0;
    const flakyAdapter: ChannelAdapter = {
      name: 'webhook',
      async send() {
        calls += 1;
        if (calls < 2) throw new Error('Transient 503');
      },
    };
    const incident = await store.createIncident({
      group_key: 'g1',
      alert: sampleAlert,
      last_notified_at: new Date().toISOString(),
    });
    const dispatcher = new NotificationDispatcher(
      { webhook: flakyAdapter },
      store,
      { maxAttempts: 3, baseDelayMs: 5, maxDelayMs: 20 },
      createLogger('silent')
    );

    await dispatcher.dispatch(
      [{ id: 'wh1', adapter: 'webhook', enabled: true, config: {} }],
      { kind: 'alert', incident, alert: sampleAlert }
    );

    expect(calls).toBe(2);
    const detail = await store.getIncidentDetail(incident.id);
    expect(detail?.deliveries[0].status).toBe('sent');
    expect(detail?.deliveries[0].attempts).toBe(2);
    expect(await store.listDlq()).toHaveLength(0);
    await store.close();
  });

  it('moves permanently failing deliveries to DLQ after maxAttempts', async () => {
    const store = new SqliteAlertStore(':memory:');
    await store.init();
    let calls = 0;
    const brokenAdapter: ChannelAdapter = {
      name: 'webhook',
      async send() {
        calls += 1;
        throw new Error('Connection refused');
      },
    };
    const incident = await store.createIncident({
      group_key: 'g2',
      alert: sampleAlert,
      last_notified_at: new Date().toISOString(),
    });
    const dispatcher = new NotificationDispatcher(
      { webhook: brokenAdapter },
      store,
      { maxAttempts: 3, baseDelayMs: 5, maxDelayMs: 20 },
      createLogger('silent')
    );

    await dispatcher.dispatch(
      [{ id: 'wh1', adapter: 'webhook', enabled: true, config: {} }],
      { kind: 'alert', incident, alert: sampleAlert }
    );

    expect(calls).toBe(3);
    const dlq = await store.listDlq();
    expect(dlq).toHaveLength(1);
    expect(dlq[0].error).toContain('Connection refused');
    expect(dlq[0].attempts).toBe(3);
    await store.close();
  });
});
